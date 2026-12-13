"""Live filed-accounts signal via Recherche d'entreprises (open, no key). Implements FinancialsPort.

The open API exposes a per-year `finances` block (chiffre d'affaires + resultat net) from INPI
filings - but NOT equity. So this source yields a softer signal: a net loss -> `concern` (not the
`negative_equity` hard flag, which needs INPI/Pappers). Fail-safe: unreachable / no filing -> None,
so the verdict simply gains no financial factor.
"""

from __future__ import annotations

from typing import Any

from ..application.ports import ClockPort
from ..domain.models import Financials
from .httpclient import encode, get_json

_BASE = "https://recherche-entreprises.api.gouv.fr/search"
_SOURCE = "recherche-entreprises"


class RechercheEntreprisesFinancials:
    def __init__(self, clock: ClockPort) -> None:
        self._clock = clock

    def get_financials(self, siren: str) -> Financials | None:
        try:
            query = encode({"q": siren, "page": "1", "per_page": "1"})
            payload: Any = get_json(f"{_BASE}?{query}")
            results = payload.get("results") or []
            finances = results[0].get("finances") if results else None
            if not finances:
                return None
            year = max(finances)  # the latest filed year
            entry = finances[year]
            return Financials(
                siren=siren,
                fiscal_year=int(year),
                equity_eur=None,  # not exposed by this source
                net_result_eur=entry.get("resultat_net"),
                turnover_eur=entry.get("ca"),
                source=_SOURCE,
                fetched_at=self._clock.now(),
            )
        except Exception:
            return None  # unreachable / unparseable -> no factor, never a guess
