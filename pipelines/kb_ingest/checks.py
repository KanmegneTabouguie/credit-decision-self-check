"""Data-quality gate for the KB: every chunk in pgvector must cite a KNOWN guideline source.

Catches drift - a renamed doc, a stray collection, a source label that no longer maps to a registered
document - before the agent can cite something untraceable. Cited-only means provenance is the whole
point, so this is the invariant worth gating.
"""

import dagster as dg

from . import assets
from .documents import DOCS
from .resources import PgVectorStore


@dg.asset_check(asset=assets.pgvector_index, name="chunks_cite_known_sources")  # type: ignore[misc]
def chunks_cite_known_sources(pgvector: PgVectorStore) -> dg.AssetCheckResult:
    known = {str(v["source"]) for v in DOCS.values()}
    present = pgvector.distinct_sources()
    unknown = present - known
    return dg.AssetCheckResult(
        passed=bool(present) and not unknown,
        severity=dg.AssetCheckSeverity.ERROR,
        metadata={
            "distinct_sources": len(present),
            "unknown_sources": sorted(unknown),
            "known_sources": len(known),
        },
    )
