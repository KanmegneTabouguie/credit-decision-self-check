"""Pure data-processing for the KB pipeline: parse -> normalise -> chunk -> filter -> dedupe -> id.

No Dagster, no network - so the chunking/filtering logic is unit-testable on its own. The Dagster
assets call these; the runtime retriever never does (it only reads pgvector).
"""

from __future__ import annotations

import hashlib
import unicodedata
from typing import Any

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
MIN_CHARS = 200


def stable_id(source: str, text: str) -> str:
    """Content-addressed id so re-materialising a document upserts instead of duplicating."""
    return hashlib.sha256(f"{source}|{text}".encode()).hexdigest()[:16]


def _fold(s: str) -> str:
    """Lowercase + strip accents, so an accent-free keyword matches French text (credit -> credit)."""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def pages_to_chunks(
    pages: list[tuple[str, int]], source: str, keywords: tuple[str, ...]
) -> list[dict[str, Any]]:
    """pages = [(page_text, page_number)]. Returns credit-relevant, deduped chunks ready for load.

    The window + overlap are applied per page (page numbers stay meaningful for citations). Only
    passages matching a keyword are kept, so the corpus stays small and on-topic.
    """
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for text, page in pages:
        clean = " ".join(text.split())
        for start in range(0, len(clean), CHUNK_SIZE - CHUNK_OVERLAP):
            window = clean[start : start + CHUNK_SIZE]
            if len(window) < MIN_CHARS:
                continue
            folded = _fold(window)
            if not any(_fold(k) in folded for k in keywords):
                continue
            dedupe = window[:80].lower()
            if dedupe in seen:
                continue
            seen.add(dedupe)
            out.append(
                {
                    "id": stable_id(source, window),
                    "text": window,
                    "source": source,
                    "section": f"p.{page + 1}",
                }
            )
    return out
