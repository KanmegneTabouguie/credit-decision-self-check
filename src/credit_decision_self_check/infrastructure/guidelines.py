"""Light retrieval over the committed EBA guideline chunks (real text ingested from R2).

Lexical top-k (deterministic, offline, no embeddings) so the agent CITES real guideline passages,
never invents them. True embedding/pgvector retrieval + Recall@K eval is project #10's competency;
this stays light on purpose. Cited only: it never changes the verdict / concern / route.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..domain.models import GuidelineSnippet


def _terms(text: str) -> list[str]:
    return re.findall(r"[a-z]{4,}", text.lower())


class FileGuidelineRetriever:
    def __init__(self, path: Path) -> None:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
        self._snippets = [
            GuidelineSnippet(
                source=str(c["source"]), section=str(c["section"]), text=str(c["text"])
            )
            for c in raw
        ]

    def retrieve(self, query: str, k: int) -> list[GuidelineSnippet]:
        wanted = set(_terms(query))
        scored = sorted(
            self._snippets,
            key=lambda s: len(wanted & set(_terms(s.text))),
            reverse=True,
        )
        # keep only snippets that actually overlap the query
        hits = [s for s in scored if wanted & set(_terms(s.text))]
        return hits[:k]
