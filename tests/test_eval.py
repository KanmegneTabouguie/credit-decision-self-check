"""The offline hard gate (MVP-core). CI fails if any of these regress."""

from __future__ import annotations

from evals.config import run_eval


def test_offline_gate() -> None:
    report = run_eval()
    failing = [c.id + " " + c.detail for c in report.cases if not c.ok]
    assert report.verdict_accuracy == 1.0, f"failing cases: {failing}"
    assert report.grounding_rate == 1.0
    assert report.unsupported_affirmative == 0
    assert report.hard_flag_integrity is True
