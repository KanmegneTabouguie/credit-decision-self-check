"""Fully-autonomous credit agent (authority v3): the MODEL chooses skills AND decides the verdict.

A bounded tool-calling loop: the model calls gathering skills (registry / BODACC / sanctions) then
`submit_decision`. Compensating controls, because credit scoring is high-risk (AI Act Annex III):
- a sanctions/PEP hit is a hard LEGAL floor -> a model GO is overridden to NO_GO (not a credit
  judgement; lending to a sanctioned party is illegal, so this floor stays regardless);
- the deterministic engine runs in SHADOW (divergence is logged, never overrides, except the floor);
- bounded steps + token budget -> ABSTAIN; every step audited; prompt identity on each call.
Not the default path: it sits behind a kill-switch; the code-decides workflow stays the gate.
"""

from __future__ import annotations

from typing import Any

from ..domain.models import (
    Assessment,
    AssessmentRequest,
    AuditRecord,
    AutonomousOutcome,
    Counterparty,
    Factor,
    FactorKey,
    Provenance,
    Verdict,
)
from ..domain.rules import DecisionResult, classify_outcome
from ..prompts import AGENT_SYSTEM
from . import engine
from .deterministic import DeterministicAssessor
from .ports import (
    AgentLlmPort,
    AuditPort,
    ClockPort,
    InsolvencyPort,
    LlmError,
    RegistryPort,
    ScreeningPort,
    ToolCall,
)


def _fn(name: str, description: str, props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": props, "required": required},
        },
    }


_STR = {"type": "string"}
TOOLS: list[dict[str, Any]] = [
    _fn("get_company", "Resolve the company; returns existence, status, age, legal form, NAF, LEI.",
        {"query": _STR}, ["query"]),
    _fn("get_collective_procedure", "BODACC: is there an active collective (insolvency) procedure?",
        {"siren": _STR}, ["siren"]),
    _fn("screen_sanctions", "Sanctions / PEP screening for the counterparty.",
        {"name": _STR, "siren": _STR}, ["name"]),
    _fn(
        "submit_decision", "Finalise: verdict GO|NO_GO|ABSTAIN + reason + explanation.",
        {"verdict": _STR, "reason": _STR, "explanation": _STR},
        ["verdict", "reason", "explanation"],
    ),
]


def _parse_verdict(value: Any) -> Verdict:
    text = str(value)
    return Verdict(text) if text in {v.value for v in Verdict} else Verdict.ABSTAIN


