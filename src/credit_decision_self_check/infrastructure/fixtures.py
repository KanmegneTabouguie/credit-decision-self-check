"""Fixture adapters over data/counterparties.json: the offline deterministic gate.

They mirror what the live Recherche d'entreprises / BODACC / GLEIF / SIRENE / screen_entity adapters
return (S1.6). The same ports, so the domain never knows it is talking to fixtures vs the real APIs.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from ..application.ports import ClockPort
from ..domain.models import (
    CompanyStatus,
    Counterparty,
    Factor,
    FactorKey,
    Financials,
    Provenance,
    Resolution,
)
from ..domain.rules import classify_outcome

_REGISTRY_SOURCE = "recherche-entreprises"
_BODACC_SOURCE = "bodacc"
_SCREEN_SOURCE = "screen_entity"


def load_fixture_data(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


class _FixtureBase:
    def __init__(self, data: dict[str, Any], clock: ClockPort) -> None:
        self._clock = clock
        records: list[dict[str, Any]] = data["records"]
        self._by_alias: dict[str, dict[str, Any]] = {}
        self._by_siren: dict[str, dict[str, Any]] = {}
        for record in records:
            for alias in record["aliases"]:
                self._by_alias[str(alias).strip().lower()] = record
            if record.get("resolve") == "ok":
                self._by_siren[str(record["siren"])] = record


class FixtureRegistry(_FixtureBase):
    def resolve(self, query: str) -> Resolution:
        record = self._by_alias.get(query.strip().lower())
        if record is None:
            return Resolution(counterparty=None, ambiguous=False)
        if record.get("resolve") == "ambiguous":
            return Resolution(counterparty=None, ambiguous=True)
        fetched_at = self._clock.now() - timedelta(days=int(record["registry_days_ago"]))
        lei = record.get("lei")
        naf = record.get("naf")
        counterparty = Counterparty(
            siren=str(record["siren"]),
            name=str(record["name"]),
            legal_form=str(record["legal_form"]),
            age_days=int(record["age_days"]),
            status=CompanyStatus(str(record["status"])),
            fetched_at=fetched_at,
            lei=str(lei) if lei is not None else None,
            naf=str(naf) if naf is not None else None,
            provenance=[Provenance(source=_REGISTRY_SOURCE, ref=str(record["siren"]))],
        )
        return Resolution(counterparty=counterparty, ambiguous=False)


class FixtureInsolvency(_FixtureBase):
    def collective_procedure(self, siren: str) -> Factor:
        record = self._by_siren[siren]
        value = str(record["collective_procedure"])
        fetched_at = self._clock.now() - timedelta(days=int(record["collective_days_ago"]))
        return Factor(
            key=FactorKey.collective_procedure,
            value=value,
            outcome=classify_outcome(FactorKey.collective_procedure, value),
            provenance=Provenance(source=_BODACC_SOURCE, ref=siren),
            fetched_at=fetched_at,
        )


class FixtureScreening(_FixtureBase):
    def screen_entity(self, name: str, extra: dict[str, str]) -> Factor:
        siren = extra["siren"]
        record = self._by_siren[siren]
        value = str(record["sanctions"])
        fetched_at = self._clock.now() - timedelta(days=int(record["sanctions_days_ago"]))
        return Factor(
            key=FactorKey.sanctions_pep,
            value=value,
            outcome=classify_outcome(FactorKey.sanctions_pep, value),
            provenance=Provenance(source=_SCREEN_SOURCE, ref=name),
            fetched_at=fetched_at,
        )


class FixtureFinancials(_FixtureBase):
    def get_financials(self, siren: str) -> Financials | None:
        record = self._by_siren.get(siren)
        fin = record.get("financials") if record else None
        if not fin:  # most fixtures file no accounts -> no factor (not an abstain)
            return None
        fetched_at = self._clock.now() - timedelta(days=int(fin.get("fetched_days_ago", 120)))
        equity = fin.get("equity_eur")
        return Financials(
            siren=siren,
            fiscal_year=int(fin["fiscal_year"]),
            equity_eur=float(equity) if equity is not None else None,
            net_result_eur=fin.get("net_result_eur"),
            turnover_eur=fin.get("turnover_eur"),
            source=str(fin.get("source", "inpi-rne")),
            fetched_at=fetched_at,
        )
