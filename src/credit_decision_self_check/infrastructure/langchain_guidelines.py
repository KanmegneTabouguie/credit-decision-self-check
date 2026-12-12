"""Live guideline RAG adapter: LangChain PGVector over the shared-infra Postgres (pgvector).

This is the one place we adopt LangChain, and deliberately: per the framework rubric, LangGraph
covers orchestration while LangChain's vector-store / loaders / splitters are the lowest-effort
layer that works for real RAG. It stays an infrastructure detail behind GuidelinePort - the core
never imports LangChain. Embeddings go through the shared LiteLLM gateway (OpenAI-compatible), so
each embedding call is logged once, like every other model call.

Cited-only: the retrieved passages are attached to the assessment for transparency; they never
change the verdict (that stays `domain/rules.py:decide`).
"""

from __future__ import annotations

from typing import Any

from pydantic import SecretStr

from ..domain.models import GuidelineSnippet

COLLECTION = "eba_guidelines"


def _sa_url(database_url: str) -> str:
    # LangChain PGVector wants a SQLAlchemy URL on the psycopg3 driver.
    if database_url.startswith("postgresql+"):
        return database_url
    return database_url.replace("postgresql://", "postgresql+psycopg://", 1)


def build_embeddings(model: str, base_url: str, api_key: str) -> Any:
    from langchain_openai import OpenAIEmbeddings

    # base_url is the LiteLLM gateway (/v1). check_embedding_ctx_length=False sends raw strings
    # rather than tiktoken-tokenised batches, correct for a non-OpenAI model behind the proxy.
    # max_retries honours the gateway's 429 Retry-After (the free embedding tier is rate-limited).
    return OpenAIEmbeddings(
        model=model,
        base_url=base_url,
        api_key=SecretStr(api_key),
        check_embedding_ctx_length=False,
        max_retries=8,
        timeout=90,
    )


def build_store(database_url: str, embeddings: Any) -> Any:
    from langchain_postgres import PGVector

    return PGVector(
        embeddings=embeddings,
        collection_name=COLLECTION,
        connection=_sa_url(database_url),
        use_jsonb=True,
    )


class LangChainPgVectorGuidelines:
    """GuidelinePort over a real pgvector store. Semantic top-k; returns cited snippets only."""

    def __init__(self, database_url: str, embed_model: str, base_url: str, api_key: str) -> None:
        embeddings = build_embeddings(embed_model, base_url, api_key)
        self._store = build_store(database_url, embeddings)

    def retrieve(self, query: str, k: int) -> list[GuidelineSnippet]:
        docs = self._store.similarity_search(query, k=k)
        return [
            GuidelineSnippet(
                source=str(d.metadata.get("source", "EBA")),
                section=str(d.metadata.get("section", "")),
                text=d.page_content,
            )
            for d in docs
        ]
