"""Live filed-accounts adapter (comptes annuels) via INPI/RNE. Implements FinancialsPort.

Fail-safe by design: without a configured endpoint + token it returns None, so the verdict simply
gains no financial factor (never a fabricated one). The INPI RNE API is authenticated (a bearer
token from its SSO) and its account schema is involved, so the URL is configurable via env. This
adapter is online/opt-in and is NOT part of the offline gate (fixtures are - see FixtureFinancials).
[not live-validated: no INPI creds available]
"""

from __future__ import annotations

import json
import ssl
import urllib.request
from typing import Any

import certifi

from ..application.ports import ClockPort
from ..domain.models import Financials

_SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
_UA = "credit-decision-self-check/0.1 (roadmap #5)"


class HttpFinancials:
    def __init__(self, clock: ClockPort, url_template: str, token: str) -> None:
        # url_template contains '{siren}', e.g. a RNE companies/accounts endpoint.
        self._clock = clock
        self._url_template = url_template
        self._token = token

    def get_financials(self, siren: str) -> Financials | None:
        if not (self._url_template and self._token):
            return None  # not configured -> no financial factor (safe)
        try:
            payload: dict[str, Any] = self._fetch(siren)
            equity = payload.get("equity_eur")
            fiscal_year = payload.get("fiscal_year")
            if equity is None or fiscal_year is None:
                return None
            return Financials(
                siren=siren,
                fiscal_year=int(fiscal_year),
                equity_eur=float(equity),
                net_result_eur=payload.get("net_result_eur"),
                turnover_eur=payload.get("turnover_eur"),
                source="inpi-rne",
                fetched_at=self._clock.now(),
            )
        except Exception:
            return None  # unreachable / unparseable -> no factor, never a guess

    def _fetch(self, siren: str) -> dict[str, Any]:
        url = self._url_template.format(siren=siren)
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": _UA,
                "Accept": "application/json",
                "Authorization": f"Bearer {self._token}",
            },
        )
        with urllib.request.urlopen(  # noqa: S310 (configured INPI host)
            request, timeout=10.0, context=_SSL_CONTEXT
        ) as response:
            data: dict[str, Any] = json.loads(response.read().decode("utf-8"))
            return data
