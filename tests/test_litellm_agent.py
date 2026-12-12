"""LiteLLM tool-calling adapter: parse tool calls offline; errors fail safe to LlmError."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from credit_decision_self_check.application.ports import LlmError
from credit_decision_self_check.infrastructure.litellm_agent import LiteLLMAgentLlm


def _resp(tool_calls: Any) -> Any:
    message = SimpleNamespace(tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def _tc(name: str, arguments: str) -> Any:
    return SimpleNamespace(id="call_1", function=SimpleNamespace(name=name, arguments=arguments))


def test_parses_tool_calls() -> None:
    def complete(**_: Any) -> Any:
        return _resp([_tc("get_company", '{"query": "ACME SAS"}')])

    calls = LiteLLMAgentLlm("tier", "b", "k", complete=complete).step([], [])
    assert len(calls) == 1
    assert calls[0].name == "get_company"
    assert calls[0].arguments["query"] == "ACME SAS"


def test_no_tool_calls_returns_empty() -> None:
    def complete(**_: Any) -> Any:
        return _resp(None)

    assert LiteLLMAgentLlm("tier", "b", "k", complete=complete).step([], []) == []


def test_bad_arguments_degrade_to_empty_dict() -> None:
    def complete(**_: Any) -> Any:
        return _resp([_tc("get_company", "not-json")])

    calls = LiteLLMAgentLlm("tier", "b", "k", complete=complete).step([], [])
    assert calls[0].arguments == {}


def test_errors_become_llm_error() -> None:
    def boom(**_: Any) -> Any:
        raise RuntimeError("gateway down")

    with pytest.raises(LlmError):
        LiteLLMAgentLlm("tier", "b", "k", complete=boom).step([], [])
