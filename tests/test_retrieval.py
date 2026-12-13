"""RAG retrieval eval: the scorer is pure (offline); the live Recall@K is an opt-in online test."""

from __future__ import annotations

import os

import pytest

from evals.retrieval import load_retrieval_dataset, run_retrieval_eval
from evals.scorers import retrieval_hit_at_k


def test_hit_at_k_is_substring_and_case_insensitive() -> None:
    assert retrieval_hit_at_k(["EBA/GL/2020/06 Guidelines on loan origination"], "EBA/GL/2020/06")
    assert retrieval_hit_at_k(["ACPR - Notice ..."], "acpr")
    assert not retrieval_hit_at_k(["EBA/GL/2016/07 ..."], "AI Act")


def test_dataset_loads_and_covers_the_corpus() -> None:
    cases = load_retrieval_dataset()
    assert len(cases) >= 7
    sources = {c.expect_source for c in cases}
    assert "AI Act" in sources and "ACPR" in sources and "EBA/GL/2020/06" in sources


@pytest.mark.online
def test_recall_at_k_against_pgvector() -> None:
    database_url = os.getenv("DATABASE_URL")
    base_url = os.getenv("LITELLM_BASE_URL")
    api_key = os.getenv("LITELLM_API_KEY")
    if not (database_url and base_url and api_key):
        pytest.skip("retrieval eval needs DATABASE_URL + LITELLM_* (opt-in online test)")

    from credit_decision_self_check.infrastructure.langchain_guidelines import (
        LangChainPgVectorGuidelines,
    )

    retriever = LangChainPgVectorGuidelines(
        database_url=database_url,
        embed_model=os.getenv("EMBED_MODEL", "embed"),
        base_url=base_url,
        api_key=api_key,
    )
    report = run_retrieval_eval(retriever, k=3)
    assert report.recall_at_k >= 0.85, f"Recall@3 too low: {report.recall_at_k} ({report.results})"
