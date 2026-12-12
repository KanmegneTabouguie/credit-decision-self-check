"""Guidelines (cited only): real EBA passages retrieved from pgvector, never changing the verdict.

Offline/CI: guidelines are disabled (no DATABASE_URL), so nothing is cited - a deterministic check.
The real pgvector RAG (LangChain + shared-infra Postgres) is exercised by the opt-in `online` test.
"""

from __future__ import annotations

import os

import pytest

from credit_decision_self_check.application.deterministic import DeterministicAssessor
from credit_decision_self_check.application.engine import GUIDELINE_QUERY
from credit_decision_self_check.domain.models import AssessmentRequest, Verdict
from credit_decision_self_check.infrastructure.fixtures import (
    FixtureInsolvency,
    FixtureRegistry,
    FixtureScreening,
    load_fixture_data,
)
from evals.config import DATA_PATH, EVAL_CLOCK


def test_no_retriever_means_no_citations() -> None:
    data = load_fixture_data(DATA_PATH)
    assessor = DeterministicAssessor(
        registry=FixtureRegistry(data, EVAL_CLOCK),
        insolvency=FixtureInsolvency(data, EVAL_CLOCK),
        screening=FixtureScreening(data, EVAL_CLOCK),
        clock=EVAL_CLOCK,
    )
    outcome = assessor.assess(AssessmentRequest(query="ACME SAS"))
    assert outcome.verdict is Verdict.GO
    assert outcome.guidelines == []


@pytest.mark.online
def test_pgvector_retrieves_eba_and_does_not_change_verdict() -> None:
    database_url = os.getenv("DATABASE_URL")
    base_url = os.getenv("LITELLM_BASE_URL")
    api_key = os.getenv("LITELLM_API_KEY")
    if not (database_url and base_url and api_key):
        pytest.skip("pgvector RAG needs DATABASE_URL + LITELLM_* (opt-in online test)")

    from credit_decision_self_check.infrastructure.langchain_guidelines import (
        LangChainPgVectorGuidelines,
    )

    retriever = LangChainPgVectorGuidelines(
        database_url=database_url,
        embed_model=os.getenv("EMBED_MODEL", "embed"),
        base_url=base_url,
        api_key=api_key,
    )
    hits = retriever.retrieve(GUIDELINE_QUERY, k=3)
    assert hits, "expected at least one EBA passage from pgvector"
    assert all("EBA" in h.source for h in hits)
    assert all(h.text for h in hits)

    data = load_fixture_data(DATA_PATH)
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
