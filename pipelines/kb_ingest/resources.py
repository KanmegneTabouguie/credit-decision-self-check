"""Dagster resources: the shared-infra data plane the KB pipeline consumes (R2, gateway, pgvector).

Everything is read from the environment (the same .env the app uses), so the pipeline spins up nothing
of its own - it only orchestrates work against shared-infra.
"""

import os
import tempfile

import dagster as dg


class R2Resource(dg.ConfigurableResource):  # type: ignore[misc]
    endpoint: str
    bucket: str
    access_key_id: str
    secret_access_key: str

    def download(self, key: str) -> str:
        import boto3

        client = boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name="auto",
        )
        out = os.path.join(tempfile.gettempdir(), os.path.basename(key))
        client.download_file(self.bucket, key, out)
        return out


class GatewayEmbeddings(dg.ConfigurableResource):  # type: ignore[misc]
    base_url: str
    api_key: str
    model: str

    def embeddings(self) -> object:
        from credit_decision_self_check.infrastructure.langchain_guidelines import build_embeddings

        return build_embeddings(self.model, self.base_url, self.api_key)


class PgVectorStore(dg.ConfigurableResource):  # type: ignore[misc]
    database_url: str

    def store(self, embeddings: object) -> object:
        from credit_decision_self_check.infrastructure.langchain_guidelines import build_store

        return build_store(self.database_url, embeddings)

    def clear_source(self, source: str) -> int:
        """Delete a document's existing chunks before re-loading -> a clean per-document refresh
        (no orphans when the chunking changes). Tolerant of a not-yet-created table (first run)."""
        import psycopg

        with psycopg.connect(self.database_url) as conn:
            try:
                cur = conn.execute(
                    "DELETE FROM langchain_pg_embedding WHERE cmetadata->>'source' = %s", (source,)
                )
                return cur.rowcount
            except psycopg.errors.UndefinedTable:
                return 0
