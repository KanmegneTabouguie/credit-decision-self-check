"""LiteLLM tool-calling adapter for the autonomous agent (AgentLlmPort).

Real function-calling via the gateway: the model is given the tool catalog and returns tool calls
(gathering skills or submit_decision). `complete` is injectable so the parse is unit-tested offline.
On any failure the loop fails safe (LlmError -> the agent abstains). Prompt identity in metadata.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from ..application.ports import LlmError, ToolCall
from ..prompts import AGENT_SYSTEM

CompleteFn = Callable[..., Any]


class LiteLLMAgentLlm:
    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str,
        complete: CompleteFn | None = None,
        max_tokens: int = 1024,
    ) -> None:
        self._model = model
        self._base_url = base_url
        self._api_key = api_key
        self._complete = complete
        self._max_tokens = max_tokens

    def step(self, messages: list[dict[str, str]], tools: list[dict[str, Any]]) -> list[ToolCall]:
        complete = self._complete
        if complete is None:
            import litellm

            complete = litellm.completion
        try:
            resp = complete(
                model=f"litellm_proxy/{self._model}",
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=0,
                max_tokens=self._max_tokens,
                api_base=self._base_url,
                api_key=self._api_key,
                metadata=AGENT_SYSTEM.identity(),
            )
            raw_calls = resp.choices[0].message.tool_calls or []
        except Exception as exc:
            raise LlmError(str(exc)) from exc

        calls: list[ToolCall] = []
        for raw in raw_calls:
            try:
                arguments = json.loads(raw.function.arguments or "{}")
            except (ValueError, TypeError):
                arguments = {}
            call_id = getattr(raw, "id", "") or ""
            calls.append(ToolCall(id=call_id, name=raw.function.name, arguments=arguments))
        return calls
