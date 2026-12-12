"""Offline test doubles + builders (fixtures + scripted LLM), so CI needs no network/keys."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from credit_decision_self_check.application.autonomous import AutonomousCreditAgent
from credit_decision_self_check.application.deterministic import DeterministicAssessor
from credit_decision_self_check.application.ports import AuditPort, LlmError, ToolCall, TracePort
from credit_decision_self_check.domain.models import (
    AdvisoryCritique,
    AdvisoryOpinion,
    Assessment,
    ConcernLevel,
    Critique,
)
from credit_decision_self_check.infrastructure.audit import InMemoryAudit
from credit_decision_self_check.infrastructure.fixtures import (
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from credit_decision_self_check.infrastructure.graph import LangGraphReflexion
from evals.config import DATA_PATH, EVAL_CLOCK


class NullTrace:
    @contextmanager
    def span(self, name: str) -> Iterator[None]:
        yield

    def flush(self) -> None:
        return None


class ScriptedLlm:
    """A deterministic LlmPort. Default: faithful. Feed critiques to drive re-fetch / abstain."""

    def __init__(
        self,
        critiques: list[Critique] | None = None,
        draft_text: str = "Grounded explanation.",
        draft_error: bool = False,
        critique_error: bool = False,
    ) -> None:
        self._critiques = critiques or []
        self._index = 0
        self._draft_text = draft_text
        self._draft_error = draft_error
        self._critique_error = critique_error
        self.draft_calls = 0
        self.critique_calls = 0

    def draft(self, assessment: Assessment) -> str:
        self.draft_calls += 1
        if self._draft_error:
            raise LlmError("draft boom")
        return self._draft_text

    def critique(self, assessment: Assessment, draft: str) -> Critique:
        self.critique_calls += 1
        if self._critique_error:
            raise LlmError("critique boom")
        if self._index < len(self._critiques):
            crit = self._critiques[self._index]
            self._index += 1
            return crit
        return Critique(faithful=True)


class ScriptedAdvisor:
    """A deterministic AdvisorPort for the advisory-layer tests."""

    def __init__(
        self,
        concern: ConcernLevel = ConcernLevel.low,
        critiques: list[AdvisoryCritique] | None = None,
    ) -> None:
        self._concern = concern
        self._critiques = critiques or []
        self._index = 0

    def propose(self, assessment: Assessment, exposure: float | None) -> AdvisoryOpinion:
        return AdvisoryOpinion(enabled=True, concern_level=self._concern)

    def critique(self, opinion: AdvisoryOpinion) -> AdvisoryCritique:
        if self._index < len(self._critiques):
            crit = self._critiques[self._index]
            self._index += 1
            return crit
        return AdvisoryCritique(satisfied=True)


class ScriptedAgentLlm:
    """A deterministic AgentLlmPort: replays a fixed sequence of tool-call batches, then stops."""

    def __init__(self, steps: list[list[ToolCall]]) -> None:
        self._steps = steps
        self._index = 0

    def step(self, messages: list[dict[str, str]], tools: list[dict[str, Any]]) -> list[ToolCall]:
        if self._index < len(self._steps):
            batch = self._steps[self._index]
            self._index += 1
            return batch
        return []


def build_autonomous(llm: ScriptedAgentLlm, max_steps: int = 6) -> AutonomousCreditAgent:
    data = load_fixture_data(DATA_PATH)
    registry = FixtureRegistry(data, EVAL_CLOCK)
    insolvency = FixtureInsolvency(data, EVAL_CLOCK)
    screening = FixtureScreening(data, EVAL_CLOCK)
    return AutonomousCreditAgent(
        registry=registry,
        insolvency=insolvency,
        screening=screening,
        clock=EVAL_CLOCK,
        llm=llm,
        audit=InMemoryAudit(),
        shadow=DeterministicAssessor(registry, insolvency, screening, EVAL_CLOCK),
        max_steps=max_steps,
    )


def build_deterministic() -> DeterministicAssessor:
    data = load_fixture_data(DATA_PATH)
    return DeterministicAssessor(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
    )


def build_graph(
    llm: ScriptedLlm | None = None,
    max_rounds: int = 2,
    audit: AuditPort | None = None,
    trace: TracePort | None = None,
) -> LangGraphReflexion:
    data = load_fixture_data(DATA_PATH)
    return LangGraphReflexion(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
        llm=llm or ScriptedLlm(),
        trace=trace or NullTrace(),
        audit=audit or InMemoryAudit(),
        max_rounds=max_rounds,
    )
