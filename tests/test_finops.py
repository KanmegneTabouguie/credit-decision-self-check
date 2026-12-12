"""FinOps call counts: single-pass = 1 call; faithful Reflexion = 2 (draft + 1 critique)."""

from __future__ import annotations

from credit_decision_self_check.domain.models import AssessmentRequest
from tests.fakes import ScriptedLlm, build_graph


def test_single_pass_is_one_call() -> None:
    llm = ScriptedLlm()
    build_graph(llm, max_rounds=0).assess(AssessmentRequest(query="ACME SAS"))
    assert (llm.draft_calls, llm.critique_calls) == (1, 0)


def test_reflexion_faithful_is_two_calls() -> None:
    llm = ScriptedLlm()
    build_graph(llm, max_rounds=2).assess(AssessmentRequest(query="ACME SAS"))
    assert (llm.draft_calls, llm.critique_calls) == (1, 1)