class AutonomousCreditAgent:
    def __init__(
        self,
        registry: RegistryPort,
        insolvency: InsolvencyPort,
        screening: ScreeningPort,
        clock: ClockPort,
        llm: AgentLlmPort,
        audit: AuditPort,
        shadow: DeterministicAssessor,
        max_steps: int = 6,
    ) -> None:
        self._registry = registry
        self._insolvency = insolvency
        self._screening = screening
        self._clock = clock
        self._llm = llm
        self._audit = audit
        self._shadow = shadow
        self._max_steps = max_steps

    def assess(self, request: AssessmentRequest) -> AutonomousOutcome:
        now = self._clock.now()
        user = f"query=<data>{request.query}</data> exposure={request.exposure_amount}"
        messages: list[dict[str, str]] = [
            {"role": "system", "content": AGENT_SYSTEM.text},
            {"role": "user", "content": user},
        ]
        cp: Counterparty | None = None
        factors: dict[FactorKey, Factor] = {}
        sanctions_hit = False
        model_verdict: Verdict | None = None
        reason: str | None = None
        explanation = ""
        steps = 0

        while steps < self._max_steps:
            steps += 1
            try:
                calls = self._llm.step(messages, TOOLS)
            except LlmError:
                break  # fail safe -> no decision -> ABSTAIN
            if not calls:
                break
            submit = next((c for c in calls if c.name == "submit_decision"), None)
            if submit is not None:
                model_verdict = _parse_verdict(submit.arguments.get("verdict"))
                reason = submit.arguments.get("reason")
                explanation = str(submit.arguments.get("explanation", ""))
                break
            for call in calls:
                observation, cp, hit = self._dispatch(call, cp, factors)
                sanctions_hit = sanctions_hit or hit
                messages.append(
                    {"role": "user", "content": f"OBSERVATION {call.name}: {observation}"}
                )

        if model_verdict is None:
            model_verdict = Verdict.ABSTAIN
            reason = "max_steps"

        # Legal floor: GO + sanctions hit -> NO_GO (a compliance control, not a credit judgement).
        floor_applied = sanctions_hit and model_verdict is Verdict.GO
        final_verdict = Verdict.NO_GO if floor_applied else model_verdict
        if floor_applied:
            reason = "sanctions_floor"

        shadow_verdict = self._shadow.assess(request).verdict  # deterministic baseline, no override
        assessment = self._build(
            request, cp, final_verdict, reason, explanation, factors, floor_applied
        )
        self._audit.record(
            AuditRecord(
                assessment_id=assessment.assessment_id,
                query=request.query,
                verdict=final_verdict,
                factors=assessment.factors,
                reason=f"autonomous model={model_verdict.value} shadow={shadow_verdict.value} "
                f"diverged={model_verdict is not shadow_verdict} floor={floor_applied}",
                created_at=now,
            )
        )
        return AutonomousOutcome(
            assessment=assessment,
            model_verdict=model_verdict,
            shadow_verdict=shadow_verdict,
            diverged=model_verdict is not shadow_verdict,
            sanctions_floor_applied=floor_applied,
            steps=steps,
        )

    def _dispatch(
        self, call: ToolCall, cp: Counterparty | None, factors: dict[FactorKey, Factor]
    ) -> tuple[str, Counterparty | None, bool]:
        name, args = call.name, call.arguments
        if name == "get_company":
            resolved = self._registry.resolve(str(args.get("query", ""))).counterparty
            if resolved is None:
                return "company not found or ambiguous", cp, False
            cp = resolved
            prov = Provenance(source="recherche-entreprises", ref=cp.siren)
            for key, value in (
                (FactorKey.existence, "exists"),
                (FactorKey.activity_status, cp.status.value),
                (FactorKey.age, str(cp.age_days)),
                (FactorKey.identity, cp.status.value),
            ):
                factors[key] = Factor(
                    key=key, value=value, outcome=classify_outcome(key, value),
                    provenance=prov, fetched_at=cp.fetched_at,
                )
            return (
                f"siren={cp.siren} status={cp.status.value} age_days={cp.age_days} "
                f"naf={cp.naf} lei={cp.lei}",
                cp,
                False,
            )
        if name == "get_collective_procedure":
            siren = str(args.get("siren", cp.siren if cp else ""))
            factor = self._insolvency.collective_procedure(siren)
            factors[factor.key] = factor
            return f"collective_procedure={factor.value}", cp, False
        if name == "screen_sanctions":
            cp_name = str(args.get("name", cp.name if cp else ""))
            siren = str(args.get("siren", cp.siren if cp else ""))
            factor = self._screening.screen_entity(cp_name, {"siren": siren})
            factors[factor.key] = factor
            return f"sanctions={factor.value}", cp, factor.value.startswith("hit")
        return f"unknown tool {name}", cp, False

    def _build(
        self,
        request: AssessmentRequest,
        cp: Counterparty | None,
        verdict: Verdict,
        reason: str | None,
        explanation: str,
        factors: dict[FactorKey, Factor],
        floor_applied: bool,
    ) -> Assessment:
        if cp is None:
            return engine.abstain_unresolved(request, ambiguous=False)
        red = [FactorKey.sanctions_pep] if floor_applied else []
        result = DecisionResult(verdict=verdict, reason=reason, red_flags=red)
        text = explanation or engine.explain(cp, result)
        return engine.build_assessment(cp, result, list(factors.values()), text)
