"""Audit log written for every assessment; the use-case fails closed if it cannot be (Art. 12)."""

from __future__ import annotations

import pytest

from credit_decision_self_check.domain.models import AssessmentRequest, AuditRecord
from credit_decision_self_check.infrastructure.audit import InMemoryAudit
from tests.fakes import build_graph


def test_audit_records_each_assessment() -> None:
    audit = InMemoryAudit()
    build_graph(audit=audit).assess(AssessmentRequest(query="ACME SAS"))
    assert len(audit.records) == 1
    assert audit.records[0].verdict.value == "GO"
    assert audit.records[0].query == "ACME SAS"


class _RaisingAudit:
    def record(self, record: AuditRecord) -> None:
        raise RuntimeError("audit store down")


def test_fail_closed_when_audit_fails() -> None:
    graph = build_graph(audit=_RaisingAudit())
    with pytest.raises(RuntimeError):
        graph.assess(AssessmentRequest(query="ACME SAS"))
