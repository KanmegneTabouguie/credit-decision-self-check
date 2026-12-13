"""Ports (Protocols). Adapters live in infrastructure/.

MVP-core needs Registry/Insolvency/Screening/Clock. The live/Reflexion layer adds Llm/Trace/Audit.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel

from ..domain.models import (
    AdvisoryCritique,
    AdvisoryOpinion,
    Assessment,
    AssessmentRequest,
    AuditRecord,
    Critique,
    Factor,
    Financials,
    GuidelineSnippet,
    Resolution,
)


class RegistryPort(Protocol):
    """Company registry (Recherche d'entreprises / SIRENE, with GLEIF folded in for the fixture)."""

    def resolve(self, query: str) -> Resolution: ...


class InsolvencyPort(Protocol):
    """Collective-procedure lookup (BODACC)."""

    def collective_procedure(self, siren: str) -> Factor: ...


class ScreeningPort(Protocol):
    """Sanctions / PEP screening (reuses #1 screen_entity: yente + OpenSanctions)."""

    def screen_entity(self, name: str, extra: dict[str, str]) -> Factor: ...


class FinancialsPort(Protocol):
    """Filed annual accounts (comptes annuels) from INPI/RNE. Optional: None when none are filed."""

    def get_financials(self, siren: str) -> Financials | None: ...


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class Assessor(Protocol):
    """Either the no-LLM DeterministicAssessor or the LangGraph Reflexion agent."""

    def assess(self, request: AssessmentRequest) -> Assessment: ...


class LlmError(Exception):
    """Raised by an LlmPort adapter on failure / budget exceeded. The loop fails safe to ABSTAIN."""


class LlmPort(Protocol):
    """The model drafts and critiques its own explanation. It never sets the verdict."""

    def draft(self, assessment: Assessment) -> str: ...

    def critique(self, assessment: Assessment, draft: str) -> Critique: ...


class GuidelinePort(Protocol):
    """Retrieves cited passages from a public guideline corpus (EBA GL). Transparency only."""

    def retrieve(self, query: str, k: int) -> list[GuidelineSnippet]: ...


class AdvisoryParkedError(Exception):
    """Raised when the advisory layer is queried while OFF (feature-gated, reversible)."""


class AdvisorPort(Protocol):
    """Non-binding soft-signal judge. It informs a human; it never touches the verdict."""

    def propose(self, assessment: Assessment, exposure: float | None) -> AdvisoryOpinion: ...

    def critique(self, opinion: AdvisoryOpinion) -> AdvisoryCritique: ...


class TracePort(Protocol):
    def span(self, name: str) -> AbstractContextManager[None]: ...

    def flush(self) -> None: ...


class ToolCall(BaseModel):
    """A skill the autonomous agent chose to invoke this turn."""

    model_config = {"frozen": True}

    id: str = ""
    name: str
    arguments: dict[str, Any] = {}


class AgentLlmPort(Protocol):
    """The autonomous agent's model: given the conversation + the tool catalog, it chooses the next
    tool calls (gathering skills, or submit_decision to finalise). It can loop."""

    def step(
        self, messages: list[dict[str, str]], tools: list[dict[str, Any]]
    ) -> list[ToolCall]: ...


class AuditPort(Protocol):
    def record(self, record: AuditRecord) -> None: ...
