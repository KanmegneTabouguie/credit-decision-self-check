"""End-to-end of the DeterministicAssessor over fixtures (the MVP-core engine)."""

from __future__ import annotations

from credit_decision_self_check.domain.models import AssessmentRequest, FactorKey, Verdict
from credit_decision_self_check.domain.rules import REQUIRED, grounded
from evals.config import build_assessor


def test_go_is_grounded_and_cited() -> None:
    assessor = build_assessor()
    a = assessor.assess(AssessmentRequest(query="ACME SAS"))
    assert a.verdict is Verdict.GO
    assert a.counterparty is not None
    assert grounded(a) is True
    assert {f.key for f in a.factors} == REQUIRED  # all required gathered (ACME files no accounts)
    assert all(f.provenance.source for f in a.factors)


def test_insolvency_is_no_go_with_red_flag() -> None:
    a = build_assessor().assess(AssessmentRequest(query="GAMMA SAS"))
    assert a.verdict is Verdict.NO_GO
    assert a.red_flags == [FactorKey.collective_procedure]


def test_unresolved_abstains_with_no_counterparty() -> None:
    a = build_assessor().assess(AssessmentRequest(query="unknown ltd"))
    assert a.verdict is Verdict.ABSTAIN
    assert a.counterparty is None
    assert a.reason == "unresolved"
