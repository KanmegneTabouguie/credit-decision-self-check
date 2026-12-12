"""Ports (Protocols). Adapters live in infrastructure/. MVP-core needs only these four.

LlmPort / TracePort / AuditPort are introduced with the live/Reflexion layer (S5/S7).
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from ..domain.models import Factor, Resolution


class RegistryPort(Protocol):
    """Company registry (Recherche d'entreprises / SIRENE, with GLEIF folded in for the fixture)."""

    def resolve(self, query: str) -> Resolution: ...


class InsolvencyPort(Protocol):
    """Collective-procedure lookup (BODACC)."""

    def collective_procedure(self, siren: str) -> Factor: ...


class ScreeningPort(Protocol):
    """Sanctions / PEP screening (reuses #1 screen_entity: yente + OpenSanctions)."""

    def screen_entity(self, name: str, extra: dict[str, str]) -> Factor: ...


class ClockPort(Protocol):
    def now(self) -> datetime: ...
