"""Isolated Differential Execution Oracle (Proposal Sec. 4.5).

Applied ONCE per bug AFTER the agentic loop terminates; its result is NEVER
returned to the agent. Operates on fresh, harness-owned pre-fix and post-fix
checkouts, never trusting outcome labels stored by the agent sandbox.

Runs N=2 repeats on clean pre-fix and N=2 repeats on clean post-fix to detect
flaky tests and classifies pre-fix failures from actual JUnit stack traces into:
- `compile_error`
- `assertion_failure`
- `sut_runtime_exception`
- `test_setup_error`
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.mcp.sandbox import classify_junit_failure, get_d4j_env, wrap_d4j_cmd

_STACK_FRAME_RE = re.compile(r"^\s*at\s+([A-Za-z0-9_.$]+)\(")
_NON_SUT_PREFIXES = (
    "java.",
    "javax.",
    "sun.",
    "jdk.",
    "org.junit.",
    "junit.",
    "org.hamcrest.",
    "org.apache.tools.ant.",
)


@dataclass
class OracleVerdict:
    bug_key: str
    condition: str
    outcome_pair: str
    classification: str
    is_valid_strict_assertion: bool
    is_valid_libro: bool
    prefix_failure_type: str
    postfix_compiled: bool
    postfix_passed: bool
    postfix_failure_details: str = ""
    harness_prefix_runs: List[str] = field(default_factory=list)
    harness_postfix_runs: List[str] = field(default_factory=list)
    is_flaky: bool = False
    harness_prefix_failure_type: str = "none"
    valid_strict: bool = False
    valid_differential: bool = False
    valid: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Audit-1 §5.12: fail() inside a catch block turns a project exception into an AssertionError.
_CATCH_FAIL_RE = re.compile(r"catch\s*\([^)]*\)\s*\{[^{}]*\bfail\s*\(", re.S)


def _fail_inside_catch(java_src: str) -> bool:
    return bool(_CATCH_FAIL_RE.search(java_src))


def classify_harness_prefix_failure(
    failing_log: str,
    test_class_simple_name: str,
    sut_package_prefix: str = "",
) -> Tuple[str, str, str]:
    """Classify a clean harness pre-fix JUnit failure from its stack trace.

    Returns (harness_failure_type, exc_type, exc_msg) where harness_failure_type is one of:
    `assertion_failure`, `sut_runtime_exception`, `test_setup_error`.
    """
    raw_type, exc_type, exc_msg, trace = classify_junit_failure(
        failing_log, test_class_simple_name
    )
    exc_lower = exc_type.lower()
    if (
        raw_type == "ASSERTION_FAILURE"
        or "assertionerror" in exc_lower
        or "assertionfailederror" in exc_lower
        or "comparisonfailure" in exc_lower
        or "org.junit.assert" in failing_log.lower()
    ):
        return "assertion_failure", exc_type, exc_msg

    # Inspect stack frames to distinguish SUT runtime exceptions from test setup errors
    lines_to_scan = trace.splitlines() if trace else failing_log.splitlines()
    for ln in lines_to_scan:
        m = _STACK_FRAME_RE.match(ln)
        if not m:
            continue
        frame_fqn = m.group(1)
        if any(frame_fqn.startswith(pfx) for pfx in _NON_SUT_PREFIXES):
            continue
        if test_class_simple_name and f".{test_class_simple_name}." in frame_fqn or frame_fqn.startswith(f"{test_class_simple_name}."):
            return "test_setup_error", exc_type, exc_msg
        if sut_package_prefix:
            if frame_fqn.startswith(sut_package_prefix):
                return "sut_runtime_exception", exc_type, exc_msg
            return "test_setup_error", exc_type, exc_msg
        return "sut_runtime_exception", exc_type, exc_msg

    return "test_setup_error", exc_type, exc_msg


_DEFAULT_SUBPROCESS_RUN = subprocess.run


def _terminate_process_group(proc: Any) -> None:
    """Terminate the spawned process and its process group on timeout."""
    if os.name != "nt":
        killpg = getattr(os, "killpg", None)
        getpgid = getattr(os, "getpgid", None)
        sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)
        if killpg is not None and getpgid is not None:
            try:
                killpg(getpgid(proc.pid), sigkill)
                return
            except (ProcessLookupError, PermissionError, OSError):
                pass
    try:
        proc.kill()
    except OSError:
        pass


def _run_d4j_subprocess(
    cmd: List[str],
    work_dir: Path,
    timeout: int,
    env: Dict[str, str],
) -> Any:
    """Run a Defects4J command with session isolation and process-group cleanup on timeout."""
    # Preserve compatibility when tests monkeypatch `src.evaluation.oracle.subprocess.run`.
    if (
        subprocess.run is not _DEFAULT_SUBPROCESS_RUN
        or getattr(subprocess.run, "__module__", "") != "subprocess"
    ):
        return subprocess.run(
            cmd,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env=env,
            start_new_session=(os.name != "nt"),
        )

    proc = subprocess.Popen(
        cmd,
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        env=env,
        start_new_session=(os.name != "nt"),
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _terminate_process_group(proc)
        try:
            proc.communicate(timeout=5)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        raise
    except BaseException:
        _terminate_process_group(proc)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        raise

    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)


def _inject_and_compile(
    base_checkout_dir: Path,
    work_dir: Path,
    dir_src_tests: str,
    pkg: str,
    test_cls: str,
    java_source: str,
    d4j_bin: str,
    compile_timeout: int,
    is_chart: bool,
) -> Tuple[bool, str]:
    """Copy a clean checkout, inject the candidate test, and run `defects4j compile`."""
    if work_dir.exists():
        shutil.rmtree(work_dir)
    shutil.copytree(base_checkout_dir, work_dir, symlinks=False)

    pkg_path = pkg.replace(".", "/") if pkg else ""
    rel_test = (
        f"{dir_src_tests}/{pkg_path}/{test_cls}.java"
        if pkg_path
        else f"{dir_src_tests}/{test_cls}.java"
    )
    test_file = work_dir / rel_test
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(java_source, encoding="utf-8")

    try:
        comp = _run_d4j_subprocess(
            wrap_d4j_cmd([d4j_bin, "compile"], is_chart=is_chart),
            work_dir=work_dir,
            timeout=compile_timeout,
            env=get_d4j_env(),
        )
    except subprocess.TimeoutExpired:
        return False, f"Compilation timed out after {compile_timeout}s"

    if comp.returncode != 0:
        return False, (comp.stdout + "\n" + comp.stderr)[:1000]
    return True, ""


def _run_test_once(
    work_dir: Path,
    fqn_test: str,
    test_cls: str,
    d4j_bin: str,
    test_timeout: int,
    is_chart: bool,
) -> Tuple[str, str]:
    """Execute `defects4j test -t <fqn_test>` once and return (outcome, raw_failure_log)."""
    failing_log_path = work_dir / "failing_tests"
    if failing_log_path.exists():
        failing_log_path.unlink()

    try:
        proc = _run_d4j_subprocess(
            wrap_d4j_cmd([d4j_bin, "test", "-t", fqn_test], is_chart=is_chart),
            work_dir=work_dir,
            timeout=test_timeout,
            env=get_d4j_env(),
        )
    except subprocess.TimeoutExpired:
        return "timeout", f"Test timed out after {test_timeout}s"

    passed = proc.returncode == 0 and "Failing tests: 0" in proc.stdout
    if passed:
        return "pass", ""

    failing_log = (
        failing_log_path.read_text(encoding="utf-8", errors="replace")
        if failing_log_path.exists()
        else (proc.stdout + "\n" + proc.stderr)
    )
    return "fail", failing_log


def evaluate_differential_oracle(
    bug: Dict[str, Any],
    trial: Dict[str, Any],
    postfix_checkout_dir: Path,
    prefix_checkout_dir: Optional[Path] = None,
    d4j_bin: str = "defects4j",
    compile_timeout: int = 120,
    test_timeout: int = 120,
    oracle_repeats: int = 2,
    strict_primary: bool = True,
) -> OracleVerdict:
    """Validate a candidate test in fresh harness-owned pre-fix and post-fix checkouts."""
    bug_key = bug["bug_key"]
    condition = trial["condition"]
    java_src = str(trial.get("final_java_source") or "").strip()

    if not java_src:
        return OracleVerdict(
            bug_key=bug_key,
            condition=condition,
            outcome_pair="invalid/n_a",
            classification="NO_CANDIDATE",
            is_valid_strict_assertion=False,
            is_valid_libro=False,
            prefix_failure_type="NO_ATTEMPT",
            postfix_compiled=False,
            postfix_passed=False,
            harness_prefix_runs=[],
            harness_postfix_runs=[],
            is_flaky=False,
            harness_prefix_failure_type="none",
            valid_strict=False,
            valid_differential=False,
            valid=False,
        )

    if prefix_checkout_dir is None:
        raise ValueError("prefix_checkout_dir is required for harness-owned differential oracle validation.")

    pkg = trial.get("final_package_name", "")
    test_cls = trial.get("final_test_class_name", "")
    test_method = trial.get("final_test_method_name", "")
    dir_src_tests = bug["dir_src_tests"]
    is_chart = bug.get("project") == "Chart" or "org.jfree" in bug.get("target_rel_file", "")
    fqn_test = f"{pkg}.{test_cls}::{test_method}" if pkg else f"{test_cls}::{test_method}"

    target_fqn = bug["modified_classes"][0]
    sut_pkg_parts = target_fqn.split(".")[:-1]
    sut_package_prefix = ".".join(sut_pkg_parts[:4]) + "." if len(sut_pkg_parts) >= 4 else (".".join(sut_pkg_parts) + "." if sut_pkg_parts else "")

    eval_pre_dir = prefix_checkout_dir.parent / f"{bug_key}_eval_pre_{condition}"
    eval_post_dir = postfix_checkout_dir.parent / f"{bug_key}_eval_post_{condition}"

    try:
        # 1. Clean harness pre-fix compile + N=2 runs
        pre_ok, pre_comp_err = _inject_and_compile(
            base_checkout_dir=prefix_checkout_dir,
            work_dir=eval_pre_dir,
            dir_src_tests=dir_src_tests,
            pkg=pkg,
            test_cls=test_cls,
            java_source=java_src,
            d4j_bin=d4j_bin,
            compile_timeout=compile_timeout,
            is_chart=is_chart,
        )
        if not pre_ok:
            return OracleVerdict(
                bug_key=bug_key,
                condition=condition,
                outcome_pair="compile_error/n_a",
                classification="COMPILE_ERROR",
                is_valid_strict_assertion=False,
                is_valid_libro=False,
                prefix_failure_type="COMPILE_ERROR",
                postfix_compiled=False,
                postfix_passed=False,
                postfix_failure_details=pre_comp_err,
                harness_prefix_runs=[],
                harness_postfix_runs=[],
                is_flaky=False,
                harness_prefix_failure_type="compile_error",
                valid_strict=False,
                valid_differential=False,
                valid=False,
            )

        pre_runs: List[str] = []
        pre_fail_logs: List[str] = []
        for _ in range(max(1, oracle_repeats)):
            outcome, flog = _run_test_once(
                eval_pre_dir, fqn_test, test_cls, d4j_bin, test_timeout, is_chart
            )
            pre_runs.append(outcome)
            if flog:
                pre_fail_logs.append(flog)

        # 2. Clean harness post-fix compile + N=2 runs
        post_ok, post_comp_err = _inject_and_compile(
            base_checkout_dir=postfix_checkout_dir,
            work_dir=eval_post_dir,
            dir_src_tests=dir_src_tests,
            pkg=pkg,
            test_cls=test_cls,
            java_source=java_src,
            d4j_bin=d4j_bin,
            compile_timeout=compile_timeout,
            is_chart=is_chart,
        )
        if not post_ok:
            return OracleVerdict(
                bug_key=bug_key,
                condition=condition,
                outcome_pair=f"{pre_runs[0]}/compile_error",
                classification="COMPILE_ERROR",
                is_valid_strict_assertion=False,
                is_valid_libro=False,
                prefix_failure_type="COMPILE_ERROR",
                postfix_compiled=False,
                postfix_passed=False,
                postfix_failure_details=post_comp_err,
                harness_prefix_runs=pre_runs,
                harness_postfix_runs=[],
                is_flaky=len(set(pre_runs)) > 1,
                harness_prefix_failure_type="compile_error",
                valid_strict=False,
                valid_differential=False,
                valid=False,
            )

        post_runs: List[str] = []
        post_fail_logs: List[str] = []
        for _ in range(max(1, oracle_repeats)):
            outcome, flog = _run_test_once(
                eval_post_dir, fqn_test, test_cls, d4j_bin, test_timeout, is_chart
            )
            post_runs.append(outcome)
            if flog:
                post_fail_logs.append(flog)

        is_flaky = len(set(pre_runs)) > 1 or len(set(post_runs)) > 1
        prefix_all_fail = all(r == "fail" for r in pre_runs)
        postfix_all_pass = all(r == "pass" for r in post_runs)

        if is_flaky:
            return OracleVerdict(
                bug_key=bug_key,
                condition=condition,
                outcome_pair="flaky",
                classification="FLAKY",
                is_valid_strict_assertion=False,
                is_valid_libro=False,
                prefix_failure_type="FLAKY",
                postfix_compiled=True,
                postfix_passed=postfix_all_pass,
                harness_prefix_runs=pre_runs,
                harness_postfix_runs=post_runs,
                is_flaky=True,
                harness_prefix_failure_type="none",
                valid_strict=False,
                valid_differential=False,
                valid=False,
            )

        if all(r == "pass" for r in pre_runs):
            return OracleVerdict(
                bug_key=bug_key,
                condition=condition,
                outcome_pair="pass/n_a",
                classification="PREFIX_PASS",
                is_valid_strict_assertion=False,
                is_valid_libro=False,
                prefix_failure_type="PASS",
                postfix_compiled=True,
                postfix_passed=postfix_all_pass,
                harness_prefix_runs=pre_runs,
                harness_postfix_runs=post_runs,
                is_flaky=False,
                harness_prefix_failure_type="none",
                valid_strict=False,
                valid_differential=False,
                valid=False,
            )

        if not prefix_all_fail:
            # e.g., timeout on pre-fix
            return OracleVerdict(
                bug_key=bug_key,
                condition=condition,
                outcome_pair=f"{pre_runs[0]}/{post_runs[0]}",
                classification="NO_CANDIDATE",
                is_valid_strict_assertion=False,
                is_valid_libro=False,
                prefix_failure_type="TIMEOUT",
                postfix_compiled=True,
                postfix_passed=postfix_all_pass,
                harness_prefix_runs=pre_runs,
                harness_postfix_runs=post_runs,
                is_flaky=False,
                harness_prefix_failure_type="test_setup_error",
                valid_strict=False,
                valid_differential=False,
                valid=False,
            )

        harness_ftype, exc_type, exc_msg = classify_harness_prefix_failure(
            pre_fail_logs[0] if pre_fail_logs else "",
            test_class_simple_name=test_cls,
            sut_package_prefix=sut_package_prefix,
        )

        valid_strict = harness_ftype == "assertion_failure" and postfix_all_pass
        if valid_strict and _fail_inside_catch(java_src):
            valid_strict = False  # the label becomes VALID_EXCEPTION at line 483
        valid_differential = (
            harness_ftype in {"assertion_failure", "sut_runtime_exception"}
            and postfix_all_pass
        )
        primary_valid = valid_strict if strict_primary else valid_differential

        if postfix_all_pass:
            if valid_strict:
                cls_label = "VALID_ASSERTION"
            elif valid_differential:
                cls_label = "VALID_EXCEPTION"
            else:
                cls_label = "TEST_SETUP_ERROR"
            return OracleVerdict(
                bug_key=bug_key,
                condition=condition,
                outcome_pair="fail/pass",
                classification=cls_label,
                is_valid_strict_assertion=valid_strict,
                is_valid_libro=valid_differential,
                prefix_failure_type=harness_ftype.upper(),
                postfix_compiled=True,
                postfix_passed=True,
                harness_prefix_runs=pre_runs,
                harness_postfix_runs=post_runs,
                is_flaky=False,
                harness_prefix_failure_type=harness_ftype,
                valid_strict=valid_strict,
                valid_differential=valid_differential,
                valid=primary_valid,
            )

        post_details = ""
        if post_fail_logs:
            _, p_exc_type, p_exc_msg, _ = classify_junit_failure(post_fail_logs[0], test_cls)
            post_details = f"{p_exc_type}: {p_exc_msg}"

        return OracleVerdict(
            bug_key=bug_key,
            condition=condition,
            outcome_pair="fail/fail",
            classification="FAIL_FAIL",
            is_valid_strict_assertion=False,
            is_valid_libro=False,
            prefix_failure_type=harness_ftype.upper(),
            postfix_compiled=True,
            postfix_passed=False,
            postfix_failure_details=post_details,
            harness_prefix_runs=pre_runs,
            harness_postfix_runs=post_runs,
            is_flaky=False,
            harness_prefix_failure_type=harness_ftype,
            valid_strict=False,
            valid_differential=False,
            valid=False,
        )
    finally:
        for d in (eval_pre_dir, eval_post_dir):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
