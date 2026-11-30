"""Unit tests for Cobertura XML parsing and JUnit failure classification."""

from pathlib import Path
import signal
import subprocess
from types import SimpleNamespace

from src.evaluation.cobertura_parser import build_coverage_matrix, parse_cobertura_xml
from src.evaluation.oracle import _inject_and_compile, evaluate_differential_oracle
from src.evaluation.pipeline import _find_faulty_methods
from src.mcp.sandbox import classify_junit_failure, parse_enclosing_method_coverage


SAMPLE_COBERTURA_XML = """<?xml version="1.0"?>
<coverage>
  <packages>
    <package name="org.demo">
      <classes>
        <class name="org.demo.MathUtil" filename="org/demo/MathUtil.java">
          <methods>
            <method name="clamp" signature="(III)I">
              <lines>
                <line number="10" hits="1"/>
                <line number="11" hits="0"/>
                <line number="12" hits="1"/>
              </lines>
            </method>
          </methods>
          <lines>
            <line number="10" hits="1"/>
            <line number="11" hits="0"/>
            <line number="12" hits="1"/>
          </lines>
        </class>
        <class name="org.demo.Irrelevant" filename="org/demo/Irrelevant.java">
          <lines>
            <line number="5" hits="1"/>
          </lines>
        </class>
      </classes>
    </package>
  </packages>
</coverage>
"""


def test_parse_cobertura_filters_relevant_classes(tmp_path: Path):
    xml_path = tmp_path / "coverage.xml"
    xml_path.write_text(SAMPLE_COBERTURA_XML, encoding="utf-8")

    cov = parse_cobertura_xml(xml_path, relevant_classes=["org.demo.MathUtil"])
    assert "org.demo.MathUtil:10" in cov.covered_lines
    assert "org.demo.MathUtil:11" not in cov.covered_lines
    assert "org.demo.Irrelevant:5" not in cov.all_lines
    assert cov.line_to_method["org.demo.MathUtil:10"] == "org.demo.MathUtil#clamp(III)I"

    elements, mat, _ = build_coverage_matrix([cov])
    assert elements == ["org.demo.MathUtil:10", "org.demo.MathUtil:11", "org.demo.MathUtil:12"]
    assert mat == [[1, 0, 1]]

    covered, missed = parse_enclosing_method_coverage(xml_path, "org.demo.MathUtil", 10, 12)
    assert covered == [10, 12]
    assert missed == [11]


def test_classify_junit_failure():
    assert_log = "--- org.demo.FooTest::testBug\njunit.framework.AssertionFailedError: expected:<5> but was:<4>\n\tat org.demo.FooTest.testBug(FooTest.java:15)"
    ftype, etype, msg, _ = classify_junit_failure(assert_log, "FooTest")
    assert ftype == "ASSERTION_FAILURE"
    assert "AssertionFailedError" in etype
    assert "expected:<5>" in msg

    npe_log = "--- org.demo.FooTest::testBug\njava.lang.NullPointerException: null input\n\tat org.demo.Foo.bar(Foo.java:42)"
    ftype2, etype2, _, _ = classify_junit_failure(npe_log, "FooTest")
    assert ftype2 == "RUNTIME_ERROR"
    assert "NullPointerException" in etype2


def test_classify_junit_failure_targets_test_class_among_multiple():
    multi_log = """--- org.demo.OtherTest::testOther
junit.framework.AssertionFailedError: other failure
\tat org.demo.OtherTest.testOther(OtherTest.java:10)
--- org.demo.MyBRT_Test::testReproduceBug
java.lang.IllegalArgumentException: bad value
\tat org.demo.MyBRT_Test.testReproduceBug(MyBRT_Test.java:20)
"""
    ftype, etype, msg, _ = classify_junit_failure(multi_log, "MyBRT_Test")
    assert ftype == "RUNTIME_ERROR"
    assert "IllegalArgumentException" in etype
    assert "bad value" in msg


