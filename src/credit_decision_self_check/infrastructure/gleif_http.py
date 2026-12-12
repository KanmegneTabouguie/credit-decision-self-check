"""GLEIF live lookup: the Legal Entity Identifier (LEI) for a French SIREN. Open API, no key."""

from __future__ import annotations

from .httpclient import encode, get_json

_BASE = "https://api.gleif.org/api/v1/lei-records"


def lookup_lei(siren: str) -> str | None:
    query = encode({"filter[entity.registeredAs]": siren, "page[size]": "1"})
    try:
        data = get_json(f"{_BASE}?{query}")
    except Exception:
        return None
    records = data.get("data") or []
    return str(records[0]["id"]) if records else None
