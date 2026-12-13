# Knowledge base (guideline corpus) and its use

The agent's knowledge base is a **cited-only** corpus of supervisory and regulatory guidelines. It
gives the agent reference text to cite for transparency; it **never changes the verdict** (the verdict
stays `domain/rules.py:decide` over grounded facts). This page is the catalogue of what is in the KB
and exactly how it is used, ingested and maintained. FR version: [knowledge-base.fr.md](knowledge-base.fr.md).

## The documents (7)

| # | Document | Ref | Source | Role in the agent | Lang |
|---|----------|-----|--------|-------------------|------|
| 1 | Guidelines on loan origination and monitoring | EBA/GL/2020/06 | EBA | creditworthiness assessment of SMEs; the core reference | EN |
| 2 | Guidelines on the application of the definition of default | EBA/GL/2016/07 | EBA | what "default" means (past due, unlikeliness to pay) | EN |
| 3 | Guidelines on management of non-performing and forborne exposures | EBA/GL/2018/06 | EBA | NPE / forbearance / workout vocabulary | EN |
| 4 | Guidelines on the management of ESG risks | EBA/GL/2025/01 | EBA | ESG / climate as a credit-risk driver | EN |
| 5 | AI Act - Regulation (EU) 2024/1689 | 2024/1689 | EUR-Lex | the oversight / high-risk frame for AI credit scoring | EN |
| 6 | Notice de conformite sur l'octroi et le suivi des prets | - | ACPR (FR) | the French supervisor's take on loan origination | FR |
| 7 | Code de conduite de l'activite de cotation | - | Banque de France | how a real lender rates an SME | FR |

Basel BCBS "Principles for the management of credit risk" is a candidate not yet ingested (BIS serves
no raw PDF). Adding it later is a partition key + a PDF in R2 (see "Maintaining the KB").

## How the agent uses it (cited-only)

- **Retrieval:** at assessment time the agent embeds a fixed query (`engine.GUIDELINE_QUERY`,
  "creditworthiness assessment micro small enterprises borrower information") and runs a semantic
  top-k search over the corpus (`infrastructure/langchain_guidelines.py::LangChainPgVectorGuidelines`,
  LangChain PGVector over pgvector cosine distance). The top snippets are attached to the assessment
  and the LLM draft is asked to **cite** them.
- **Never load-bearing:** guidelines are not passed into `rules.decide`. An assessment's verdict is
  identical whether or not snippets are attached (proven by the cited-only test). This is the whole
  point - the KB is transparency, not authority. See
  [learning/concepts/credit-policy-and-guidelines.md](learning/concepts/credit-policy-and-guidelines.md).
- **Offline / CI:** with no `DATABASE_URL` the KB is disabled and nothing is cited (the deterministic
  gate needs neither the database nor the gateway). The live retrieval is an opt-in `online` test.
- **Three authority levels, kept separate:** the data-ports feed the deterministic verdict; the credit
  policy (`data/credit_policy.json`) is a hard code veto; the KB is cited context only.

## Where it lives

- **Vector store:** shared-infra Postgres (database `cdsc`, scoped role) with the `pgvector`
  extension, collection `eba_guidelines`. Embeddings via the shared LiteLLM gateway (`embed`, 1536-d).
- **Source PDFs:** shared-infra Cloudflare R2 (private bucket `ikip-dev`, prefix
  `credit-decision-self-check/guidelines/`). Access is by short-lived presigned URL or the Cloudflare
  dashboard (buckets are private by design - IKIP ADR 0014).

## Ingesting and maintaining the KB

Ingestion is a **Dagster asset pipeline** (`pipelines/kb_ingest/`, see
[pipelines/README](../pipelines/README.md) and MISSION-006), partitioned per document:

```
source_pdf  ->  document_chunks  ->  pgvector_index
(R2 download)   (parse/clean/chunk/   (per-document refresh + embed + upsert,
                 filter/dedupe/id)     batched & throttled)
```

- **Add a document:** upload its PDF to R2 under the guidelines prefix, add an entry (R2 key + keyword
  filter) to `pipelines/kb_ingest/documents.py`, then materialise its partition
  (`dagster asset materialize --select '*' --partition <key> -m pipelines.kb_ingest.definitions`).
- **Quality gate:** the asset check `chunks_cite_known_sources` fails if any chunk cites a source not
  in the registry (catches drift before the agent can cite something untraceable).
- **Automation:** the sensor `r2_guidelines_sensor` auto-refreshes a document's partition when its PDF
  changes in R2.

## See also
- Decisions: AD17 (pgvector RAG), AD18 (Dagster pipeline), AD19 (financial factor) in
  [architecture.md](architecture.md).
- Missions: [MISSION-005](learning/missions/MISSION-005/mission.md) (pgvector RAG),
  [MISSION-006](learning/missions/MISSION-006/mission.md) (Dagster pipeline),
  [MISSION-007](learning/missions/MISSION-007/mission.md) (data-source integrations).
