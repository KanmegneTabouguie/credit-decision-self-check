"""Pure domain models for the SME credit self-check (no I/O, no framework)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Verdict(StrEnum):
    GO = "GO"  # eligible for human review (never "approved")
    NO_GO = "NO_GO"  # a hard red flag fired
    ABSTAIN = "ABSTAIN"  # insufficient / stale / ambiguous evidence -> refer to a human


class FactorKey(StrEnum):
    existence = "existence"
    activity_status = "activity_status"
    age = "age"
    collective_procedure = "collective_procedure"
    sanctions_pep = "sanctions_pep"
    identity = "identity"
    financial_health = "financial_health"  # from filed annual accounts (optional, additive)


class FactorOutcome(StrEnum):
    neutral = "neutral"
    concern = "concern"
    blocking = "blocking"  # a hard red flag


class CompanyStatus(StrEnum):
    active = "active"
    ceased = "ceased"
    struck_off = "struck_off"
    unknown = "unknown"


class ConcernLevel(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Decision(StrEnum):
    approve_review = "approve_review"
    decline = "decline"
    escalate = "escalate"


class AutonomyRoute(StrEnum):
    agent_auto = "agent_auto"  # agent acts on its own (provisional, reversible, audited)
    human_approval = "human_approval"  # escalated: a human must approve before anything proceeds


class Provenance(BaseModel):
    model_config = {"frozen": True}

    source: str  # e.g. "recherche-entreprises", "bodacc", "gleif", "screen_entity"
    ref: str  # the record id / query echoed back


class Factor(BaseModel):
    model_config = {"frozen": True}

    key: FactorKey
    value: str
    outcome: FactorOutcome
    provenance: Provenance
    fetched_at: datetime


class Counterparty(BaseModel):
    model_config = {"frozen": True}

    siren: str
    name: str
    legal_form: str
    age_days: int
    status: CompanyStatus
    fetched_at: datetime  # registry fetch time (freshness of registry-derived factors)
    lei: str | None = None
    naf: str | None = None  # principal activity code (sector), for policy exclusions
    provenance: list[Provenance] = Field(default_factory=list)


class Financials(BaseModel):
    """Filed annual accounts (comptes annuels), e.g. from INPI/RNE. Optional, additive evidence.

    Negative equity (capitaux propres negatifs) is a legally-recognised distress signal in France
    (reconstitution obligation), so it is treated as a hard flag - not an invented credit score."""

    model_config = {"frozen": True}

    siren: str
    fiscal_year: int
    equity_eur: float | None = None  # capitaux propres (INPI/Pappers); None from sources without it
    net_result_eur: float | None = None  # resultat net (recherche-entreprises exposes this)
    turnover_eur: float | None = None  # chiffre d'affaires
    source: str = "inpi-rne"
    fetched_at: datetime


class CreditPolicy(BaseModel):
    """The institution's hard credit policy (configurable). Consulted by the code as a VETO."""

    model_config = {"frozen": True}

    min_age_months: int = 12
    excluded_naf_prefixes: list[str] = Field(default_factory=list)
    exposure_ceiling_eur: float = 50000.0
    auto_allowed_concerns: list[ConcernLevel] = Field(
        default_factory=lambda: [ConcernLevel.low, ConcernLevel.medium]
    )


class GuidelineSnippet(BaseModel):
    """A cited passage from a public guideline (e.g. EBA GL 2020/06). Transparency only."""

    model_config = {"frozen": True}

    source: str
    section: str
    text: str


class Resolution(BaseModel):
    """Outcome of resolving a counterparty query against the registry."""

    model_config = {"frozen": True}

    counterparty: Counterparty | None = None
    ambiguous: bool = False  # several matches -> ABSTAIN with a distinct reason


class Reflection(BaseModel):
    model_config = {"frozen": True}

    rounds: int = 0
    revised: bool = False
    notes: list[str] = Field(default_factory=list)


class Assessment(BaseModel):
    model_config = {"frozen": True}

    assessment_id: str
    verdict: Verdict
    counterparty: Counterparty | None
    factors: list[Factor] = Field(default_factory=list)
    red_flags: list[FactorKey] = Field(default_factory=list)
    provenance: list[Provenance] = Field(default_factory=list)
    explanation: str = ""
    reason: str | None = None
    reflection: Reflection = Reflection()
    guidelines: list[GuidelineSnippet] = Field(default_factory=list)


class AssessmentRequest(BaseModel):
    model_config = {"frozen": True}

    query: str  # SIREN or company name
    exposure_amount: float | None = None  # logged context only; no amount-based decision rule (MVP)
    exposure_currency: str = "EUR"
    session_id: str | None = None


class Signal(BaseModel):
    model_config = {"frozen": True}

    key: str
    observation: str
    cited_evidence: str
    confidence: float


class AdvisoryOpinion(BaseModel):
    """Feature-gated, non-binding soft-signal judgement. Never changes the verdict."""

    model_config = {"frozen": True}

    enabled: bool
    concern_level: ConcernLevel | None = None
    signals: list[Signal] = Field(default_factory=list)
    reflection: Reflection = Reflection()
    disclaimer: str = (
        "AI-generated, non-determinative advisory. It does not affect the verdict "
        "and does not constitute a credit decision."
    )


class HumanDecision(BaseModel):
    model_config = {"frozen": True}

    assessment_id: str
    decision: Decision
    analyst: str
    decided_at: datetime
    note: str | None = None


class AutonomousOutcome(BaseModel):
    """Result of the fully-autonomous agent: the MODEL decides the verdict. The deterministic engine
    runs in shadow (divergence, not override); only the sanctions legal floor can override a GO."""

    model_config = {"frozen": True}

    assessment: Assessment  # the final, returned assessment (after the sanctions floor)
    model_verdict: Verdict  # what the model decided (before the floor)
    shadow_verdict: Verdict  # what the deterministic rules would have said
    diverged: bool  # model_verdict != shadow_verdict (the honest finding)
    sanctions_floor_applied: bool  # a GO on a sanctions hit was overridden to NO_GO (legal)
    steps: int


class AgentOutcome(BaseModel):
    """The agent's graded-autonomy outcome (authority v2): the model routes, the code keeps veto."""

    model_config = {"frozen": True}

    assessment: Assessment
    concern_level: ConcernLevel | None  # the model's risk judgement (None when not computed)
    route: AutonomyRoute
    provisional: bool  # True only when the agent acted on its own (reversible, audited)
    reason: str
    exposure: float | None
    exposure_ceiling: float


class Critique(BaseModel):
    """The model's self-critique of its own draft explanation. Drives re-fetch / abstain only."""

    model_config = {"frozen": True}

    faithful: bool  # every stated factor is backed by a gathered factor, nothing missed or stale
    missing_factor: FactorKey | None = None  # a factor the draft leaned on but was not grounded
    stale: bool = False
    note: str = ""


class AdvisoryCritique(BaseModel):
    """The advisor's self-critique of its own soft-signal judgement (drives a bounded revision)."""

    model_config = {"frozen": True}

    satisfied: bool
    revised_concern: ConcernLevel | None = None
    note: str = ""


class AuditRecord(BaseModel):
    """Traceability record (AI-Act Art. 12). Written fail-closed before an assessment returns."""

    model_config = {"frozen": True}

    assessment_id: str
    query: str
    verdict: Verdict
    factors: list[Factor] = Field(default_factory=list)
    reason: str | None = None
    reflection: Reflection = Reflection()
    created_at: datetime
