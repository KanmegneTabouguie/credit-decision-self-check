"""Audit-log adapters (AI-Act Art. 12 traceability). The use-case records fail-closed.

InMemoryAudit is the default adapter; a persistent (JSONL/DB) one swaps in via the same AuditPort.
"""

from __future__ import annotations

from ..domain.models import AuditRecord


class InMemoryAudit:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def record(self, record: AuditRecord) -> None:
        self.records.append(record)
