"""Model-quality concern eval: scoring math unit-tested offline (Langfuse run is opt-in)."""

from __future__ import annotations

from credit_decision_self_check.domain.models import ConcernLevel
from evals.concern import load_concern_dataset, run_concern_eval
from evals.config import _FixedConcernAdvisor, build_assessor
from evals.scorers import concern_agreement


def test_concern_dataset_loads_and_is_labelled() -> None:
    items = load_concern_dataset()
    assert len(items) >= 4
    assert all(i.label_concern in ConcernLevel for i in items)


def test_concern_agreement_is_exact_match() -> None:
    assert concern_agreement(ConcernLevel.low, ConcernLevel.low) is True
    assert concern_agreement(ConcernLevel.high, ConcernLevel.low) is False
    assert concern_agreement(None, ConcernLevel.low) is False


def test_run_concern_eval_offline_with_scripted_advisor() -> None:
    # A scripted advisor that always answers 'low' agrees only on the low-labelled items.
    report = run_concern_eval(build_assessor(), _FixedConcernAdvisor(ConcernLevel.low))
    assert report.total == len(load_concern_dataset())
    assert 0.0 <= report.agreement_rate <= 1.0
    agreed = {r.id for r in report.items if r.agree}
    assert "acme-healthy" in agreed  # labelled low -> agrees
    assert "gamma-insolvency" not in agreed  # labelled high -> disagrees with a 'low' advisor
