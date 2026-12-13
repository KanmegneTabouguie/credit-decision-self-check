"""LangGraph Reflexion loop (resolve, gather, decide, draft, reflect, refetch/abstain).

The verdict is recomputed by `rules.decide` (pure code) on every pass, so the LLM critique can only
cause a re-fetch (which may move the verdict DOWN to ABSTAIN) or force ABSTAIN, never an upgrade.
The graph's verdict must equal the no-LLM `DeterministicAssessor` (the equivalence gate).
LangGraph is justified by this bounded cyclic loop (AD1); max_rounds=0 = the single-pass baseline.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..application import engine
from ..application.ports import (
    AuditPort,
    ClockPort,
    FinancialsPort,
    GuidelinePort,
    InsolvencyPort,
    LlmError,
    LlmPort,
    RegistryPort,
    ScreeningPort,
    TracePort,
)
from ..domain.models import (
    Assessment,
    AssessmentRequest,
    AuditRecord,
    Counterparty,
    CreditPolicy,
    Factor,
    FactorKey,
    GuidelineSnippet,
    Reflection,
    Verdict,
)
from ..domain.rules import DEFAULT_POLICY, DecisionResult, decide


class ReflexionState(TypedDict, total=False):
    request: AssessmentRequest
    now: datetime
    counterparty: Counterparty
    factors: list[Factor]
    result: DecisionResult
    explanation: str
    rounds: int
    refetches_left: int
    revised: bool
    notes: list[str]
    route: str
    missing: FactorKey
    guidelines: list[GuidelineSnippet]
    assessment: Assessment


class LangGraphReflexion:
    def __init__(
        self,
        registry: RegistryPort,
        insolvency: InsolvencyPort,
        screening: ScreeningPort,
        clock: ClockPort,
        llm: LlmPort,
        trace: TracePort,
        audit: AuditPort,
        max_rounds: int = 2,
        max_refetches: int = 1,
        policy: CreditPolicy = DEFAULT_POLICY,
        guidelines: GuidelinePort | None = None,
        financials: FinancialsPort | None = None,
    ) -> None:
        self._registry = registry
        self._insolvency = insolvency
        self._screening = screening
        self._clock = clock
        self._llm = llm
        self._trace = trace
        self._audit = audit
        self._max_rounds = max_rounds
        self._max_refetches = max_refetches
        self._policy = policy
        self._guidelines = guidelines
        self._financials = financials
        self._graph = self._build()

    def _build(self) -> Any:
        builder = StateGraph(ReflexionState)
        builder.add_node("resolve", self._resolve)
        builder.add_node("gather", self._gather)
        builder.add_node("decide", self._decide)
        builder.add_node("draft", self._draft)
        builder.add_node("reflect", self._reflect)
        builder.add_node("refetch", self._refetch)
        builder.add_node("finalize_emit", self._finalize_emit)
        builder.add_node("finalize_abstain", self._finalize_abstain)
        builder.add_edge(START, "resolve")
        builder.add_conditional_edges(
            "resolve", self._after_resolve, {"gather": "gather", "done": END}
        )
        builder.add_edge("gather", "decide")
        builder.add_edge("decide", "draft")
        builder.add_edge("draft", "reflect")
        builder.add_conditional_edges(
            "reflect",
            self._after_reflect,
            {"refetch": "refetch", "emit": "finalize_emit", "abstain": "finalize_abstain"},
        )
        builder.add_edge("refetch", "decide")
        builder.add_edge("finalize_emit", END)
        builder.add_edge("finalize_abstain", END)
        return builder.compile()

    def assess(self, request: AssessmentRequest) -> Assessment:
        now = self._clock.now()
        with self._trace.span("assess"):
            initial: ReflexionState = {
                "request": request,
                "now": now,
                "rounds": 0,
                "refetches_left": self._max_refetches,
                "revised": False,
                "notes": [],
            }
            final = self._graph.invoke(initial)
        assessment: Assessment = final["assessment"]
        # Fail-closed: no assessment is returned without its audit record (AI-Act Art. 12).
        self._audit.record(
            AuditRecord(
                assessment_id=assessment.assessment_id,
                query=request.query,
                verdict=assessment.verdict,
                factors=assessment.factors,
                reason=assessment.reason,
                reflection=assessment.reflection,
                created_at=now,
            )
        )
        self._trace.flush()  # send batched spans (short-lived runs would otherwise lose them)
        return assessment

    # --- nodes -------------------------------------------------------------
    def _resolve(self, state: ReflexionState) -> ReflexionState:
        res = self._registry.resolve(state["request"].query)
        cp = res.counterparty
        if cp is None:
            return {"assessment": engine.abstain_unresolved(state["request"], res.ambiguous)}
        return {"counterparty": cp}

    def _after_resolve(self, state: ReflexionState) -> str:
        return "done" if state.get("assessment") is not None else "gather"

    def _gather(self, state: ReflexionState) -> ReflexionState:
        factors = engine.gather_factors(
            state["counterparty"], self._insolvency, self._screening, self._financials
        )
        return {"factors": factors, "guidelines": engine.retrieve_guidelines(self._guidelines)}

    def _decide(self, state: ReflexionState) -> ReflexionState:
        result = decide(state["counterparty"], state["factors"], state["now"], self._policy)
        return {"result": result}

    def _draft(self, state: ReflexionState) -> ReflexionState:
        cp, result = state["counterparty"], state["result"]
        explanation = engine.explain(cp, result)
        assessment = engine.build_assessment(
            cp, result, state["factors"], explanation, guidelines=state.get("guidelines", [])
        )
        try:
            with self._trace.span("draft"):
                text = self._llm.draft(assessment)
        except LlmError:
            text = engine.explain(cp, result)
        return {"explanation": text}

    def _reflect(self, state: ReflexionState) -> ReflexionState:
        rounds = state.get("rounds", 0)
        if rounds >= self._max_rounds:
            return {"route": "emit"}
        cp, result = state["counterparty"], state["result"]
        assessment = engine.build_assessment(cp, result, state["factors"], state["explanation"])
        try:
            with self._trace.span("reflect"):
                crit = self._llm.critique(assessment, state["explanation"])
        except LlmError:
            return {
                "route": "abstain",
                "revised": True,
                "notes": [*state.get("notes", []), "llm_error"],
            }
        rounds += 1
        if crit.faithful:
            return {"rounds": rounds, "route": "emit"}
        notes = [*state.get("notes", []), crit.note or "unfaithful"]
        if crit.missing_factor is not None and state.get("refetches_left", 0) > 0:
            return {
                "rounds": rounds,
                "revised": True,
                "notes": notes,
                "route": "refetch",
                "missing": crit.missing_factor,
                "refetches_left": state.get("refetches_left", 0) - 1,
            }
        return {"rounds": rounds, "revised": True, "notes": notes, "route": "abstain"}

    def _after_reflect(self, state: ReflexionState) -> str:
        return state["route"]

    def _refetch(self, state: ReflexionState) -> ReflexionState:
        cp, key = state["counterparty"], state["missing"]
        if key is FactorKey.collective_procedure:
            fresh = self._insolvency.collective_procedure(cp.siren)
        elif key is FactorKey.sanctions_pep:
            fresh = self._screening.screen_entity(cp.name, {"siren": cp.siren})
        else:
            return {"factors": state["factors"]}
        kept = [f for f in state["factors"] if f.key is not key]
        return {"factors": [*kept, fresh]}

    def _finalize_emit(self, state: ReflexionState) -> ReflexionState:
        cp, result = state["counterparty"], state["result"]
        reflection = Reflection(
            rounds=state.get("rounds", 0),
            revised=state.get("revised", False),
            notes=state.get("notes", []),
        )
        assessment = engine.build_assessment(
            cp, result, state["factors"], state["explanation"], reflection,
            guidelines=state.get("guidelines", []),
        )
        return {"assessment": assessment}

    def _finalize_abstain(self, state: ReflexionState) -> ReflexionState:
        cp = state["counterparty"]
        result = DecisionResult(verdict=Verdict.ABSTAIN, reason="reflexion_unresolved")
        reflection = Reflection(
            rounds=state.get("rounds", 0), revised=True, notes=state.get("notes", [])
        )
        explanation = engine.explain(cp, result)
        assessment = engine.build_assessment(
            cp, result, state["factors"], explanation, reflection,
            guidelines=state.get("guidelines", []),
        )
        return {"assessment": assessment}
