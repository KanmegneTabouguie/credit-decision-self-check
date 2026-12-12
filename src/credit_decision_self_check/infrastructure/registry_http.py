"""Live company registry via Recherche d'entreprises (open API), GLEIF folded in for the LEI.

Implements RegistryPort. On an unreachable API it returns an unresolved Resolution, so the use-case
ABSTAINS (never guesses). Fixtures stay the offline gate; this is the live adapter (S1.6, AD9).
"""

from __future__ import annotations

from datetime import datetime

from ..application.ports import ClockPort
from ..domain.models import CompanyStatus, Counterparty, Provenance, Resolution
from .gleif_http import lookup_lei
from .httpclient import encode, get_json

_BASE = "https://recherche-entreprises.api.gouv.fr/search"
_STATUS = {"A": CompanyStatus.active, "C": CompanyStatus.ceased}
_SOURCE = "recherche-entreprises"


def _age_days(date_creation: str, now: datetime) -> int:
    try:
        created = datetime.strptime(date_creation, "%Y-%m-%d").replace(tzinfo=now.tzinfo)
    except ValueError:
        return 0  # unknown creation date -> age 0 -> the use-case ABSTAINS (age < 12m)
    return max(0, (now - created).days)


class HttpRegistry:
    def __init__(self, clock: ClockPort, fetch_lei: bool = True) -> None:
        self._clock = clock
        self._fetch_lei = fetch_lei

    def resolve(self, query: str) -> Resolution:
        try:
            data = get_json(f"{_BASE}?{encode({'q': query, 'per_page': '5', 'page': '1'})}")
        except Exception:
            return Resolution(counterparty=None, ambiguous=False)

        results = data.get("results") or []
        if not results:
            return Resolution(counterparty=None, ambiguous=False)

        is_siren = query.strip().isdigit() and len(query.strip()) == 9
        total = int(data.get("total_results", len(results)))
        if not is_siren and total > 10:
            return Resolution(counterparty=None, ambiguous=True)

        record = results[0]
        now = self._clock.now()
        siren = str(record["siren"])
        name = str(record.get("nom_complet") or record.get("nom_raison_sociale") or siren)
        status = _STATUS.get(str(record.get("etat_administratif") or ""), CompanyStatus.unknown)
        siege = record.get("siege") or {}
        naf = str(siege.get("activite_principale") or "") or None
        counterparty = Counterparty(
            siren=siren,
            name=name,
            legal_form=str(record.get("nature_juridique") or ""),
            age_days=_age_days(str(record.get("date_creation") or ""), now),
            status=status,
            fetched_at=now,
            lei=lookup_lei(siren) if self._fetch_lei else None,
            naf=naf,
            provenance=[Provenance(source=_SOURCE, ref=siren)],
        )
        return Resolution(counterparty=counterparty, ambiguous=False)
