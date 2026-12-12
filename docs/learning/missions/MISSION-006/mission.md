# MISSION-006: KB ingestion as a Dagster data pipeline (partitioned, idempotent)

- **Mode:** Guide (a new orchestration dependency + a real datastore; the owner asked for a Dagster
  pipeline for the data treatment before ingestion, not a one-off script).
- **Objective:** turn the guideline ingestion into a proper, observable, retriable **Dagster asset
  pipeline** - partitioned per document, with a pure processing stage - replacing the ad-hoc script.

## Why this mission exists
MISSION-005 introduced pgvector RAG but ingested via a single imperative script. The owner wanted
data-engineering discipline for the "treatment before ingestion" (parse, clean, chunk, filter): a
pipeline with lineage, per-document retries, idempotency, and a testable processing step. Dagster is
not deployed in shared-infra, so #5 ships its **own code location** (project-local) that consumes the
shared data plane (R2, the LiteLLM gateway, pgvector) via Dagster resources - shared-infra is not
modified (AD18).

## The asset graph (partitioned per document)
```
source_pdf  ->  document_chunks  ->  pgvector_index
(R2 download)   (parse/clean/chunk/   (per-document refresh: delete old
                 filter/dedupe/id)     chunks for the source, then embed
                                       via the gateway + upsert; throttled)
```
Each guideline is a Dagster partition (`StaticPartitionsDefinition` over the `DOCS` registry). Adding a
KB document = add a partition key + drop its PDF in R2, then materialise that partition.

## Acceptance (met; live-validated)
- Offline gate green: `ruff` + `mypy` (strict, 30 pkg files) + `pytest` (73 passed) [verified this
  session]. The processing stage is pure and unit-tested offline:
  `tests/test_kb_processing.py` (keyword filter keeps only relevant passages, page->section, stable
  content-ids, short passages dropped) - no Dagster, no network.
- Definitions load under `dagster` (the `from __future__ import annotations` + typed `context` gotcha
  was removed so Dagster can resolve the context type).
- Live materialise: `dagster asset materialize --select '*' --partition <doc>` ran the full graph
  end-to-end against the shared-infra Postgres `cdsc` (RUN_SUCCESS), downloading from R2, chunking,
  and upserting with the batch + throttle intact [verified: live run].
- Idempotency fixed: a first run with the new chunker left orphaned old chunks (different content-ids);
  the `pgvector_index` asset now deletes a source's existing rows before loading (a clean per-document
  refresh), so re-materialising converges instead of accumulating.

## What was built
- The corpus grew from 2 to **seven guideline documents** via the pipeline (just partition keys + PDFs
  in R2): EBA/GL 2020-06, 2016-07, 2018-06, 2025-01 (ESG), the EU AI Act, and two French sources (an
  ACPR notice + the Banque de France cotation code). The chunker's keyword match is **accent-insensitive**
  (`processing._fold`) so the French docs match accent-free keywords; English docs are unaffected.
- `pipelines/kb_ingest/`: `documents.py` (the `DOCS` registry + partition keys), `processing.py`
  (pure parse/clean/chunk/filter/dedupe/content-id), `resources.py`
  (`R2Resource`/`GatewayEmbeddings`/`PgVectorStore` ConfigurableResources read from `.env`, plus
  `clear_source`), `assets.py` (the three partitioned assets), `definitions.py` (the code location).
- `pyproject.toml` `pipeline` extra (dagster + webserver + the RAG libs); ruff per-file ignore for
  `pipelines/*`. Removed `scripts/ingest_guidelines.py` (superseded by the pipeline).
- `tests/test_kb_processing.py` (offline, deterministic).

## What this teaches
Separating orchestration from logic: the processing stage is a pure, unit-tested function; Dagster adds
lineage, partitioning, retries and idempotency around it, consuming shared-infra rather than spinning up
anything. See [credit-policy-and-guidelines](../../concepts/credit-policy-and-guidelines.md) (the RAG
layer) and AD17/AD18.

## Deliverables
Decisions: AD18 (inline in architecture.md). Mission builds on
[MISSION-005](../MISSION-005/mission.md).

## Practice next
Run `dagster dev -m pipelines.kb_ingest.definitions` and inspect the asset lineage/metadata in the UI.
Add a third guideline as a new partition. Then add a Dagster **asset check** asserting
"every retrieved chunk cites a known EBA source", and a schedule/sensor to refresh the KB when a new
PDF lands in R2.
