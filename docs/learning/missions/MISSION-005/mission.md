# MISSION-005: guideline RAG on a real pgvector store (LangChain, behind a port)

> Note: this mission introduced pgvector RAG via a standalone `scripts/ingest_guidelines.py`. The
> ingestion orchestration was then superseded by a Dagster pipeline (`pipelines/kb_ingest/`, AD18) in
> [MISSION-006](../MISSION-006/mission.md); the script was removed. The runtime retriever and the
> cited-only design below are unchanged.

- **Mode:** Guide (a real external datastore - the shared-infra Postgres + pgvector - and a new
  framework dependency; the owner directed using a real vector DB, not flat files or fakes).
- **Objective:** replace the committed-JSON + lexical top-k guideline corpus with real semantic
  retrieval over a pgvector store, grow the corpus past one document, and adopt LangChain for the RAG
  layer only - kept behind `GuidelinePort` so the core never imports it.

## Why this mission exists
The earlier build (MISSION-003) kept guidelines light on purpose: committed chunks + lexical overlap,
with a note that embeddings/pgvector were "project #10's competency". Two things changed that call:
the corpus grew to a second document (EBA/GL/2016/07 definition of default), and the owner asked for a
real vector DB. Per the framework rubric this is exactly where LangChain earns its keep (its
loaders/splitters/vector stores shine for RAG), so AD17 supersedes the lexical approach.

## Acceptance (met; live-validated)
- Offline gate unchanged and green: `ruff` + `mypy` (strict) + `pytest` (no `DATABASE_URL` -> guidelines
  disabled; `test_guidelines.py::test_no_retriever_means_no_citations`) [verified this session].
- Real ingestion: `uv run --extra rag python scripts/ingest_guidelines.py --doc all` pulled both EBA
  PDFs from R2 and upserted **331 chunks** into pgvector (225 for 2020/06 + 106 for 2016/07)
  [verified: live run against the shared-infra Postgres `cdsc`]. Embedding was batched + throttled
  after an Azure 429 on the shared embedding tier.
- Live retrieval (opt-in `online` test + smoke): a creditworthiness query surfaces EBA/GL/2020/06; a
  "past due / default" query surfaces EBA/GL/2016/07 - real semantic routing across both documents -
  and the verdict stays `GO` whether or not snippets are attached (cited-only)
  [verified: `pytest -m online tests/test_guidelines.py`, 1 passed].

## What was built
- `infrastructure/langchain_guidelines.py`: `LangChainPgVectorGuidelines` (GuidelinePort) over
  `langchain-postgres` PGVector; `build_embeddings` (OpenAIEmbeddings pointed at the LiteLLM gateway,
  `max_retries`/timeout for 429 backoff); `build_store`; SQLAlchemy-URL conversion to the psycopg3
  driver.
- `scripts/ingest_guidelines.py`: rewritten around `PyPDFLoader` + `RecursiveCharacterTextSplitter` +
  PGVector `add_documents`; a `DOCS` registry (2020/06 + 2016/07) with per-doc keyword filters; R2
  download via boto3; stable sha256 ids (idempotent upsert); batched/throttled embedding.
- `app.py::_build_guidelines` (live pgvector adapter only when `DATABASE_URL` + gateway are set, else
  `None`); `settings.py` (`database_url`, `embed_model`); `pyproject.toml` `rag` extra
  (`langchain-postgres`, `langchain-openai`, `langchain-community`, `langchain-text-splitters`,
  `psycopg[binary]`, `pypdf`, `boto3`); mypy overrides for the LangChain modules.
- Removed `infrastructure/guidelines.py` (`FileGuidelineRetriever`) and the committed
  `data/guidelines/*.chunks.json` - no more flat-file corpus. `tests/test_guidelines.py` keeps the
  deterministic no-citation check and adds the opt-in `online` pgvector test.

## What this teaches
That a framework is a per-decision choice, not a reflex: we skipped LangChain for orchestration
(LangGraph sufficed) but adopted it for RAG, where it is the lowest layer that works - and kept it an
infrastructure detail behind `GuidelinePort`, so the hexagonal core is untouched and the guidelines
stay strictly cited-only. See
[credit-policy-and-guidelines](../../concepts/credit-policy-and-guidelines.md) and the cross-project
[workflow-vs-agent](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md)
(the "#5 is the exception that proves the rule" note).

## Deliverables
Decisions: AD17 (inline in architecture.md). Concept:
[credit-policy-and-guidelines](../../concepts/credit-policy-and-guidelines.md).

## Practice next
Add a third guideline (e.g. an ACPR notice) by dropping a PDF in R2 and extending the `DOCS` registry;
confirm it is retrievable by a targeted query. Then wire a small Recall@K eval over a handful of
query -> expected-source pairs (the start of project #10's retrieval-quality competency).
