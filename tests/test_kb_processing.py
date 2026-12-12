"""The KB pipeline data-processing stage is pure, so it is tested offline (no Dagster, no network).

This covers the 'treatment before ingestion' the pipeline does: chunk, keyword-filter, dedupe, id.
"""

from __future__ import annotations

from pipelines.kb_ingest.processing import pages_to_chunks, stable_id

_KEYWORDS = ("creditworthiness", "borrower")


def test_keeps_only_credit_relevant_passages() -> None:
    pages = [
        ("The borrower creditworthiness assessment " + "x" * 300, 0),
        ("An unrelated paragraph about office furniture " + "y" * 300, 1),
    ]
    chunks = pages_to_chunks(pages, "EBA/GL/test", _KEYWORDS)
    assert chunks, "relevant page should yield a chunk"
    assert all("source" in c and c["source"] == "EBA/GL/test" for c in chunks)
    assert all(any(k in c["text"].lower() for k in _KEYWORDS) for c in chunks)
    # the furniture page has no keyword -> dropped
    assert all("furniture" not in c["text"].lower() for c in chunks)


def test_sections_are_page_numbers() -> None:
    pages = [("borrower creditworthiness " + "z" * 300, 4)]
    chunks = pages_to_chunks(pages, "EBA/GL/test", _KEYWORDS)
    assert chunks[0]["section"] == "p.5"  # 0-based page 4 -> p.5


def test_ids_are_stable_and_content_addressed() -> None:
    text = "borrower creditworthiness " + "q" * 300
    pages = [(text, 0)]
    a = pages_to_chunks(pages, "EBA/GL/test", _KEYWORDS)
    b = pages_to_chunks(pages, "EBA/GL/test", _KEYWORDS)
    assert a[0]["id"] == b[0]["id"]  # idempotent upserts
    assert a[0]["id"] == stable_id("EBA/GL/test", a[0]["text"])


def test_short_passages_are_dropped() -> None:
    assert pages_to_chunks([("borrower creditworthiness tiny", 0)], "s", _KEYWORDS) == []


def test_accent_insensitive_keywords_match_french_text() -> None:
    # accent-free keyword "credit"/"emprunteur" must match accented French ("crédit", "emprûnteur")
    pages = [("Le crédit et la solvabilité de l'emprunteur " + "e" * 300, 0)]
    chunks = pages_to_chunks(pages, "ACPR/test", ("credit", "emprunteur"))
    assert chunks, "accent-free keyword should match accented French text"
