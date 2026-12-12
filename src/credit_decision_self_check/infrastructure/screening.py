"""Screening adapters. StubScreening is used when no sanctions/PEP screen (#1 yente) is configured:
it cannot clear, so it marks the factor stale -> the use-case ABSTAINS (honest: no screen, no GO).

A live adapter onto #1 `screen_entity` (yente + OpenSanctions) slots in via the same ScreeningPort
once that shared-infra profile is available.
"""

from __future__ import annotations

from datetime import timedelta

from ..application.ports import ClockPort
from ..domain.models import Factor, FactorKey, Provenance
from ..domain.rules import classify_outcome


class StubScreening:
    def __init__(self, clock: ClockPort) -> None:
        self._clock = clock

    def screen_entity(self, name: str, extra: dict[str, str]) -> Factor:
        stale = self._clock.now() - timedelta(days=3650)
        return Factor(
            key=FactorKey.sanctions_pep,
            value="unchecked",
            outcome=classify_outcome(FactorKey.sanctions_pep, "unchecked"),
            provenance=Provenance(source="screening-unavailable", ref=extra.get("siren", "")),
            fetched_at=stale,
        )
