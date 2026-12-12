"""Online smoke of the live open-data ports (Recherche d'entreprises / BODACC / GLEIF).

Opt-in only: `uv run pytest -m online`. Hits real public APIs; skipped by default (no CI network).
Uses OVH (SIREN 424761419), a long-lived active company.
"""

from __future__ import annotations

import pytest

from credit_decision_self_check.domain.models import CompanyStatus
from credit_decision_self_check.infrastructure.bodacc_http import HttpInsolvency
from credit_decision_self_check.infrastructure.clock import SystemClock
from credit_decision_self_check.infrastructure.gleif_http import lookup_lei
from credit_decision_self_check.infrastructure.registry_http import HttpRegistry

pytestmark = pytest.mark.online

_OVH = "424761419"


def test_resolve_real_company_by_siren() -> None:
    resolution = HttpRegistry(SystemClock()).resolve(_OVH)
    assert resolution.counterparty is not None
    assert resolution.counterparty.siren == _OVH
    assert resolution.counterparty.status is CompanyStatus.active
    assert resolution.counterparty.age_days > 365


def test_bodacc_no_active_procedure_for_healthy_company() -> None:
    factor = HttpInsolvency(SystemClock()).collective_procedure(_OVH)
    assert factor.value == "none"


def test_gleif_returns_an_lei() -> None:
    assert lookup_lei(_OVH)
