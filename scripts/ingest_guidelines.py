"""Ingestion: EBA guideline PDFs (in shared-infra R2) -> pgvector via LangChain. Idempotent.

Per the framework rubric, this is where LangChain earns its place: PyPDFLoader + RecursiveCharacter
splitter + PGVector vector store do the RAG plumbing. Embeddings go through the shared LiteLLM gateway
(OpenAI-compatible). The committed corpus is now the pgvector store (DB `cdsc`), not a flat JSON file.

Run (needs the `rag` extra + .env with DATABASE_URL / LITELLM_* / R2_* ):
  uv run --extra rag python scripts/ingest_guidelines.py --doc all

Stable ids (sha256 of source+content) make re-runs upserts, not duplicates. Cited only: the text the
agent later shows is real EBA text; it never derives the verdict from it.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import time

# The shared embedding deployment is rate-limited (Azure S0). Embed in small batches with a pause so
# we stay under the call-rate limit; the client also honours 429 Retry-After as a backstop.
_BATCH = 16
_PAUSE_S = 4

# Each doc: the R2 object key + a keyword filter that keeps only credit-relevant passages (small,
# focused corpus). 2020/06 = loan origination; 2016/07 = definition of default.
DOCS = {
    "2020-06": {
        "source": "EBA/GL/2020/06 Guidelines on loan origination and monitoring",
        "r2_key": "credit-decision-self-check/guidelines/eba-gl-2020-06-loan-origination-monitoring.pdf",
        "keywords": (
            "creditworthiness",
            "micro and small enterprises",
            "medium-sized",
            "borrower",
            "credit decision",
            "assessment of the borrower",
            "information and data",
            "sources of repayment",
        ),
    },
    "2016-07": {
        "source": "EBA/GL/2016/07 Guidelines on the application of the definition of default",
        "r2_key": "credit-decision-self-check/guidelines/eba-gl-2016-07-definition-of-default.pdf",
        "keywords": (
            "default",
            "past due",
            "days past due",
            "unlikeliness to pay",
            "obligor",
            "credit obligation",
            "distressed restructuring",
            "indications of unlikeliness",
        ),
    },
}


def _download_from_r2(r2_key: str) -> str:
    import boto3

    client = boto3.client(
        "s3",
        endpoint_url=os.environ["R2_ENDPOINT"],
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )
    out = os.path.join(tempfile.gettempdir(), os.path.basename(r2_key))
    client.download_file(os.environ["R2_BUCKET"], r2_key, out)
    return out


def _ingest_one(store: object, key: str, pdf_path: str | None) -> int:
    from langchain_community.document_loaders import PyPDFLoader
    from langchain_core.documents import Document
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    cfg = DOCS[key]
    path = pdf_path or _download_from_r2(str(cfg["r2_key"]))
    pages = PyPDFLoader(path).load()
    chunks = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=120).split_documents(pages)

    kept: list[Document] = []
    ids: list[str] = []
    seen: set[str] = set()
    for c in chunks:
        text = " ".join(c.page_content.split())
        if len(text) < 200 or not any(k in text.lower() for k in cfg["keywords"]):
            continue
        dedupe = text[:80].lower()
        if dedupe in seen:
            continue
        seen.add(dedupe)
        page = c.metadata.get("page", 0)
        doc_id = hashlib.sha256(f"{cfg['source']}|{text}".encode()).hexdigest()[:16]
        kept.append(
            Document(page_content=text, metadata={"source": cfg["source"], "section": f"p.{page + 1}"})
        )
        ids.append(doc_id)

    for start in range(0, len(kept), _BATCH):
        batch_docs = kept[start : start + _BATCH]
        batch_ids = ids[start : start + _BATCH]
        store.add_documents(batch_docs, ids=batch_ids)  # type: ignore[attr-defined]
        print(f"{key}: upserted {start + len(batch_docs)}/{len(kept)}")
        if start + _BATCH < len(kept):
            time.sleep(_PAUSE_S)
    print(f"{key}: done {len(kept)} chunks <- {cfg['source']}")
    return len(kept)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", default="all", choices=[*DOCS.keys(), "all"])
    parser.add_argument("--pdf", default=None, help="local PDF path (skips R2 download; single doc)")
    args = parser.parse_args()

    from credit_decision_self_check.infrastructure.langchain_guidelines import (
        build_embeddings,
        build_store,
    )

    embeddings = build_embeddings(
        os.environ.get("EMBED_MODEL", "embed"),
        os.environ["LITELLM_BASE_URL"],
        os.environ["LITELLM_API_KEY"],
    )
    store = build_store(os.environ["DATABASE_URL"], embeddings)

    keys = list(DOCS.keys()) if args.doc == "all" else [args.doc]
    total = sum(_ingest_one(store, k, args.pdf if args.doc != "all" else None) for k in keys)
    print(f"done: {total} chunks in pgvector (collection eba_guidelines)")


if __name__ == "__main__":
    main()
