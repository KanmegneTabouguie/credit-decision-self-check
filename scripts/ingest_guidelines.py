"""One-off ingestion: EBA GL 2020/06 PDF -> focused, credit-relevant chunks committed as JSON.

Source of truth = the PDF in shared-infra R2. Pull it with:
  aws s3 cp s3://<bucket>/credit-decision-self-check/guidelines/eba-gl-2020-06-...pdf /tmp/eba.pdf \
    --endpoint-url $R2_ENDPOINT
then: uv run python scripts/ingest_guidelines.py /tmp/eba.pdf

The committed chunks (data/guidelines/eba-gl-2020-06.chunks.json) are the retrieval corpus, so the
runtime and CI need neither R2 nor the PDF. Real EBA text -> the agent cites it, never invents it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pypdf import PdfReader

_SOURCE = "EBA/GL/2020/06 Guidelines on loan origination and monitoring"
_OUT = Path(__file__).resolve().parents[1] / "data" / "guidelines" / "eba-gl-2020-06.chunks.json"
# Keep only passages relevant to SME creditworthiness assessment (focused, small corpus).
_KEYWORDS = (
    "creditworthiness",
    "micro and small enterprises",
    "medium-sized",
    "borrower",
    "credit decision",
    "assessment of the borrower",
    "information and data",
    "sources of repayment",
)
_MAX_CHUNKS = 40


def _chunks(text: str, size: int = 700, step: int = 500) -> list[str]:
    # PDF text rarely has clean paragraph breaks, so slide a window over the normalised text.
    clean = re.sub(r"\s+", " ", text).strip()
    windows = [clean[i : i + size] for i in range(0, len(clean), step)]
    return [w for w in windows if len(w) >= 200]


def main(pdf_path: str) -> None:
    reader = PdfReader(pdf_path)
    text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    candidates = _chunks(text)
    relevant = [c for c in candidates if any(k in c.lower() for k in _KEYWORDS)]
    seen: set[str] = set()
    deduped: list[str] = []
    for c in relevant:
        key = c[:80].lower()
        if key not in seen:
            seen.add(key)
            deduped.append(c)
    chunks = [
        {"source": _SOURCE, "section": f"p.{i + 1}", "text": c}
        for i, c in enumerate(deduped[:_MAX_CHUNKS])
    ]
    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(json.dumps(chunks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(chunks)} chunks -> {_OUT} (from {len(candidates)} candidates)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/eba.pdf")
