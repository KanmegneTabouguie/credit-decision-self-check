"""KB ingestion as a Dagster asset graph, partitioned per guideline document.

  source_pdf  ->  document_chunks  ->  pgvector_index
 (R2 download)   (parse/clean/chunk/   (embed via gateway +
                  filter/dedupe/id)     upsert into pgvector)

Each document is a partition, so you materialise/retry one doc at a time and add a new one by adding a
partition key (its PDF must be in R2). The processing stage is pure (see processing.py); only the two
ends touch the network. Embedding is batched + throttled because the shared embed tier is rate-limited.
"""

import os
import tempfile
import time
from typing import Any

import dagster as dg

from .documents import DOC_KEYS, DOCS
from .processing import pages_to_chunks
from .resources import GatewayEmbeddings, PgVectorStore, R2Resource

docs_partitions = dg.StaticPartitionsDefinition(DOC_KEYS)

_EMBED_BATCH = 16
_EMBED_PAUSE_S = 4


@dg.asset(partitions_def=docs_partitions, group_name="kb_ingest")
def source_pdf(context: dg.AssetExecutionContext, r2: R2Resource) -> bytes:
    """Pull the guideline PDF for this partition from shared-infra R2."""
    key = str(DOCS[context.partition_key]["r2_key"])
    path = r2.download(key)
    data = open(path, "rb").read()  # noqa: SIM115
    context.add_output_metadata({"bytes": len(data), "r2_key": key})
    return data


@dg.asset(partitions_def=docs_partitions, group_name="kb_ingest")
def document_chunks(
    context: dg.AssetExecutionContext, source_pdf: bytes
) -> list[dict[str, Any]]:
    """Parse -> normalise -> chunk -> keep credit-relevant passages -> dedupe -> content-id."""
    from langchain_community.document_loaders import PyPDFLoader

    cfg = DOCS[context.partition_key]
    tmp = os.path.join(tempfile.gettempdir(), f"kb-{context.partition_key}.pdf")
    with open(tmp, "wb") as fh:
        fh.write(source_pdf)
    pages = [(p.page_content, p.metadata.get("page", 0)) for p in PyPDFLoader(tmp).load()]
    chunks = pages_to_chunks(pages, str(cfg["source"]), tuple(cfg["keywords"]))  # type: ignore[arg-type]
    context.add_output_metadata(
        {"pages": len(pages), "chunks": len(chunks), "source": str(cfg["source"])}
    )
    return chunks


@dg.asset(partitions_def=docs_partitions, group_name="kb_ingest")
def pgvector_index(
    context: dg.AssetExecutionContext,
    document_chunks: list[dict[str, Any]],
    gateway: GatewayEmbeddings,
    pgvector: PgVectorStore,
) -> dg.MaterializeResult:
    """Embed through the gateway and upsert into pgvector (batched + throttled; idempotent by id)."""
    from langchain_core.documents import Document

    store = pgvector.store(gateway.embeddings())  # creates the tables on first use
    source = str(DOCS[context.partition_key]["source"])
    removed = pgvector.clear_source(source)  # per-document refresh: drop old chunks, no orphans
    context.log.info(f"cleared {removed} existing chunks for {source}")
    docs = [
        Document(page_content=c["text"], metadata={"source": c["source"], "section": c["section"]})
        for c in document_chunks
    ]
    ids = [c["id"] for c in document_chunks]
    for start in range(0, len(docs), _EMBED_BATCH):
        store.add_documents(docs[start : start + _EMBED_BATCH], ids=ids[start : start + _EMBED_BATCH])
        context.log.info(f"upserted {min(start + _EMBED_BATCH, len(docs))}/{len(docs)}")
        if start + _EMBED_BATCH < len(docs):
            time.sleep(_EMBED_PAUSE_S)
    return dg.MaterializeResult(
        metadata={"upserted": len(docs), "collection": "eba_guidelines"}
    )
