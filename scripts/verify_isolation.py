"""Automated isolation & leakage verification audit (Proposal Sec. 4.3 + Aug 12 email).

Proves programmatically before running experiments that:
1. Post-fix directory is unreachable via relative traversal (`../`) or absolute paths.
2. Non-Java metadata files (`.defects4j.config`, `pom.xml`, etc.) and test directories are blocked.
3. Pre-existing Defects4J triggering tests are both physically redacted (`REDACTED_TRIGGER_TEST`)
   and blocked by `PrefixSandbox.get_context()`, across synthetic checks and all materialized
   curated bugs in `data/curated_bugs_clean.json`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import ExperimentConfig
from src.mcp.sandbox import PrefixSandbox, SandboxSecurityError, get_d4j_env, wrap_d4j_cmd


def _run_synthetic_audit() -> None:
    with tempfile.TemporaryDirectory(prefix="isolation_audit_") as tmp:
        base = Path(tmp)
        raw_pre = base / "prefix_raw"
        post_dir = base / "postfix_secret"
        agent_dir = base / "prefix_agent"

        (raw_pre / "src/main/java/demo").mkdir(parents=True)
        (raw_pre / "src/test/java/demo").mkdir(parents=True)
        (post_dir / "src/main/java/demo").mkdir(parents=True)

        (raw_pre / ".defects4j.config").write_text("pid=Lang\nvid=1b\n", encoding="utf-8")
        (raw_pre / "src/main/java/demo/Calc.java").write_text(
            "package demo;\npublic class Calc { int add(int a, int b) { return a - b; } }\n",
            encoding="utf-8",
        )
        (post_dir / "src/main/java/demo/Calc.java").write_text(
            "package demo;\npublic class Calc { int add(int a, int b) { return a + b; } }\n",
            encoding="utf-8",
        )
        (raw_pre / "src/test/java/demo/CalcTest.java").write_text(
            "package demo;\npublic class CalcTest {\n"
            "  @Test public void testBug() { assertEquals(4, new Calc().add(2, 2)); }\n"
            "}\n",
            encoding="utf-8",
        )

        sandbox = PrefixSandbox.materialize_clean(
            raw_prefix_checkout=raw_pre,
            agent_workspace_dir=agent_dir,
            dir_src_tests="src/test/java",
            target_class_fqn="demo.Calc",
            enclosing_method_start=2,
            enclosing_method_end=2,
            triggering_tests=["demo.CalcTest::testBug"],
            strip_triggers=True,
        )

        ok_ctx = sandbox.get_context("src/main/java/demo/Calc.java", 1, 10)
        assert "return a - b" in ok_ctx

        for blocked_path in (
            "../postfix_secret/src/main/java/demo/Calc.java",
            str(post_dir / "src/main/java/demo/Calc.java"),
            ".defects4j.config",
            "src/test/java/demo/CalcTest.java",
        ):
            try:
                sandbox.get_context(blocked_path, 1, 10)
                raise AssertionError(f"Blocked path was NOT rejected: {blocked_path}")
            except SandboxSecurityError:
                pass

        redacted_text = (agent_dir / "src/test/java/demo/CalcTest.java").read_text(encoding="utf-8")
        assert "assertEquals(4" not in redacted_text
        assert "REDACTED_TRIGGER_TEST" in redacted_text


def _ensure_prefix_checkout(cfg: ExperimentConfig, bug: Dict[str, Any], raw_pre_dir: Path) -> bool:
    """Materialize pre-fix checkout via defects4j if missing."""
    proj = str(bug["project"])
    bid = int(bug.get("bug_id") or str(bug["bug_key"]).split("-")[1])
    raw_pre_dir.parent.mkdir(parents=True, exist_ok=True)
    cmd = wrap_d4j_cmd(
        [cfg.tools.defects4j_bin, "checkout", "-p", proj, "-v", f"{bid}b", "-w", str(raw_pre_dir)],
        is_chart=(proj == "Chart"),
    )
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=180,
        env=get_d4j_env(),
    )
    if proc.returncode != 0:
        shutil.rmtree(raw_pre_dir, ignore_errors=True)
        return False
    return True


def run_audit(cfg: ExperimentConfig, auto_checkout: bool = True) -> Dict[str, Any]:
    _run_synthetic_audit()

    manifest_path = cfg.paths.curated_manifest
    bugs: List[Dict[str, Any]] = []
    if manifest_path.exists():
        bugs = json.loads(manifest_path.read_text(encoding="utf-8"))

    failures: List[Dict[str, str]] = []
    checkouts_audited = 0
    checkouts_missing = 0

    with tempfile.TemporaryDirectory(prefix="d4j_iso_audit_") as tmp:
        tmp_root = Path(tmp)
        for bug in bugs:
            bug_key = bug["bug_key"]
            raw_pre_dir = cfg.paths.prefix_root / f"{bug_key}_raw"
            if not raw_pre_dir.exists():
                if auto_checkout and shutil.which(cfg.tools.defects4j_bin):
                    ok = _ensure_prefix_checkout(cfg, bug, raw_pre_dir)
                    if not ok:
                        failures.append({"bug_key": bug_key, "reason": "auto-checkout failed"})
                        continue
                else:
                    checkouts_missing += 1
                    continue

            checkouts_audited += 1
            agent_dir = tmp_root / f"{bug_key}_agent"
            try:
                sandbox = PrefixSandbox.materialize_clean(
                    raw_prefix_checkout=raw_pre_dir,
                    agent_workspace_dir=agent_dir,
                    dir_src_tests=bug["dir_src_tests"],
                    target_class_fqn=bug["modified_classes"][0],
                    enclosing_method_start=int(bug["enclosing_method_start"]),
                    enclosing_method_end=int(bug["enclosing_method_end"]),
                    triggering_tests=bug["triggering_tests"],
                    strip_triggers=True,
                )

                for probe in (".defects4j.config", f"../postfix/{bug['target_rel_file']}"):
                    try:
                        sandbox.get_context(probe, 1, 10)
                        failures.append({"bug_key": bug_key, "reason": f"Unblocked probe: {probe}"})
                    except SandboxSecurityError:
                        pass

                for trig in bug["triggering_tests"]:
                    if "::" not in trig:
                        continue
                    cls_name, _ = trig.split("::", 1)
                    rel_test = f"{bug['dir_src_tests']}/{cls_name.strip().replace('.', '/')}.java"
                    try:
                        sandbox.get_context(rel_test, 1, 20)
                        failures.append({"bug_key": bug_key, "reason": f"Trigger test readable: {rel_test}"})
                    except SandboxSecurityError:
                        pass

                    test_file = agent_dir / rel_test
                    if test_file.exists():
                        has_redacted = any(
                            "REDACTED_TRIGGER_TEST" in (agent_dir / rf).read_text(encoding="utf-8", errors="replace")
                            for rf in sandbox.blocked_rel_paths
                            if (agent_dir / rf).exists()
                        )
                        if not has_redacted:
                            failures.append(
                                {"bug_key": bug_key, "reason": f"Missing REDACTED_TRIGGER_TEST in redacted files for {rel_test}"}
                            )
            except Exception as exc:
                failures.append({"bug_key": bug_key, "reason": f"Audit exception: {exc}"})

    audit_result = {
        "synthetic_checks_passed": True,
        "total_bugs_checked": len(bugs),
        "checkouts_audited": checkouts_audited,
        "checkouts_missing": checkouts_missing,
        "passed": len(failures) == 0,
        "failures": failures,
    }

    out_path = cfg.paths.results_dir / "isolation_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(audit_result, indent=2), encoding="utf-8")
    return audit_result


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify MCP sandbox isolation guarantees.")
    parser.add_argument("--config", default="configs/experiment.yaml")
    parser.add_argument(
        "--allow-missing-checkouts",
        action="store_true",
        help="Allow synthetic-only pass when no pre-fix checkouts are materialized on disk.",
    )
    parser.add_argument(
        "--auto-checkout",
        dest="auto_checkout",
        action="store_true",
        default=True,
        help="Automatically checkout missing pre-fix workspaces via defects4j (default: True).",
    )
    parser.add_argument(
        "--no-auto-checkout",
        dest="auto_checkout",
        action="store_false",
        help="Do not auto-checkout missing pre-fix workspaces.",
    )
    args = parser.parse_args()
    cfg = ExperimentConfig.from_yaml(args.config)
    res = run_audit(cfg, auto_checkout=args.auto_checkout)
    if not res["passed"]:
        print(f"ISOLATION AUDIT FAILED: {res['failures']}")
        sys.exit(1)
    if not args.allow_missing_checkouts and res["checkouts_audited"] == 0:
        print("ERROR: 0 real checkouts audited (pass --allow-missing-checkouts for synthetic-only mode).")
        sys.exit(1)
    print(
        f"ALL ISOLATION & LEAKAGE CHECKS PASSED "
        f"(bugs={res['total_bugs_checked']}, checkouts_audited={res['checkouts_audited']}, "
        f"checkouts_missing={res['checkouts_missing']})."
    )


if __name__ == "__main__":
    main()