def test_find_faulty_methods_constructor_and_fallback():
    line_to_method = {
        "org.demo.Fraction:10": "org.demo.Fraction#<init>(D)V",
        "org.demo.Fraction:20": "org.demo.Fraction#add(Lorg/demo/Fraction;)Lorg/demo/Fraction;",
    }
    # Constructor matching (Fraction -> <init>)
    matched = _find_faulty_methods("org.demo.Fraction", "Fraction", line_to_method, 10, 15)
    assert "org.demo.Fraction#<init>(D)V" in matched

    # Method matching (add -> add)
    matched2 = _find_faulty_methods("org.demo.Fraction", "add", line_to_method, 20, 25)
    assert "org.demo.Fraction#add(Lorg/demo/Fraction;)Lorg/demo/Fraction;" in matched2

    # Line-range fallback matching
    matched3 = _find_faulty_methods("org.demo.Fraction", "unknownName", line_to_method, 10, 12)
    assert "org.demo.Fraction#<init>(D)V" in matched3


def test_find_faulty_methods_excludes_overloads():
    line_to_method = {
        "org.demo.Calc:10": "org.demo.Calc#add(II)I",
        "org.demo.Calc:11": "org.demo.Calc#add(II)I",
        "org.demo.Calc:20": "org.demo.Calc#add(DD)D",
        "org.demo.Calc:21": "org.demo.Calc#add(DD)D",
    }
    matched = _find_faulty_methods("org.demo.Calc", "add", line_to_method, 20, 22)
    assert matched == {"org.demo.Calc#add(DD)D"}


def test_oracle_reclassifies_fail_inside_catch_as_valid_exception(tmp_path: Path, monkeypatch):
    bug, trial, pre_dir, post_dir = _make_oracle_bug_and_dirs(tmp_path)
    trial["final_java_source"] = (
        "package org.apache.commons.lang3;\n"
        "import org.junit.Test;\n"
        "import static org.junit.Assert.fail;\n"
        "public class AgentGeneratedBRTTest {\n"
        "  @Test public void testReproduceBug() {\n"
        "    try { StringUtils.equals(\"a\", \"b\"); } catch (Exception e) { fail(e.getMessage()); }\n"
        "  }\n"
        "}\n"
    )

    def fake_run(cmd, cwd=None, **kwargs):
        if "compile" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "pre" in str(cwd):
            (Path(cwd) / "failing_tests").write_text(
                "--- org.apache.commons.lang3.AgentGeneratedBRTTest::testReproduceBug\n"
                "java.lang.AssertionError: boom\n"
                "\tat org.junit.Assert.fail(Assert.java:88)\n"
                "\tat org.apache.commons.lang3.AgentGeneratedBRTTest.testReproduceBug(AgentGeneratedBRTTest.java:6)\n",
                encoding="utf-8",
            )
            return SimpleNamespace(returncode=1, stdout="Failing tests: 1\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_run)
    verdict = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        oracle_repeats=2,
    )
    assert verdict.classification == "VALID_EXCEPTION"
    assert verdict.is_valid_strict_assertion is False
    assert verdict.is_valid_libro is True

    # Expected-exception pattern (fail() BEFORE catch) remains strict-valid
    trial["final_java_source"] = (
        "package org.apache.commons.lang3;\n"
        "import org.junit.Test;\n"
        "import static org.junit.Assert.fail;\n"
        "public class AgentGeneratedBRTTest {\n"
        "  @Test public void testReproduceBug() {\n"
        "    try { StringUtils.equals(\"a\", \"b\"); fail(\"expected\"); } catch (IllegalArgumentException e) {}\n"
        "  }\n"
        "}\n"
    )
    verdict2 = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        oracle_repeats=2,
    )
    assert verdict2.classification == "VALID_ASSERTION"
    assert verdict2.is_valid_strict_assertion is True


def _make_oracle_bug_and_dirs(tmp_path: Path):
    pre_dir = tmp_path / "pre"
    post_dir = tmp_path / "post"
    (pre_dir / "src/test/java/org/apache/commons/lang3").mkdir(parents=True)
    (post_dir / "src/test/java/org/apache/commons/lang3").mkdir(parents=True)
    bug = {
        "bug_key": "Lang-14",
        "project": "Lang",
        "modified_classes": ["org.apache.commons.lang3.StringUtils"],
        "dir_src_tests": "src/test/java",
        "target_rel_file": "src/main/java/org/apache/commons/lang3/StringUtils.java",
    }
    trial = {
        "condition": "raw_diff",
        "final_package_name": "org.apache.commons.lang3",
        "final_test_class_name": "AgentGeneratedBRTTest",
        "final_test_method_name": "testReproduceBug",
        "final_java_source": "package org.apache.commons.lang3; public class AgentGeneratedBRTTest {}",
        "final_prefix_failure_type": "ASSERTION_FAILURE",
        "terminated_reason": "PREFIX_FAIL_REACHED",
    }
    return bug, trial, pre_dir, post_dir


