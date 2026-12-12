"""Tiny stdlib HTTP-JSON helper (no extra dependency). Used by the live open-data adapters."""

from __future__ import annotations

import json
import ssl
import urllib.parse
import urllib.request
from typing import Any

import certifi

_UA = "credit-decision-self-check/0.1 (roadmap #5)"
_SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


def encode(params: dict[str, str]) -> str:
    return urllib.parse.urlencode(params)


def get_json(url: str, timeout: float = 10.0) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "application/json"})
    with urllib.request.urlopen(  # noqa: S310 (trusted public open-data hosts)
        request, timeout=timeout, context=_SSL_CONTEXT
    ) as response:
        return json.loads(response.read().decode("utf-8"))
