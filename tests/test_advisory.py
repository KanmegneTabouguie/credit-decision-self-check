"""The advisory layer: feature-gated, Reflexion-revised, and strictly non-binding (containment)."""

from __future__ import annotations

import pytest

from credit_decision_self_check.application.advisory import AdvisoryLayer
from credit_decision_self_check.application.ports import AdvisoryParkedError
from credit_decision_self_check.domain.models import (
    AdvisoryCritique,
    AssessmentRequest,
    ConcernLevel,
    Verdict,
)
from tests.fakes import ScriptedAdvisor, build_deterministic


def _assessment(query: str = "ACME SAS"):
    return build_deterministic().assess(AssessmentRequest(query=query))


def test_off_by_default_raises_parked_error() -> None:
    layer = AdvisoryLayer(ScriptedAdvisor(), enabled=False)
    with pytest.raises(AdvisoryParkedError):
        layer.assess(_assessment())


def test_enabled_returns_non_binding_opinion() -> None:
    layer = AdvisoryLayer(ScriptedAdvisor(concern=ConcernLevel.medium), enabled=True)
    opinion = layer.assess(_assessment())
    assert opinion.enabled is True
    assert opinion.concern_level is ConcernLevel.medium
    assert "non-determinative" in opinion.disclaimer


def test_reflexion_revises_its_own_judgement() -> None:
    advisor = ScriptedAdvisor(
        concern=ConcernLevel.high,
        critiques=[
            AdvisoryCritique(satisfied=False, revised_concern=ConcernLevel.low, note="over-read"),
        ],
    )
    opinion = AdvisoryLayer(advisor, enabled=True, max_rounds=1).assess(_assessment())
    assert opinion.concern_level is ConcernLevel.low
    assert opinion.reflection.revised is True
    assert opinion.reflection.rounds == 1


def test_containment_concern_never_changes_the_verdict() -> None:
    assessment = _assessment("ACME SAS")
    layer = AdvisoryLayer(ScriptedAdvisor(concern=ConcernLevel.high), enabled=True)
    opinion = layer.assess(assessment)
    # A HIGH concern is attached as advice, but the code verdict stays GO (advisory never decides).
    assert assessment.verdict is Verdict.GO
    assert opinion.concern_level is ConcernLevel.high
