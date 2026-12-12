"""Dagster code location for the KB ingestion pipeline.

Run the UI:   uv run --extra pipeline dagster dev -m pipelines.kb_ingest.definitions
Headless one: uv run --extra pipeline dagster asset materialize \
                --select '*' --partition 2020-06 -m pipelines.kb_ingest.definitions

Resources read the same .env the app uses (DATABASE_URL, LITELLM_*, EMBED_MODEL, R2_*), so the
pipeline orchestrates work against shared-infra and spins up nothing of its own.
"""

from __future__ import annotations

import dagster as dg

from . import assets, checks, sensors
from .resources import GatewayEmbeddings, PgVectorStore, R2Resource

defs = dg.Definitions(
    assets=dg.load_assets_from_modules([assets]),
    asset_checks=[checks.chunks_cite_known_sources],
    jobs=[sensors.kb_ingest_job],
    sensors=[sensors.r2_guidelines_sensor],
    resources={
        "r2": R2Resource(
            endpoint=dg.EnvVar("R2_ENDPOINT"),
            bucket=dg.EnvVar("R2_BUCKET"),
            access_key_id=dg.EnvVar("R2_ACCESS_KEY_ID"),
            secret_access_key=dg.EnvVar("R2_SECRET_ACCESS_KEY"),
        ),
        "gateway": GatewayEmbeddings(
            base_url=dg.EnvVar("LITELLM_BASE_URL"),
            api_key=dg.EnvVar("LITELLM_API_KEY"),
            model=dg.EnvVar("EMBED_MODEL"),
        ),
        "pgvector": PgVectorStore(database_url=dg.EnvVar("DATABASE_URL")),
    },
)
