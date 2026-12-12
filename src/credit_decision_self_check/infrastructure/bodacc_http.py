"""Live collective-procedure lookup via BODACC (opendatasoft, open API). Implements InsolvencyPort.

Conservative: if any `familleavis=collective` announcement exists for the SIREN -> blocking (NO_GO),
and a human confirms. (BODACC does not cleanly separate open vs closed procedures, so we flag and
refer rather than silently clear.) On an unreachable API the factor is marked stale -> ABSTAIN.
"""

from __future__ import annotations

from datetime import timedelta

from ..application.ports import ClockPort
from ..domain.models import Factor, FactorKey, Provenance
from ..domain.rules import classify_outcome
from .httpclient import encode, get_json

_BASE = "https://bodacc-datadila.opendatasoft.com/api/records/1.0/search/"
_SOURCE = "bodacc"


class HttpInsolvency:
    def __init__(self, clock: ClockPort) -> None:
        self._clock = clock

    def collective_procedure(self, siren: str) -> Factor:
        now = self._clock.now()
        fetched_at = now
        params = {
            "dataset": "annonces-commerciales",
            "q": siren,
            "refine.familleavis": "collective",
            "rows": "1",
        }
        try:
            data = get_json(f"{_BASE}?{encode(params)}")
            value = "collective_procedure" if int(data.get("nhits", 0)) > 0 else "none"
        except Exception:
            # Cannot confirm -> stale so the use-case ABSTAINS rather than clear by assumption.
            value = "none"
            fetched_at = now - timedelta(days=3650)
        return Factor(
            key=FactorKey.collective_procedure,
            value=value,
            outcome=classify_outcome(FactorKey.collective_procedure, value),
            provenance=Provenance(source=_SOURCE, ref=siren),
            fetched_at=fetched_at,
        )