def test_oracle_ignores_agent_label_when_harness_prefix_passes(tmp_path: Path, monkeypatch):
    bug, trial, pre_dir, post_dir = _make_oracle_bug_and_dirs(tmp_path)

    def fake_run(cmd, cwd=None, **kwargs):
        if "compile" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_run)
    verdict = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        oracle_repeats=2,
    )
    assert verdict.classification == "PREFIX_PASS"
    assert verdict.valid is False
    assert verdict.valid_strict is False
    assert verdict.valid_differential is False
    assert verdict.harness_prefix_runs == ["pass", "pass"]


def test_oracle_rejects_flaky_prefix_runs(tmp_path: Path, monkeypatch):
    bug, trial, pre_dir, post_dir = _make_oracle_bug_and_dirs(tmp_path)
    pre_calls = {"n": 0}

    def fake_run(cmd, cwd=None, **kwargs):
        if "compile" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "pre" in str(cwd):
            pre_calls["n"] += 1
            if pre_calls["n"] == 1:
                (Path(cwd) / "failing_tests").write_text(
                    "--- org.apache.commons.lang3.AgentGeneratedBRTTest::testReproduceBug\n"
                    "junit.framework.AssertionFailedError: expected:<true> but was:<false>\n"
                    "\tat org.apache.commons.lang3.AgentGeneratedBRTTest.testReproduceBug(AgentGeneratedBRTTest.java:10)\n",
                    encoding="utf-8",
                )
                return SimpleNamespace(returncode=1, stdout="Failing tests: 1\n", stderr="")
            return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_run)
    verdict = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        oracle_repeats=2,
    )
    assert verdict.is_flaky is True
    assert verdict.harness_prefix_runs == ["fail", "pass"]
    assert verdict.valid is False
    assert verdict.valid_strict is False
    assert verdict.valid_differential is False


def test_oracle_classifies_sut_runtime_exception_vs_test_setup_error(tmp_path: Path, monkeypatch):
    bug, trial, pre_dir, post_dir = _make_oracle_bug_and_dirs(tmp_path)

    def fake_sut_exc(cmd, cwd=None, **kwargs):
        if "compile" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "pre" in str(cwd):
            (Path(cwd) / "failing_tests").write_text(
                "--- org.apache.commons.lang3.AgentGeneratedBRTTest::testReproduceBug\n"
                "java.lang.StringIndexOutOfBoundsException: String index out of range: 5\n"
                "\tat java.lang.String.charAt(String.java:658)\n"
                "\tat org.apache.commons.lang3.StringUtils.equals(StringUtils.java:120)\n"
                "\tat org.apache.commons.lang3.AgentGeneratedBRTTest.testReproduceBug(AgentGeneratedBRTTest.java:12)\n",
                encoding="utf-8",
            )
            return SimpleNamespace(returncode=1, stdout="Failing tests: 1\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_sut_exc)
    v_sut = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        oracle_repeats=2,
    )
    assert v_sut.harness_prefix_failure_type == "sut_runtime_exception"
    assert v_sut.valid_strict is False
    assert v_sut.valid_differential is True

    def fake_setup_err(cmd, cwd=None, **kwargs):
        if "compile" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "pre" in str(cwd):
            (Path(cwd) / "failing_tests").write_text(
                "--- org.apache.commons.lang3.AgentGeneratedBRTTest::testReproduceBug\n"
                "java.lang.NullPointerException: null in test setup\n"
                "\tat org.apache.commons.lang3.AgentGeneratedBRTTest.testReproduceBug(AgentGeneratedBRTTest.java:8)\n",
                encoding="utf-8",
            )
            return SimpleNamespace(returncode=1, stdout="Failing tests: 1\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_setup_err)
    v_setup = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        oracle_repeats=2,
    )
    assert v_setup.harness_prefix_failure_type == "test_setup_error"
    assert v_setup.valid_strict is False
    assert v_setup.valid_differential is False


