"""The fixture adapters resolve and gather as the live ports will."""

from __future__ import annotations

from credit_decision_self_check.domain.models import CompanyStatus
from credit_decision_self_check.infrastructure.fixtures import FixtureRegistry, load_fixture_data
from evals.config import DATA_PATH, EVAL_CLOCK


def _registry() -> FixtureRegistry:
    return FixtureRegistry(load_fixture_data(DATA_PATH), EVAL_CLOCK)


def test_resolve_ok_by_name_and_siren() -> None:
    reg = _registry()
    by_name = reg.resolve("ACME SAS")
    by_siren = reg.resolve("552100554")
    assert by_name.counterparty is not None
    assert by_siren.counterparty is not None
    assert by_name.counterparty.siren == "552100554"
    assert by_name.counterparty.status is CompanyStatus.active


def test_resolve_unknown_is_unresolved_not_ambiguous() -> None:
    res = _registry().resolve("unknown ltd")
    assert res.counterparty is None
    assert res.ambiguous is False


def test_resolve_ambiguous() -> None:
    res = _registry().resolve("ambiguous co")
    assert res.counterparty is None
    assert res.ambiguous is True
