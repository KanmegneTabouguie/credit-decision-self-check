"""Unit tests for the pure decision rules (the authority)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from credit_decision_self_check.domain.models import (
    CompanyStatus,
    Counterparty,
    Factor,
    FactorKey,
    FactorOutcome,
    Provenance,
    Verdict,
)
from credit_decision_self_check.domain.rules import classify_outcome, decide, is_stale

NOW = datetime(2026, 12, 12, tzinfo=UTC)
_PROV = Provenance(source="test", ref="x")


def _factor(key: FactorKey, value: str, days_ago: int = 0) -> Factor:
    return Factor(
        key=key,
        value=value,
        outcome=classify_outcome(key, value),
        provenance=_PROV,
        fetched_at=NOW - timedelta(days=days_ago),
    )


def _cp(status: CompanyStatus = CompanyStatus.active, age_days: int = 3000) -> Counterparty:
    return Counterparty(
        siren="552100554",
        name="ACME SAS",
        legal_form="SAS",
        age_days=age_days,
        status=status,
        fetched_at=NOW,
    )


def _full_factors(
    status: CompanyStatus = CompanyStatus.active,
    collective: str = "none",
    sanctions: str = "clear",
    age_days: int = 3000,
    registry_days_ago: int = 0,
    sanctions_days_ago: int = 0,
) -> list[Factor]:
    return [
        _factor(FactorKey.existence, "exists", registry_days_ago),
        _factor(FactorKey.activity_status, status.value, registry_days_ago),
        _factor(FactorKey.age, str(age_days), registry_days_ago),
        _factor(FactorKey.identity, status.value, registry_days_ago),
        _factor(FactorKey.collective_procedure, collective),
        _factor(FactorKey.sanctions_pep, sanctions, days_ago=sanctions_days_ago),
    ]


def test_healthy_company_is_go() -> None:
    result = decide(_cp(), _full_factors(), NOW)
    assert result.verdict is Verdict.GO
    assert result.red_flags == []


def test_active_collective_procedure_is_no_go() -> None:
    result = decide(_cp(), _full_factors(collective="redressement_judiciaire"), NOW)
    assert result.verdict is Verdict.NO_GO
    assert result.red_flags == [FactorKey.collective_procedure]


def test_sanctions_hit_is_no_go() -> None:
    result = decide(_cp(), _full_factors(sanctions="hit:1"), NOW)
    assert result.verdict is Verdict.NO_GO
    assert result.red_flags == [FactorKey.sanctions_pep]


def test_ceased_company_blocks_on_identity() -> None:
    result = decide(
        _cp(status=CompanyStatus.ceased),
        _full_factors(status=CompanyStatus.ceased),
        NOW,
    )
    assert result.verdict is Verdict.NO_GO
    assert result.red_flags == [FactorKey.identity]


def test_too_young_abstains() -> None:
    result = decide(_cp(age_days=200), _full_factors(age_days=200), NOW)
    assert result.verdict is Verdict.ABSTAIN
    assert result.reason == "age<12m"


def test_stale_sanctions_abstains() -> None:
    result = decide(_cp(), _full_factors(sanctions_days_ago=3), NOW)
    assert result.verdict is Verdict.ABSTAIN
    assert result.reason == "stale:sanctions_pep"


def test_missing_factor_abstains() -> None:
    partial = [f for f in _full_factors() if f.key is not FactorKey.sanctions_pep]
    result = decide(_cp(), partial, NOW)
    assert result.verdict is Verdict.ABSTAIN
    assert result.reason == "missing:sanctions_pep"


def test_hard_flag_wins_over_abstain_conditions() -> None:
    # A sanctions hit on a too-young company is still NO_GO (hard flags evaluated first).
    result = decide(_cp(age_days=200), _full_factors(sanctions="hit:1", age_days=200), NOW)
    assert result.verdict is Verdict.NO_GO


def test_is_stale_thresholds() -> None:
    assert is_stale(_factor(FactorKey.sanctions_pep, "clear", days_ago=2), NOW) is True
    assert is_stale(_factor(FactorKey.sanctions_pep, "clear", days_ago=0), NOW) is False
    assert is_stale(_factor(FactorKey.age, "3000", days_ago=40), NOW) is True
    assert is_stale(_factor(FactorKey.age, "3000", days_ago=10), NOW) is False


def test_classify_outcome() -> None:
    assert classify_outcome(FactorKey.sanctions_pep, "hit:2") is FactorOutcome.blocking
    assert classify_outcome(FactorKey.collective_procedure, "none") is FactorOutcome.neutral
    assert classify_outcome(FactorKey.identity, "ceased") is FactorOutcome.blocking
    assert classify_outcome(FactorKey.identity, "active") is FactorOutcome.neutral


def test_decide_is_deterministic() -> None:
    # Recomputing from the same factors yields the same verdict (the cannot-upgrade foundation).
    factors = _full_factors()
    assert decide(_cp(), factors, NOW).verdict is decide(_cp(), factors, NOW).verdict
