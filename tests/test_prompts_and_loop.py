"""Tests for prompt symmetry, inline enclosing-method context, and trial loop wiring."""

from pathlib import Path
import logging
import os
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

from src.agent.llm_client import LLMClient, LLMResponse, ToolCall, _load_dotenv_if_present
from src.config import AgentConfig, ExperimentConfig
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


def test_experiment_configs_default_to_gpt_5_2():
    assert AgentConfig().model == "gpt-5.2"
    assert ExperimentConfig.from_yaml("configs/experiment.yaml").agent.model == "gpt-5.2"
    assert ExperimentConfig.from_yaml("configs/smoke_2.yaml").agent.model == "gpt-5.2"


def test_llm_client_gpt52_uses_max_completion_tokens_and_safe_params(monkeypatch):
    pytest.importorskip("openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy")
    seen_kwargs: List[Dict[str, Any]] = []

    def _fake_create(**kwargs: Any) -> Any:
        seen_kwargs.append(dict(kwargs))
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ok", tool_calls=[]))],
            usage=SimpleNamespace(prompt_tokens=12, completion_tokens=4),
        )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=_fake_create))
    )

    client_52 = LLMClient(provider="openai", model="gpt-5.2", temperature=0.0, max_tokens=4096)
    client_52._client = fake_client
    resp = client_52.chat_with_tools(messages=[{"role": "user", "content": "hi"}], tools=TOOL_SCHEMAS)
    assert resp.text == "ok"
    assert resp.fallback_dropped_params == []
    assert resp.requested_kwargs == resp.effective_kwargs
    assert client_52.last_request_metadata["effective_kwargs"]["temperature"] == 0.0
    assert client_52.last_request_metadata["effective_kwargs"]["reasoning_effort"] == "none"
    kw_52 = seen_kwargs[-1]
    assert kw_52["model"] == "gpt-5.2"
    assert kw_52["max_completion_tokens"] == 4096
    assert "max_tokens" not in kw_52
    assert kw_52["temperature"] == 0.0
    assert kw_52["reasoning_effort"] == "none"

    client_o3 = LLMClient(provider="openai", model="o3-mini", temperature=0.0, max_tokens=2048)
    client_o3._client = fake_client
    client_o3.chat_with_tools(messages=[{"role": "user", "content": "hi"}], tools=TOOL_SCHEMAS)
    kw_o3 = seen_kwargs[-1]
    assert kw_o3["max_completion_tokens"] == 2048
    assert "max_tokens" not in kw_o3
    assert "temperature" not in kw_o3
    assert "reasoning_effort" not in kw_o3

    client_4o = LLMClient(provider="openai", model="gpt-4o-2024-08-06", temperature=0.0, max_tokens=1024)
    client_4o._client = fake_client
    client_4o.chat_with_tools(messages=[{"role": "user", "content": "hi"}], tools=TOOL_SCHEMAS)
    kw_4o = seen_kwargs[-1]
    assert kw_4o["max_tokens"] == 1024
    assert "max_completion_tokens" not in kw_4o
    assert kw_4o["temperature"] == 0.0


def test_llm_client_gpt52_retries_without_temperature_if_400_rejected(monkeypatch, caplog):
    pytest.importorskip("openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy")
    calls: List[Dict[str, Any]] = []

    def _fake_create(**kwargs: Any) -> Any:
        calls.append(dict(kwargs))
        if len(calls) == 1:
            raise RuntimeError("Error code: 400 - Unsupported parameter: 'temperature'")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="recovered", tool_calls=[]))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=3),
        )

    client = LLMClient(provider="openai", model="gpt-5.2", temperature=0.0, max_tokens=4096)
    client._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=_fake_create))
    )
    with caplog.at_level(logging.WARNING):
        resp = client.chat_with_tools(messages=[{"role": "user", "content": "hi"}], tools=TOOL_SCHEMAS)
    assert resp.text == "recovered"
    assert len(calls) == 2
    assert "temperature" in calls[0] and "reasoning_effort" in calls[0]
    assert "temperature" not in calls[1]
    assert "reasoning_effort" not in calls[1]
    assert calls[1]["max_completion_tokens"] == 4096
    assert "max_tokens" not in calls[1]
    assert resp.fallback_dropped_params == ["temperature", "reasoning_effort"]
    assert resp.requested_kwargs["temperature"] == 0.0
    assert resp.requested_kwargs["reasoning_effort"] == "none"
    assert "temperature" not in resp.effective_kwargs
    assert "reasoning_effort" not in resp.effective_kwargs
    assert resp.effective_kwargs["max_completion_tokens"] == 4096
    assert client.last_request_metadata == {
        "requested_kwargs": resp.requested_kwargs,
        "effective_kwargs": resp.effective_kwargs,
        "fallback_dropped_params": ["temperature", "reasoning_effort"],
    }
    assert "OpenAI 400 parameter fallback" in caplog.text
