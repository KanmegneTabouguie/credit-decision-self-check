"""Filed-accounts financial factor (INPI/RNE): additive, grounded, verdict-affecting.

Negative equity -> a hard flag (NO_GO). Healthy equity -> GO with a cited financial factor. A firm
with no filed accounts is unaffected (financial_health is not required -> no spurious ABSTAIN).
"""

from __future__ import annotations

from credit_decision_self_check.application.deterministic import DeterministicAssessor
from credit_decision_self_check.domain.models import AssessmentRequest, FactorKey, Verdict
from credit_decision_self_check.infrastructure.fixtures import (
    FixtureFinancials,
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from evals.config import DATA_PATH, EVAL_CLOCK


def _assessor(with_financials: bool) -> DeterministicAssessor:
    data = load_fixture_data(DATA_PATH)
    return DeterministicAssessor(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
        financials=FixtureFinancials(data, EVAL_CLOCK) if with_financials else None,
    )


def test_negative_equity_is_a_hard_flag_no_go() -> None:
    outcome = _assessor(with_financials=True).assess(AssessmentRequest(query="OMEGA SARL"))
    assert outcome.verdict is Verdict.NO_GO
    assert outcome.reason == "hard_flag"
    assert FactorKey.financial_health in outcome.red_flags
    fin = next(f for f in outcome.factors if f.key is FactorKey.financial_health)
    assert fin.value == "negative_equity"
    assert fin.provenance.source == "inpi-rne"  # grounded, cited to the filing


def test_healthy_equity_stays_go_with_a_cited_financial_factor() -> None:
    outcome = _assessor(with_financials=True).assess(AssessmentRequest(query="SIGMA SAS"))
    assert outcome.verdict is Verdict.GO
    fin = next(f for f in outcome.factors if f.key is FactorKey.financial_health)
    assert fin.value == "ok"
    assert fin.provenance.source


def test_company_without_filed_accounts_is_unaffected() -> None:
    # ACME has no financials record -> no financial_health factor, verdict unchanged (not ABSTAIN)
    outcome = _assessor(with_financials=True).assess(AssessmentRequest(query="ACME SAS"))
    assert outcome.verdict is Verdict.GO
    assert all(f.key is not FactorKey.financial_health for f in outcome.factors)


def test_fixture_returns_none_when_no_accounts_filed() -> None:
    data = load_fixture_data(DATA_PATH)
    fin = FixtureFinancials(data, EVAL_CLOCK)
    assert fin.get_financials("552100554") is None  # ACME, no accounts
    acc = fin.get_financials("552100563")  # OMEGA
    assert acc is not None and acc.equity_eur < 0
