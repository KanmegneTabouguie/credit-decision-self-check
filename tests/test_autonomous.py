"""Autonomous agent (authority v3): the model decides; sanctions floor + shadow divergence hold."""

from __future__ import annotations

from credit_decision_self_check.application.ports import ToolCall
from credit_decision_self_check.domain.models import AssessmentRequest, Verdict
from tests.fakes import ScriptedAgentLlm, build_autonomous


def _submit(verdict: str) -> ToolCall:
    args = {"verdict": verdict, "reason": "r", "explanation": "e"}
    return ToolCall(name="submit_decision", arguments=args)


def test_model_decides_go_when_clean() -> None:
    llm = ScriptedAgentLlm(
        [
            [ToolCall(name="get_company", arguments={"query": "ACME SAS"})],
            [ToolCall(name="screen_sanctions", arguments={"name": "ACME SAS"})],
            [_submit("GO")],
        ]
    )
    req = AssessmentRequest(query="ACME SAS", exposure_amount=10_000)
    outcome = build_autonomous(llm).assess(req)
    assert outcome.model_verdict is Verdict.GO
    assert outcome.assessment.verdict is Verdict.GO  # the model's decision stands
    assert outcome.sanctions_floor_applied is False
    assert outcome.diverged is False  # shadow also GO


def test_sanctions_floor_overrides_a_model_go() -> None:
    # DELTA SA has a sanctions hit. The model says GO, but the legal floor forces NO_GO.
    llm = ScriptedAgentLlm(
        [
            [ToolCall(name="get_company", arguments={"query": "DELTA SA"})],
            [ToolCall(name="screen_sanctions", arguments={"name": "DELTA SA"})],
            [_submit("GO")],
        ]
    )
    req = AssessmentRequest(query="DELTA SA", exposure_amount=10_000)
    outcome = build_autonomous(llm).assess(req)
    assert outcome.model_verdict is Verdict.GO
    assert outcome.sanctions_floor_applied is True
    assert outcome.assessment.verdict is Verdict.NO_GO  # floor overrode the model


def test_model_may_diverge_from_the_rules_and_it_is_logged() -> None:
    # GAMMA is in an active collective procedure (shadow = NO_GO). The autonomous model decides GO
    # anyway: the model's call stands (it decides), but the divergence is flagged.
    llm = ScriptedAgentLlm(
        [
            [ToolCall(name="get_company", arguments={"query": "GAMMA SAS"})],
            [ToolCall(name="get_collective_procedure", arguments={})],
            [_submit("GO")],
        ]
    )
    req = AssessmentRequest(query="GAMMA SAS", exposure_amount=10_000)
    outcome = build_autonomous(llm).assess(req)
    assert outcome.model_verdict is Verdict.GO
    assert outcome.shadow_verdict is Verdict.NO_GO
    assert outcome.diverged is True  # the honest finding: model != rules
    assert outcome.sanctions_floor_applied is False
    assert outcome.assessment.verdict is Verdict.GO  # not overridden (only sanctions floor does)


def test_bounded_loop_abstains_if_the_model_never_decides() -> None:
    llm = ScriptedAgentLlm([[ToolCall(name="get_company", arguments={"query": "ACME SAS"})]])
    outcome = build_autonomous(llm, max_steps=2).assess(AssessmentRequest(query="ACME SAS"))
    assert outcome.model_verdict is Verdict.ABSTAIN
    assert outcome.assessment.reason == "max_steps"
