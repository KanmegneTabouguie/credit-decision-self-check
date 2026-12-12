"""Clock adapters. Tests use FixedClock so freshness/age rules are deterministic."""

from __future__ import annotations

from datetime import UTC, datetime


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
