"""Security & leakage isolation tests for PrefixSandbox (Proposal Sec. 4.3 + Aug 12 email)."""

from pathlib import Path
from types import SimpleNamespace
import pytest

from src.mcp.sandbox import (
    PrefixSandbox,
    SandboxSecurityError,
    _redact_java_method,
    find_matching_brace,
    strip_triggering_test_methods,
)


def test_sandbox_blocks_traversal_and_triggering_tests(tmp_path: Path):
    raw_pre = tmp_path / "prefix_raw"
    post_dir = tmp_path / "postfix_dir"
    agent_dir = tmp_path / "prefix_agent"

    (raw_pre / "src/main/java/pkg").mkdir(parents=True)
    (raw_pre / "src/test/java/pkg").mkdir(parents=True)
    (post_dir / "src/main/java/pkg").mkdir(parents=True)

    (raw_pre / "src/main/java/pkg/Buggy.java").write_text(
        "package pkg;\npublic class Buggy { int f(int x) { return x - 1; } }\n",
        encoding="utf-8",
    )
    (post_dir / "src/main/java/pkg/Buggy.java").write_text(
        "package pkg;\npublic class Buggy { int f(int x) { return x + 1; } }\n",
        encoding="utf-8",
    )
    (raw_pre / "src/test/java/pkg/BuggyTest.java").write_text(
        "package pkg;\npublic class BuggyTest {\n"
        "  @Test\n"
        "  public void testTrigger() {\n"
        "    assertEquals(2, new Buggy().f(1));\n"
        "  }\n"
        "  @Test\n"
        "  public void testOther() {\n"
        "    assertNotNull(new Buggy());\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )

    sandbox = PrefixSandbox.materialize_clean(
        raw_prefix_checkout=raw_pre,
        agent_workspace_dir=agent_dir,
        dir_src_tests="src/test/java",
        target_class_fqn="pkg.Buggy",
        enclosing_method_start=2,
        enclosing_method_end=2,
        triggering_tests=["pkg.BuggyTest::testTrigger"],
        strip_triggers=True,
    )

    # Pre-fix file read works
    ctx = sandbox.get_context("src/main/java/pkg/Buggy.java", 1, 10)
    assert "return x - 1" in ctx

    # Relative path traversal to post-fix fails
    with pytest.raises(SandboxSecurityError):
        sandbox.get_context("../postfix_dir/src/main/java/pkg/Buggy.java", 1, 10)

    # Absolute path to post-fix fails
    with pytest.raises(SandboxSecurityError):
        sandbox.get_context(str(post_dir / "src/main/java/pkg/Buggy.java"), 1, 10)

    # Reading triggering test file fails
    with pytest.raises(SandboxSecurityError):
        sandbox.get_context("src/test/java/pkg/BuggyTest.java", 1, 30)

    # Triggering test method body was physically redacted while other test preserved
    redacted = (agent_dir / "src/test/java/pkg/BuggyTest.java").read_text(encoding="utf-8")
    assert "assertEquals(2" not in redacted
    assert "REDACTED_TRIGGER_TEST" in redacted
    assert "testOther" in redacted

    # Non-.java and hidden metadata files are rejected
    (agent_dir / ".defects4j.config").write_text("pid=Lang\nvid=1b\n", encoding="utf-8")
    with pytest.raises(SandboxSecurityError):
        sandbox.get_context(".defects4j.config", 1, 10)
    with pytest.raises(SandboxSecurityError):
        sandbox.get_context("pom.xml", 1, 10)


def test_redact_method_with_braces_in_strings_and_comments():
    source = """package demo;
public class ComplexTest {
    @Test(timeout = 1000)
    public void testTrigger() {
        String s = "nested { brace } and \\"quote\\" }";
        char c = '}';
        // comment with { and }
        /* block comment
           with { and }
        */
        assertEquals("}", s);
    }
    @Test
    public void testPreserved() {
        assertTrue(true);
    }
}
"""
    redacted = _redact_java_method(source, "testTrigger")
    assert "REDACTED_TRIGGER_TEST" in redacted
    assert "testPreserved" in redacted
    assert "assertTrue(true);" in redacted
    assert "nested { brace }" not in redacted
    assert redacted.count("{") == redacted.count("}")


def test_redact_missing_method_raises_runtime_error():
    source = "package demo;\npublic class EmptyTest { }\n"
    with pytest.raises(RuntimeError, match="Failed to redact trigger method"):
        _redact_java_method(source, "nonExistentTest", file_path="EmptyTest.java")


def test_strip_triggering_test_walks_superclass_inheritance(tmp_path: Path):
    pkg_dir = tmp_path / "src/test/java/org/demo"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "BaseTest.java").write_text(
        "package org.demo;\n"
        "public class BaseTest {\n"
        "    public void testInheritedBug() {\n"
        "        assertEquals(1, 2);\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    (pkg_dir / "SubTest.java").write_text(
        "package org.demo;\n"
        "public class SubTest extends BaseTest {\n"
        "    public void testChildOnly() { assertTrue(true); }\n"
        "}\n",
        encoding="utf-8",
    )

    redacted = strip_triggering_test_methods(
        workspace_dir=tmp_path,
        dir_src_tests="src/test/java",
        triggering_tests=["org.demo.SubTest::testInheritedBug"],
    )
    assert "src/test/java/org/demo/BaseTest.java" in redacted
    base_text = (pkg_dir / "BaseTest.java").read_text(encoding="utf-8")
    assert "REDACTED_TRIGGER_TEST" in base_text
    assert "assertEquals(1, 2)" not in base_text


def test_run_test_removes_classes_instrumented_after_coverage(tmp_path: Path, monkeypatch):
    (tmp_path / "src/test/java/org/demo").mkdir(parents=True)
    sandbox = PrefixSandbox(
        workspace_root=tmp_path,
        dir_src_tests="src/test/java",
        target_class_fqn="org.demo.Foo",
        enclosing_method_start=1,
        enclosing_method_end=10,
    )

    def fake_run(cmd, cwd=None, **kwargs):
        if "coverage" in cmd:
            inst_dir = Path(cwd) / ".classes_instrumented"
            inst_dir.mkdir(exist_ok=True)
            (inst_dir / "Foo.class").write_bytes(b"class")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if "test" in cmd:
            return SimpleNamespace(returncode=0, stdout="Failing tests: 0\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("src.mcp.sandbox.subprocess.run", fake_run)
    fb = sandbox.run_test(
        package_name="org.demo",
        test_class_name="FooTest",
        test_method_name="testBug",
        java_source="package org.demo;\npublic class FooTest {}\n",
    )
    assert fb.compiled is True
    assert not (tmp_path / ".classes_instrumented").exists()
