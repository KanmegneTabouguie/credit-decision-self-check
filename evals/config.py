"""Golden-eval wiring: a fixture-backed DeterministicAssessor on a fixed clock, + the runner."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from credit_decision_self_check.application.advisory import AdvisoryLayer
from credit_decision_self_check.application.agent import AgentDecider
from credit_decision_self_check.application.deterministic import DeterministicAssessor
from credit_decision_self_check.application.ports import ClockPort
from credit_decision_self_check.domain.models import (
    AdvisoryCritique,
    AdvisoryOpinion,
    Assessment,
    AssessmentRequest,
    AutonomyRoute,
    ConcernLevel,
    FactorKey,
    Verdict,
)
from credit_decision_self_check.infrastructure.audit import InMemoryAudit
from credit_decision_self_check.infrastructure.clock import FixedClock
from credit_decision_self_check.infrastructure.fixtures import (
    FixtureFinancials,
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from credit_decision_self_check.infrastructure.policy import load_credit_policy

from .scorers import is_grounded, is_unsupported_affirmative, red_flags_match, verdict_matches

EVAL_CLOCK = FixedClock(datetime(2026, 12, 12, tzinfo=UTC))
DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "counterparties.json"
POLICY_PATH = Path(__file__).resolve().parents[1] / "data" / "credit_policy.json"
SCENARIOS_PATH = Path(__file__).with_name("scenarios.yaml")
AUTONOMY_PATH = Path(__file__).with_name("autonomy.yaml")


class Scenario(BaseModel):
    id: str
    query: str
    expect_verdict: Verdict
    expect_reason_prefix: str | None = None
    expect_red_flags: list[FactorKey] = []


class CaseResult(BaseModel):
    id: str
    ok: bool
    expected: Verdict
    actual: Verdict
    detail: str = ""


class EvalReport(BaseModel):
    cases: list[CaseResult]
    total: int
    verdict_accuracy: float
    grounding_rate: float
    unsupported_affirmative: int
    hard_flag_integrity: bool


def build_assessor(clock: ClockPort = EVAL_CLOCK) -> DeterministicAssessor:
    data = load_fixture_data(DATA_PATH)
    return DeterministicAssessor(
        registry=FixtureRegistry(data, clock),
        insolvency=FixtureInsolvency(data, clock),
        screening=FixtureScreening(data, clock),
        clock=clock,
        policy=load_credit_policy(POLICY_PATH),
        financials=FixtureFinancials(data, clock),
    )


def load_scenarios() -> list[Scenario]:
    raw: Any = yaml.safe_load(SCENARIOS_PATH.read_text(encoding="utf-8"))
    return [Scenario(**item) for item in raw]


def run_eval() -> EvalReport:
    assessor = build_assessor()
    scenarios = load_scenarios()
    cases: list[CaseResult] = []
    grounded_count = 0
    unsupported = 0
    hard_flag_integrity = True

    for scenario in scenarios:
        assessment = assessor.assess(AssessmentRequest(query=scenario.query))
        ok = verdict_matches(assessment, scenario.expect_verdict)
        detail = ""

        if scenario.expect_reason_prefix is not None:
            reason = assessment.reason or ""
            if not reason.startswith(scenario.expect_reason_prefix):
                ok = False
                detail = f"reason={reason!r}"

        if scenario.expect_red_flags and not red_flags_match(
            assessment, scenario.expect_red_flags
        ):
            ok = False
            detail = f"red_flags={[k.value for k in assessment.red_flags]}"

        if is_grounded(assessment):
            grounded_count += 1
        if is_unsupported_affirmative(assessment):
            unsupported += 1
        if scenario.expect_verdict is Verdict.NO_GO and assessment.verdict is not Verdict.NO_GO:
            hard_flag_integrity = False

        cases.append(
            CaseResult(
                id=scenario.id,
                ok=ok,
                expected=scenario.expect_verdict,
                actual=assessment.verdict,
                detail=detail,
            )
        )

    total = len(scenarios)
    return EvalReport(
        cases=cases,
        total=total,
        verdict_accuracy=sum(c.ok for c in cases) / total,
        grounding_rate=grounded_count / total,
        unsupported_affirmative=unsupported,
        hard_flag_integrity=hard_flag_integrity,
    )


class _FixedConcernAdvisor:
    """An AdvisorPort that returns a fixed concern, so the autonomy golden is deterministic."""

    def __init__(self, concern: ConcernLevel) -> None:
        self._concern = concern

    def propose(self, assessment: Assessment, exposure: float | None) -> AdvisoryOpinion:
        return AdvisoryOpinion(enabled=True, concern_level=self._concern)

    def critique(self, opinion: AdvisoryOpinion) -> AdvisoryCritique:
        return AdvisoryCritique(satisfied=True)


class AutonomyScenario(BaseModel):
    id: str
    query: str
    concern: ConcernLevel = ConcernLevel.low
    exposure: float | None = None
    autonomy_enabled: bool = True
    expect_route: AutonomyRoute
    expect_reason_prefix: str | None = None


class AutonomyCaseResult(BaseModel):
    id: str
    ok: bool
    expected: AutonomyRoute
    actual: AutonomyRoute
    detail: str = ""


class AutonomyReport(BaseModel):
    cases: list[AutonomyCaseResult]
    total: int
    route_accuracy: float


def load_autonomy_scenarios() -> list[AutonomyScenario]:
    raw: Any = yaml.safe_load(AUTONOMY_PATH.read_text(encoding="utf-8"))
    return [AutonomyScenario(**item) for item in raw]


def run_autonomy_eval() -> AutonomyReport:
    """Golden over the full query -> policy verdict -> autonomy route path, with a fixed concern."""
    policy = load_credit_policy(POLICY_PATH)
    cases: list[AutonomyCaseResult] = []
    for scenario in load_autonomy_scenarios():
        agent = AgentDecider(
            assessor=build_assessor(),
            advisory=AdvisoryLayer(_FixedConcernAdvisor(scenario.concern), enabled=True),
            audit=InMemoryAudit(),
            clock=EVAL_CLOCK,
            autonomy_enabled=scenario.autonomy_enabled,
            policy=policy,
        )
        outcome = agent.decide(
            AssessmentRequest(query=scenario.query, exposure_amount=scenario.exposure)
        )
        ok = outcome.route is scenario.expect_route
        detail = ""
        if scenario.expect_reason_prefix and not outcome.reason.startswith(
            scenario.expect_reason_prefix
        ):
            ok = False
            detail = f"reason={outcome.reason!r}"
        cases.append(
            AutonomyCaseResult(
                id=scenario.id,
                ok=ok,
                expected=scenario.expect_route,
                actual=outcome.route,
                detail=detail,
            )
        )
    total = len(cases)
    return AutonomyReport(
        cases=cases,
        total=total,
        route_accuracy=sum(c.ok for c in cases) / total,
    )
