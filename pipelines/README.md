# pipelines/ - Dagster code location (KB ingestion)

A project-local Dagster pipeline that builds the agent's guideline knowledge base. It consumes the
shared-infra data plane (Cloudflare R2, the LiteLLM gateway, the shared Postgres + pgvector) and spins
up nothing of its own; shared-infra runs no Dagster (AD18).

## The asset graph (partitioned per document)
```
source_pdf  ->  document_chunks  ->  pgvector_index
(R2 download)   (parse/clean/chunk/   (per-document refresh + embed + upsert,
                 filter/dedupe/id)     batched & throttled)
```
Each guideline document is a Dagster partition (see `kb_ingest/documents.py`). The processing stage
(`kb_ingest/processing.py`) is pure and unit-tested offline (`tests/test_kb_processing.py`).

## Run
Resources read the same `.env` the app uses (`DATABASE_URL`, `LITELLM_BASE_URL`, `LITELLM_API_KEY`,
`EMBED_MODEL`, `R2_*`). From the project root:

```bash
# UI (lineage, metadata, backfills)
uv run --extra pipeline dagster dev -m pipelines.kb_ingest.definitions

# Headless, one document
uv run --extra pipeline dagster asset materialize \
  --select '*' --partition 2020-06 -m pipelines.kb_ingest.definitions
```

## Add a document to the KB
1. Upload its PDF to R2 under `credit-decision-self-check/guidelines/`.
2. Add an entry (R2 key + keyword filter) to `kb_ingest/documents.py`.
3. Materialise its partition (UI backfill or the headless command above).

## Quality gate + automation
- **Asset check** `chunks_cite_known_sources` (`kb_ingest/checks.py`): every chunk in pgvector must
  cite a source registered in `documents.py` - catches drift / stray collections before the agent can
  cite something untraceable. Runs with the `pgvector_index` asset.
- **Sensor** `r2_guidelines_sensor` (`kb_ingest/sensors.py`): polls the R2 guidelines prefix every
  5 min and auto-materialises a document's partition when its PDF changes (ETag cursor; `run_key`
  dedup). Enable it in `dagster dev` (sensors are off until toggled on). A brand-new document still
  needs a partition key in `documents.py`; the sensor reports unregistered PDFs it sees.

The verdict never depends on the KB - guidelines are cited only (see the app's `GuidelinePort`).
