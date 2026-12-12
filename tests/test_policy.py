"""The institution's hard credit policy is a configurable code VETO (excluded sectors, min age)."""

from __future__ import annotations

from credit_decision_self_check.application.deterministic import DeterministicAssessor
from credit_decision_self_check.domain.models import AssessmentRequest, CreditPolicy, Verdict
from credit_decision_self_check.infrastructure.fixtures import (
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from credit_decision_self_check.infrastructure.policy import load_credit_policy
from evals.config import DATA_PATH, EVAL_CLOCK


def _assessor(policy: CreditPolicy) -> DeterministicAssessor:
    data = load_fixture_data(DATA_PATH)
    return DeterministicAssessor(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
        policy=policy,
    )


def test_excluded_sector_is_no_go() -> None:
    policy = CreditPolicy(excluded_naf_prefixes=["92"])  # e.g. gambling
    outcome = _assessor(policy).assess(AssessmentRequest(query="CASINO CO"))
    assert outcome.verdict is Verdict.NO_GO
    assert outcome.reason == "policy:excluded_sector"


def test_excluded_sector_is_go_when_not_in_policy() -> None:
    # Same company, but the policy does not exclude its sector -> no policy veto.
    outcome = _assessor(CreditPolicy(excluded_naf_prefixes=[])).assess(
        AssessmentRequest(query="CASINO CO")
    )
    assert outcome.verdict is Verdict.GO


def test_policy_min_age_is_configurable() -> None:
    # ACME is ~11 years old; a 240-month (20y) policy minimum makes it ABSTAIN.
    req = AssessmentRequest(query="ACME SAS")
    outcome = _assessor(CreditPolicy(min_age_months=240)).assess(req)
    assert outcome.verdict is Verdict.ABSTAIN
    assert outcome.reason == "age<240m"


def test_policy_loads_from_config() -> None:
    policy = load_credit_policy(DATA_PATH.parent / "credit_policy.json")
    assert policy.excluded_naf_prefixes == ["92"]
    assert policy.exposure_ceiling_eur == 50000
