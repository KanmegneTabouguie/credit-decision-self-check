"""Composition root. Fixtures are the data-ports (offline gate); the LLM Reflexion graph wires in
only when a LiteLLM gateway is set; else the deterministic engine runs (both expose `.assess`).
"""

from __future__ import annotations

from pathlib import Path

from .application.advisory import AdvisoryLayer
from .application.agent import AgentDecider
from .application.autonomous import AutonomousCreditAgent
from .application.deterministic import DeterministicAssessor
from .application.ports import (
    FinancialsPort,
    GuidelinePort,
    InsolvencyPort,
    RegistryPort,
    ScreeningPort,
)
from .domain.models import (
    AdvisoryOpinion,
    AgentOutcome,
    Assessment,
    AssessmentRequest,
    AutonomousOutcome,
)
from .infrastructure.audit import InMemoryAudit
from .infrastructure.bodacc_http import HttpInsolvency
from .infrastructure.clock import SystemClock
from .infrastructure.financials_recherche import RechercheEntreprisesFinancials
from .infrastructure.fixtures import (
    FixtureFinancials,
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from .infrastructure.graph import LangGraphReflexion
from .infrastructure.langfuse_trace import build_tracer
from .infrastructure.litellm_advisor import LiteLLMAdvisor
from .infrastructure.litellm_agent import LiteLLMAgentLlm
from .infrastructure.litellm_llm import LiteLLMLlm
from .infrastructure.policy import load_credit_policy
from .infrastructure.registry_http import HttpRegistry
from .infrastructure.screening import StubScreening
from .infrastructure.settings import Settings

_DATA = Path(__file__).resolve().parents[2] / "data"
DATA_PATH = _DATA / "counterparties.json"
POLICY_PATH = _DATA / "credit_policy.json"


def _build_guidelines(settings: Settings) -> GuidelinePort | None:
    """Live guideline RAG over pgvector (LangChain), only when a database + gateway are configured.
    Offline/CI has no DATABASE_URL, so guidelines are disabled and nothing is cited (cited-only
    never changes the verdict). The LangChain import is lazy so the offline path never needs it."""
    if not (settings.database_url and settings.has_litellm):
        return None
    from .infrastructure.langchain_guidelines import LangChainPgVectorGuidelines

    return LangChainPgVectorGuidelines(
        database_url=settings.database_url,
        embed_model=settings.embed_model,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
    )


def _build_ports(
    settings: Settings, clock: SystemClock
) -> tuple[RegistryPort, InsolvencyPort, ScreeningPort, FinancialsPort]:
    """Live open-data ports when CREDIT_LIVE is set (Recherche d'entreprises / BODACC / GLEIF; INPI
    filed accounts). Sanctions screening is a stub until #1 yente is wired, so a live GO requires
    that screen; filed accounts need INPI creds (else None). Else fixtures (the offline gate)."""
    if settings.credit_live:
        return (
            HttpRegistry(clock),
            HttpInsolvency(clock),
            StubScreening(clock),
            # recherche-entreprises exposes resultat net (a net-loss concern), no key / no block;
            # the INPI adapter (financials_http.py, real equity -> hard flag) waits on RNE rights.
            RechercheEntreprisesFinancials(clock),
        )
    data = load_fixture_data(DATA_PATH)
    return (
        FixtureRegistry(data, clock),
        FixtureInsolvency(data, clock),
        FixtureScreening(data, clock),
        FixtureFinancials(data, clock),
    )


def build_assessor(settings: Settings | None = None) -> DeterministicAssessor | LangGraphReflexion:
    settings = settings or Settings.from_env()
    clock = SystemClock()
    policy = load_credit_policy(POLICY_PATH)
    guidelines = _build_guidelines(settings)
    registry, insolvency, screening, financials = _build_ports(settings, clock)

    if not settings.has_litellm:
        return DeterministicAssessor(
            registry, insolvency, screening, clock, policy, guidelines, financials
        )

    llm = LiteLLMLlm(
        model=settings.litellm_model_tier,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
        max_tokens=settings.reflexion_token_cap,
    )
    trace = build_tracer(
        enabled=settings.langfuse_enabled,
        host=settings.langfuse_host,
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
    )
    return LangGraphReflexion(
        registry=registry,
        insolvency=insolvency,
        screening=screening,
        clock=clock,
        llm=llm,
        trace=trace,
        audit=InMemoryAudit(),
        max_rounds=settings.reflexion_max_rounds,
        policy=policy,
        guidelines=guidelines,
        financials=financials,
    )


def assess(query: str, settings: Settings | None = None) -> Assessment:
    return build_assessor(settings).assess(AssessmentRequest(query=query))


def build_advisory(settings: Settings | None = None) -> AdvisoryLayer:
    """The advisory layer is OFF by default; querying it then raises a documented parked error."""
    settings = settings or Settings.from_env()
    advisor = LiteLLMAdvisor(
        model=settings.litellm_model_tier,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
    )
    return AdvisoryLayer(advisor, enabled=settings.advisory_enabled)


def assess_advisory(
    assessment: Assessment, exposure: float | None = None, settings: Settings | None = None
) -> AdvisoryOpinion:
    return build_advisory(settings).assess(assessment, exposure)


def build_agent(settings: Settings | None = None) -> AgentDecider:
    """The graded-autonomy agent. Autonomy is OFF by default (kill-switch); when ON, a grounded GO
    under the exposure ceiling with a low/medium concern lets the agent act on its own."""
    settings = settings or Settings.from_env()
    advisor = LiteLLMAdvisor(
        model=settings.litellm_model_tier,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
    )
    # The concern is needed to route autonomy, so the advisory runs when autonomy is on.
    advisory = AdvisoryLayer(advisor, enabled=settings.autonomy_enabled)
    return AgentDecider(
        assessor=build_assessor(settings),
        advisory=advisory,
        audit=InMemoryAudit(),
        clock=SystemClock(),
        autonomy_enabled=settings.autonomy_enabled,
        policy=load_credit_policy(POLICY_PATH),
    )


def decide(
    query: str, exposure: float | None = None, settings: Settings | None = None
) -> AgentOutcome:
    return build_agent(settings).decide(AssessmentRequest(query=query, exposure_amount=exposure))


def build_autonomous_agent(settings: Settings | None = None) -> AutonomousCreditAgent:
    """Authority v3: the fully-autonomous agent (the MODEL decides). Behind a kill-switch; the
    deterministic engine runs in shadow and the sanctions legal floor still overrides a GO."""
    settings = settings or Settings.from_env()
    clock = SystemClock()
    policy = load_credit_policy(POLICY_PATH)
    registry, insolvency, screening, financials = _build_ports(settings, clock)
    llm = LiteLLMAgentLlm(
        model=settings.litellm_model_tier,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
    )
    shadow = DeterministicAssessor(
        registry, insolvency, screening, clock, policy, financials=financials
    )
    return AutonomousCreditAgent(
        registry=registry,
        insolvency=insolvency,
        screening=screening,
        clock=clock,
        llm=llm,
        audit=InMemoryAudit(),
        shadow=shadow,
    )


def decide_autonomous(
    query: str, exposure: float | None = None, settings: Settings | None = None
) -> AutonomousOutcome:
    settings = settings or Settings.from_env()
    if not settings.agent_autonomous:
        raise RuntimeError("autonomous agent is OFF (AGENT_AUTONOMOUS=false); kill-switch engaged")
    request = AssessmentRequest(query=query, exposure_amount=exposure)
    return build_autonomous_agent(settings).assess(request)
