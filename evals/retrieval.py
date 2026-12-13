"""RAG retrieval-quality eval (Recall@K): does the right guideline come back for a targeted query?

Home 2 (model-quality), not the deterministic gate: it needs the live pgvector store, so it is
opt-in (`uv run --extra rag python -m evals.retrieval`). The scorer (`retrieval_hit_at_k`) is pure
and unit-tested offline; only the retrieval touches the network.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from credit_decision_self_check.application.ports import GuidelinePort

from .scorers import retrieval_hit_at_k

DATASET_PATH = Path(__file__).parent / "retrieval.yaml"
DEFAULT_K = 3


class RetrievalCase(BaseModel):
    query: str
    expect_source: str


class RetrievalResult(BaseModel):
    query: str
    expect_source: str
    hit: bool
    got: list[str]


class RetrievalReport(BaseModel):
    k: int
    recall_at_k: float
    results: list[RetrievalResult]


def load_retrieval_dataset() -> list[RetrievalCase]:
    raw: Any = yaml.safe_load(DATASET_PATH.read_text(encoding="utf-8"))
    return [RetrievalCase(**item) for item in raw]


def run_retrieval_eval(retriever: GuidelinePort, k: int = DEFAULT_K) -> RetrievalReport:
    cases = load_retrieval_dataset()
    results: list[RetrievalResult] = []
    for case in cases:
        got = [s.source for s in retriever.retrieve(case.query, k)]
        results.append(
            RetrievalResult(
                query=case.query,
                expect_source=case.expect_source,
                hit=retrieval_hit_at_k(got, case.expect_source),
                got=got,
            )
        )
    recall = sum(r.hit for r in results) / len(results) if results else 0.0
    return RetrievalReport(k=k, recall_at_k=recall, results=results)


def main() -> None:
    from credit_decision_self_check.infrastructure.langchain_guidelines import (
        LangChainPgVectorGuidelines,
    )

    retriever = LangChainPgVectorGuidelines(
        database_url=os.environ["DATABASE_URL"],
        embed_model=os.environ.get("EMBED_MODEL", "embed"),
        base_url=os.environ["LITELLM_BASE_URL"],
        api_key=os.environ["LITELLM_API_KEY"],
    )
    report = run_retrieval_eval(retriever)
    print(f"Recall@{report.k} = {report.recall_at_k:.2f} over {len(report.results)} queries")
    for r in report.results:
        mark = "ok " if r.hit else "MISS"
        print(f"  [{mark}] {r.expect_source:16} <- {r.query[:52]}")


if __name__ == "__main__":
    main()
