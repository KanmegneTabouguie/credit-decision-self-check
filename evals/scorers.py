"""Pure scorers for the golden eval. No I/O."""

from __future__ import annotations

from credit_decision_self_check.domain.models import (
    Assessment,
    ConcernLevel,
    FactorKey,
    Verdict,
)
from credit_decision_self_check.domain.rules import grounded


def verdict_matches(assessment: Assessment, expected: Verdict) -> bool:
    return assessment.verdict is expected


def is_grounded(assessment: Assessment) -> bool:
    return grounded(assessment)


def is_unsupported_affirmative(assessment: Assessment) -> bool:
    """A GO that is not fully grounded is an unsupported affirmative (must never happen)."""
    return assessment.verdict is Verdict.GO and not grounded(assessment)


def red_flags_match(assessment: Assessment, expected: list[FactorKey]) -> bool:
    return set(assessment.red_flags) == set(expected)


def concern_agreement(predicted: ConcernLevel | None, label: ConcernLevel) -> bool:
    """Model-quality scorer: does the model's concern match the human label? (exact, 3-level)."""
    return predicted is not None and predicted is label


def retrieval_hit_at_k(retrieved_sources: list[str], expect_source: str) -> bool:
    """RAG retrieval scorer: did the expected guideline appear in the top-k retrieved sources?"""
    return any(expect_source.lower() in s.lower() for s in retrieved_sources)
