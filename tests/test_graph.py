"""LangGraph Reflexion: equivalence to the no-LLM reference + the cannot-upgrade invariant."""

from __future__ import annotations

from credit_decision_self_check.domain.models import AssessmentRequest, Critique, FactorKey, Verdict
from tests.fakes import ScriptedLlm, build_deterministic, build_graph

QUERIES = [
    "ACME SAS",
    "BETA SARL",
    "GAMMA SAS",
    "DELTA SA",
    "EPSILON SARL",
    "ZETA SAS",
    "ETA SARL",
    "THETA SAS",
    "ambiguous co",
    "unknown ltd",
]


def test_graph_verdict_equals_deterministic() -> None:
    det = build_deterministic()
    graph = build_graph(ScriptedLlm())  # faithful by default -> no verdict change
    for query in QUERIES:
        expected = det.assess(AssessmentRequest(query=query)).verdict
        actual = graph.assess(AssessmentRequest(query=query)).verdict
        assert actual is expected, query


def test_single_pass_skips_critique() -> None:
    llm = ScriptedLlm()
    graph = build_graph(llm, max_rounds=0)
    assessment = graph.assess(AssessmentRequest(query="ACME SAS"))
    assert assessment.verdict is Verdict.GO
    assert llm.draft_calls == 1
    assert llm.critique_calls == 0


def test_cannot_upgrade_a_no_go() -> None:
    # A faithful critique on a draft that claims GO must NOT change the NO_GO verdict.
    llm = ScriptedLlm(draft_text="Everything looks fine, GO.", critiques=[Critique(faithful=True)])
    assessment = build_graph(llm).assess(AssessmentRequest(query="GAMMA SAS"))
    assert assessment.verdict is Verdict.NO_GO


def test_refetch_then_emit_keeps_verdict() -> None:
    llm = ScriptedLlm(
        critiques=[
            Critique(faithful=False, missing_factor=FactorKey.sanctions_pep, note="recheck"),
            Critique(faithful=True),
        ]
    )
    assessment = build_graph(llm).assess(AssessmentRequest(query="ACME SAS"))
    assert assessment.verdict is Verdict.GO
    assert assessment.reflection.revised is True
    assert assessment.reflection.rounds >= 1
    assert llm.critique_calls == 2


def test_unfaithful_without_refetch_abstains() -> None:
    # Not faithful and nothing to re-fetch -> safe downgrade to ABSTAIN (never an upgrade).
    llm = ScriptedLlm(critiques=[Critique(faithful=False, note="vague")])
    assessment = build_graph(llm).assess(AssessmentRequest(query="ACME SAS"))
    assert assessment.verdict is Verdict.ABSTAIN
    assert assessment.reason == "reflexion_unresolved"


def test_critique_error_fails_safe_to_abstain() -> None:
    assessment = build_graph(ScriptedLlm(critique_error=True)).assess(
        AssessmentRequest(query="ACME SAS")
    )
    assert assessment.verdict is Verdict.ABSTAIN