def test_oracle_handles_compile_timeout_gracefully(tmp_path: Path, monkeypatch):
    bug, trial, pre_dir, post_dir = _make_oracle_bug_and_dirs(tmp_path)

    def fake_run(cmd, cwd=None, **kwargs):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=180)

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_run)
    verdict = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        compile_timeout=180,
        oracle_repeats=2,
    )
    assert verdict.classification == "COMPILE_ERROR"
    assert verdict.outcome_pair == "compile_error/n_a"
    assert verdict.prefix_failure_type == "COMPILE_ERROR"
    assert verdict.harness_prefix_failure_type == "compile_error"
    assert verdict.postfix_compiled is False
    assert verdict.postfix_passed is False
    assert verdict.valid is False
    assert verdict.valid_strict is False
    assert verdict.valid_differential is False
    assert "Compilation timed out after 180s" in verdict.postfix_failure_details


def test_oracle_handles_postfix_compile_timeout_gracefully(tmp_path: Path, monkeypatch):
    bug, trial, pre_dir, post_dir = _make_oracle_bug_and_dirs(tmp_path)

    def fake_run(cmd, cwd=None, **kwargs):
        if "compile" in cmd:
            if "_eval_post_" in str(cwd):
                raise subprocess.TimeoutExpired(cmd=cmd, timeout=180)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        (Path(cwd) / "failing_tests").write_text(
            "--- org.apache.commons.lang3.AgentGeneratedBRTTest::testReproduceBug\n"
            "junit.framework.AssertionFailedError: expected:<true> but was:<false>\n"
            "\tat org.apache.commons.lang3.AgentGeneratedBRTTest.testReproduceBug(AgentGeneratedBRTTest.java:10)\n",
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=1, stdout="Failing tests: 1\n", stderr="")

    monkeypatch.setattr("src.evaluation.oracle.subprocess.run", fake_run)
    verdict = evaluate_differential_oracle(
        bug=bug,
        trial=trial,
        postfix_checkout_dir=post_dir,
        prefix_checkout_dir=pre_dir,
        compile_timeout=180,
        oracle_repeats=2,
    )
    assert verdict.classification == "COMPILE_ERROR"
    assert verdict.outcome_pair == "fail/compile_error"
    assert verdict.harness_prefix_failure_type == "compile_error"
    assert verdict.postfix_compiled is False
    assert verdict.valid is False
    assert "Compilation timed out after 180s" in verdict.postfix_failure_details


def test_oracle_posix_timeout_kills_process_group(tmp_path: Path, monkeypatch):
    pre_dir = tmp_path / "pre"
    work_dir = tmp_path / "work"
    (pre_dir / "src/test/java/org/demo").mkdir(parents=True)

    killed_groups = []
    popen_kwargs = {}

    class _FakePopen:
        pid = 4242

        def __init__(self, cmd, **kwargs):
            popen_kwargs.update(kwargs)
            self.cmd = cmd
            self.returncode = None

        def communicate(self, timeout=None):
            if timeout == 180:
                raise subprocess.TimeoutExpired(cmd=self.cmd, timeout=180)
            return "", ""

        def kill(self):
            pass

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr("src.evaluation.oracle.subprocess.Popen", _FakePopen)
    monkeypatch.setattr("src.evaluation.oracle.os.name", "posix")
    monkeypatch.setattr("src.evaluation.oracle.os.getpgid", lambda pid: pid, raising=False)
    monkeypatch.setattr(
        "src.evaluation.oracle.os.killpg",
        lambda pgid, sig: killed_groups.append((pgid, sig)),
        raising=False,
    )

    ok, err = _inject_and_compile(
        base_checkout_dir=pre_dir,
        work_dir=work_dir,
        dir_src_tests="src/test/java",
        pkg="org.demo",
        test_cls="AgentGeneratedBRTTest",
        java_source="package org.demo; public class AgentGeneratedBRTTest {}",
        d4j_bin="defects4j",
        compile_timeout=180,
        is_chart=False,
    )
    assert ok is False
    assert err == "Compilation timed out after 180s"
    assert popen_kwargs.get("start_new_session") is True
    assert killed_groups == [(4242, getattr(signal, "SIGKILL", signal.SIGTERM))]
