"""Guidelines (cited only): real EBA passages retrieved + attached, never changing the verdict."""

from __future__ import annotations

from credit_decision_self_check.application.deterministic import DeterministicAssessor
from credit_decision_self_check.application.engine import GUIDELINE_QUERY
from credit_decision_self_check.domain.models import AssessmentRequest, Verdict
from credit_decision_self_check.infrastructure.fixtures import (
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from credit_decision_self_check.infrastructure.guidelines import FileGuidelineRetriever
from evals.config import DATA_PATH, EVAL_CLOCK

_GUIDELINES = DATA_PATH.parent / "guidelines" / "eba-gl-2020-06.chunks.json"


def test_retriever_returns_relevant_eba_passages() -> None:
    retriever = FileGuidelineRetriever(_GUIDELINES)
    hits = retriever.retrieve(GUIDELINE_QUERY, k=2)
    assert 1 <= len(hits) <= 2
    assert all("EBA" in h.source for h in hits)
    assert all(h.text for h in hits)


def test_assessment_cites_guidelines_without_changing_verdict() -> None:
    data = load_fixture_data(DATA_PATH)
    retriever = FileGuidelineRetriever(_GUIDELINES)
    assessor = DeterministicAssessor(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
        guidelines=retriever,
    )
    outcome = assessor.assess(AssessmentRequest(query="ACME SAS"))
    assert outcome.verdict is Verdict.GO  # unchanged by the cited guidelines
    assert len(outcome.guidelines) >= 1
    assert all(g.source.startswith("EBA") for g in outcome.guidelines)


def test_no_retriever_means_no_citations() -> None:
    data = load_fixture_data(DATA_PATH)
    assessor = DeterministicAssessor(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
    )
    outcome = assessor.assess(AssessmentRequest(query="ACME SAS"))
    assert outcome.guidelines == []
