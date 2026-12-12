"""Graded-autonomy (authority v2): the model routes, the code keeps the veto.

Agent acts alone only on a grounded GO, under the exposure ceiling, with a low/medium concern.
Hard flags (NO_GO), ABSTAIN, high concern, over-ceiling, or the kill-switch -> human approval.
"""

from __future__ import annotations

from credit_decision_self_check.application.advisory import AdvisoryLayer
from credit_decision_self_check.application.agent import AgentDecider
from credit_decision_self_check.domain.models import (
    AssessmentRequest,
    AutonomyRoute,
    ConcernLevel,
    CreditPolicy,
    Verdict,
)
from credit_decision_self_check.domain.rules import route
from credit_decision_self_check.infrastructure.audit import InMemoryAudit
from evals.config import EVAL_CLOCK
from tests.fakes import ScriptedAdvisor, build_deterministic

_CEILING = 50000.0


def _agent(
    concern: ConcernLevel = ConcernLevel.low, enabled: bool = True, ceiling: float = _CEILING
) -> AgentDecider:
    return AgentDecider(
        assessor=build_deterministic(),
        advisory=AdvisoryLayer(ScriptedAdvisor(concern=concern), enabled=enabled),
        audit=InMemoryAudit(),
        clock=EVAL_CLOCK,
        autonomy_enabled=enabled,
        policy=CreditPolicy(exposure_ceiling_eur=ceiling),
    )


# --- the pure rule -----------------------------------------------------------
def test_route_go_low_is_agent_auto() -> None:
    r = route(Verdict.GO, ConcernLevel.low, 1000, _CEILING, autonomy_enabled=True)
    assert r.route is AutonomyRoute.agent_auto


def test_route_go_high_is_human() -> None:
    r = route(Verdict.GO, ConcernLevel.high, 1000, _CEILING, autonomy_enabled=True)
    assert r.route is AutonomyRoute.human_approval and r.reason == "concern:high"


def test_route_over_ceiling_is_human_even_if_low() -> None:
    r = route(Verdict.GO, ConcernLevel.low, 999_999, _CEILING, autonomy_enabled=True)
    assert r.route is AutonomyRoute.human_approval and r.reason == "exposure_over_ceiling"


def test_route_no_go_is_human_veto() -> None:
    r = route(Verdict.NO_GO, ConcernLevel.low, 10, _CEILING, autonomy_enabled=True)
    assert r.route is AutonomyRoute.human_approval and r.reason == "verdict:NO_GO"


def test_route_kill_switch_forces_human() -> None:
    r = route(Verdict.GO, ConcernLevel.low, 10, _CEILING, autonomy_enabled=False)
    assert r.route is AutonomyRoute.human_approval and r.reason == "autonomy_disabled"


def test_route_no_concern_is_human() -> None:
    r = route(Verdict.GO, None, 10, _CEILING, autonomy_enabled=True)
    assert r.route is AutonomyRoute.human_approval and r.reason == "no_risk_judgement"


# --- the agent end to end (over fixtures + scripted concern) -----------------
def test_agent_acts_alone_on_go_low_small_exposure() -> None:
    outcome = _agent(concern=ConcernLevel.low).decide(
        AssessmentRequest(query="ACME SAS", exposure_amount=10_000)
    )
    assert outcome.assessment.verdict is Verdict.GO
    assert outcome.route is AutonomyRoute.agent_auto
    assert outcome.provisional is True


def test_agent_escalates_high_concern() -> None:
    outcome = _agent(concern=ConcernLevel.high).decide(
        AssessmentRequest(query="ACME SAS", exposure_amount=10_000)
    )
    assert outcome.route is AutonomyRoute.human_approval
    assert outcome.provisional is False


def test_agent_escalates_hard_flag_without_consulting_model() -> None:
    # GAMMA has an active collective procedure (NO_GO) -> human, regardless of any model concern.
    outcome = _agent(concern=ConcernLevel.low).decide(AssessmentRequest(query="GAMMA SAS"))
    assert outcome.assessment.verdict is Verdict.NO_GO
    assert outcome.route is AutonomyRoute.human_approval
    assert outcome.concern_level is None  # the model was never consulted on a hard-flagged case


def test_agent_kill_switch_escalates_everything() -> None:
    outcome = _agent(concern=ConcernLevel.low, enabled=False).decide(
        AssessmentRequest(query="ACME SAS", exposure_amount=10_000)
    )
    assert outcome.route is AutonomyRoute.human_approval
    assert outcome.reason == "autonomy_disabled"
