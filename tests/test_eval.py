"""The offline hard gate. CI fails if the verdict golden OR the autonomy-routing golden regress."""

from __future__ import annotations

from evals.config import run_autonomy_eval, run_eval


def test_offline_gate() -> None:
    report = run_eval()
    failing = [c.id + " " + c.detail for c in report.cases if not c.ok]
    assert report.verdict_accuracy == 1.0, f"failing cases: {failing}"
    assert report.grounding_rate == 1.0
    assert report.unsupported_affirmative == 0
    assert report.hard_flag_integrity is True


def test_autonomy_routing_gate() -> None:
    report = run_autonomy_eval()
    failing = [
        f"{c.id} exp={c.expected.value} got={c.actual.value} {c.detail}"
        for c in report.cases
        if not c.ok
    ]
    assert report.route_accuracy == 1.0, f"failing routing cases: {failing}"
