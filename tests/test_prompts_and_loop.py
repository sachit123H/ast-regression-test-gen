"""Tests for prompt symmetry, inline enclosing-method context, and trial loop wiring."""

from pathlib import Path
import os
from typing import Any, Dict, List

from src.agent.llm_client import LLMResponse, ToolCall, _load_dotenv_if_present
from src.agent.loop import run_agentic_trial
from src.agent.prompts import (
    NEUTRAL_TEST_CLASS_NAME,
    SYSTEM_PROMPT,
    TOOL_SCHEMAS,
    build_opening_prompt,
    make_opaque_case_id,
)
from src.mcp.sandbox import PrefixSandbox


class _DummyLLM:
    model = "dummy-model"

    def __init__(self) -> None:
        self.seen_prompts: List[str] = []

    def chat_with_tools(self, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> LLMResponse:
        self.seen_prompts.append(messages[1]["content"])
        return LLMResponse(text="Calling run_test", tool_calls=[], prompt_tokens=10, completion_tokens=5)


def test_opening_prompt_inlines_enclosing_method_symmetrically():
    method_src = "  10 | public int clamp(int x) {\n  11 |   return x;\n  12 | }"
    p_raw = build_opening_prompt(
        bug_key="Lang-17",
        target_rel_file="src/main/java/Demo.java",
        target_class_fqn="org.demo.Demo",
        enclosing_method="clamp",
        enclosing_method_start=10,
        enclosing_method_end=12,
        suggested_test_class=NEUTRAL_TEST_CLASS_NAME,
        suggested_test_method="testReproduceBug",
        condition="raw_diff",
        raw_diff="- return x;\n+ return Math.max(0, x);",
        ast_edit_script="1. INSERT MethodInvocation",
        enclosing_method_source=method_src,
    )
    p_ast = build_opening_prompt(
        bug_key="Lang-17",
        target_rel_file="src/main/java/Demo.java",
        target_class_fqn="org.demo.Demo",
        enclosing_method="clamp",
        enclosing_method_start=10,
        enclosing_method_end=12,
        suggested_test_class=NEUTRAL_TEST_CLASS_NAME,
        suggested_test_method="testReproduceBug",
        condition="ast_edit",
        raw_diff="- return x;\n+ return Math.max(0, x);",
        ast_edit_script="1. INSERT MethodInvocation",
        enclosing_method_source=method_src,
    )
    assert "## Enclosing Method Context (Pre-Fix `clamp`, lines 10-12)" in p_raw
    assert "## Enclosing Method Context (Pre-Fix `clamp`, lines 10-12)" in p_ast
    assert "public int clamp(int x)" in p_raw and "public int clamp(int x)" in p_ast

    # Stripping only the change-representation block leaves prompts byte-for-byte identical
    def _strip_change_rep(prompt: str) -> str:
        before, rest = prompt.split("## Bug-Fixing Change Representation", 1)
        _, after = rest.split("## Instructions", 1)
        return before + "## Instructions" + after

    assert _strip_change_rep(p_raw) == _strip_change_rep(p_ast)

    # No bug ID memorization leakage or condition/tool leakage
    opaque = make_opaque_case_id("Lang-17")
    for text in (SYSTEM_PROMPT, p_raw, p_ast):
        assert "Lang-17" not in text
        assert "raw_diff" not in text
        assert "ast_edit" not in text
        assert "GumTree" not in text
        assert "Defects4J" not in text
    assert opaque in p_raw and opaque in p_ast
    assert NEUTRAL_TEST_CLASS_NAME in p_raw and NEUTRAL_TEST_CLASS_NAME in p_ast
    assert "Lang_1" not in str(TOOL_SCHEMAS)


def test_run_agentic_trial_auto_inlines_method_from_sandbox(tmp_path: Path):
    raw_pre = tmp_path / "pre"
    agent_dir = tmp_path / "agent"
    (raw_pre / "src/main/java/org/demo").mkdir(parents=True)
    (raw_pre / "src/test/java/org/demo").mkdir(parents=True)
    (raw_pre / "src/main/java/org/demo/Demo.java").write_text(
        "package org.demo;\npublic class Demo {\n  int f(int x) {\n    return x;\n  }\n}\n",
        encoding="utf-8",
    )
    sandbox = PrefixSandbox.materialize_clean(
        raw_prefix_checkout=raw_pre,
        agent_workspace_dir=agent_dir,
        dir_src_tests="src/test/java",
        target_class_fqn="org.demo.Demo",
        enclosing_method_start=3,
        enclosing_method_end=5,
        triggering_tests=[],
        strip_triggers=False,
    )
    bug = {
        "bug_key": "Demo-1",
        "modified_classes": ["org.demo.Demo"],
        "target_rel_file": "src/main/java/org/demo/Demo.java",
        "enclosing_method": "f",
        "enclosing_method_start": 3,
        "enclosing_method_end": 5,
        "raw_diff": "- return x;\n+ return x + 1;",
        "ast_edit_script": "1. INSERT InfixExpression :: `x + 1`",
    }
    llm = _DummyLLM()
    run_agentic_trial(
        bug=bug,
        condition="ast_edit",
        sandbox=sandbox,
        llm=llm,
        max_retries=1,
        max_tool_calls_per_retry=1,
        inline_enclosing_method=True,
    )
    assert llm.seen_prompts
    assert "int f(int x)" in llm.seen_prompts[0]
    assert "return x;" in llm.seen_prompts[0]


def test_load_dotenv_if_present(tmp_path: Path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nTEST_DUMMY_KEY_XYZ=abc123\n", encoding="utf-8")
    monkeypatch.delenv("TEST_DUMMY_KEY_XYZ", raising=False)
    _load_dotenv_if_present(env_file)
    assert os.environ.get("TEST_DUMMY_KEY_XYZ") == "abc123"
    # Existing env var is preserved
    env_file.write_text("TEST_DUMMY_KEY_XYZ=other\n", encoding="utf-8")
    _load_dotenv_if_present(env_file)
    assert os.environ.get("TEST_DUMMY_KEY_XYZ") == "abc123"


def test_run_agentic_trial_persists_transcript_and_tool_call_log(tmp_path: Path):
    raw_pre = tmp_path / "pre"
    agent_dir = tmp_path / "agent"
    (raw_pre / "src/main/java/org/demo").mkdir(parents=True)
    (raw_pre / "src/test/java/org/demo").mkdir(parents=True)
    (raw_pre / "src/main/java/org/demo/Demo.java").write_text(
        "package org.demo;\npublic class Demo {\n  int f(int x) {\n    return x;\n  }\n}\n",
        encoding="utf-8",
    )
    sandbox = PrefixSandbox.materialize_clean(
        raw_prefix_checkout=raw_pre,
        agent_workspace_dir=agent_dir,
        dir_src_tests="src/test/java",
        target_class_fqn="org.demo.Demo",
        enclosing_method_start=3,
        enclosing_method_end=5,
        triggering_tests=[],
        strip_triggers=False,
    )
    bug = {
        "bug_key": "Demo-2",
        "modified_classes": ["org.demo.Demo"],
        "target_rel_file": "src/main/java/org/demo/Demo.java",
        "enclosing_method": "f",
        "enclosing_method_start": 3,
        "enclosing_method_end": 5,
        "raw_diff": "- return x;\n+ return x + 1;",
        "ast_edit_script": "1. INSERT InfixExpression :: `x + 1`",
    }

    class _ToolLLM:
        model = "dummy-tool-model"

        def __init__(self) -> None:
            self.calls = 0

        def chat_with_tools(self, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> LLMResponse:
            self.calls += 1
            if self.calls == 1:
                return LLMResponse(
                    text="",
                    tool_calls=[
                        ToolCall(
                            id="tc_1",
                            name="get_context",
                            arguments={"rel_path": "src/main/java/org/demo/Demo.java", "start_line": 1, "end_line": 5},
                        )
                    ],
                    prompt_tokens=100,
                    completion_tokens=20,
                )
            return LLMResponse(text="Done", tool_calls=[], prompt_tokens=50, completion_tokens=10)

    res = run_agentic_trial(
        bug=bug,
        condition="raw_diff",
        sandbox=sandbox,
        llm=_ToolLLM(),
        max_retries=1,
        max_tool_calls_per_retry=2,
        inline_enclosing_method=True,
    )
    payload = res.to_dict()
    assert len(payload["transcript"]) >= 4
    assert len(payload["tool_call_log"]) == 1
    assert payload["tool_call_log"][0]["tool"] == "get_context"
    assert payload["tool_call_log"][0]["output_len"] > 0
    assert payload["model_name"] == "dummy-tool-model"
    assert payload["opaque_case_id"] == make_opaque_case_id("Demo-2")
    assert payload["inline_enclosing_method"] is True
