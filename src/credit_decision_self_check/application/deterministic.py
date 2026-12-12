"""The no-LLM reference engine AND the real MVP-core engine.

`DeterministicAssessor` resolves the counterparty, gathers grounded factors via the data-ports, and
applies `rules.decide`. It is what the (later) LangGraph Reflexion agent must stay equivalent to on
the verdict (the equivalence gate). No LLM here: the explanation is a deterministic template.
"""

from __future__ import annotations

import hashlib

from ..domain.models import (
    Assessment,
    AssessmentRequest,
    Counterparty,
    Factor,
    FactorKey,
    Provenance,
    Reflection,
    Verdict,
)
from ..domain.rules import classify_outcome, decide
from .ports import ClockPort, InsolvencyPort, RegistryPort, ScreeningPort

_REGISTRY_SOURCE = "recherche-entreprises"


def _assessment_id(seed: str) -> str:
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


class DeterministicAssessor:
    def __init__(
        self,
        registry: RegistryPort,
        insolvency: InsolvencyPort,
        screening: ScreeningPort,
        clock: ClockPort,
    ) -> None:
        self._registry = registry
        self._insolvency = insolvency
        self._screening = screening
        self._clock = clock

    def assess(self, request: AssessmentRequest) -> Assessment:
        now = self._clock.now()
        resolution = self._registry.resolve(request.query)
        if resolution.counterparty is None:
            reason = "ambiguous" if resolution.ambiguous else "unresolved"
            return Assessment(
                assessment_id=_assessment_id(request.query),
                verdict=Verdict.ABSTAIN,
                counterparty=None,
                reason=reason,
                explanation=(
                    f"Counterparty '{request.query}' could not be resolved ({reason}). "
                    "Referred to a human."
                ),
            )

        cp = resolution.counterparty
        factors = self._gather(cp)
        result = decide(cp, factors, now)
        provenance = [f.provenance for f in factors]
        return Assessment(
            assessment_id=_assessment_id(cp.siren),
            verdict=result.verdict,
            counterparty=cp,
            factors=factors,
            red_flags=result.red_flags,
            provenance=provenance,
            explanation=_explain(cp, result.verdict, result.reason, result.red_flags),
            reason=result.reason,
            reflection=Reflection(),
        )

    def _gather(self, cp: Counterparty) -> list[Factor]:
        registry_prov = Provenance(source=_REGISTRY_SOURCE, ref=cp.siren)
        registry_factors = [
            Factor(
                key=key,
                value=value,
                outcome=classify_outcome(key, value),
                provenance=registry_prov,
                fetched_at=cp.fetched_at,
            )
            for key, value in (
                (FactorKey.existence, "exists"),
                (FactorKey.activity_status, cp.status.value),
                (FactorKey.age, str(cp.age_days)),
                (FactorKey.identity, cp.status.value),
            )
        ]
        collective = self._insolvency.collective_procedure(cp.siren)
        sanctions = self._screening.screen_entity(cp.name, {"siren": cp.siren})
        return [*registry_factors, collective, sanctions]


def _explain(
    cp: Counterparty,
    verdict: Verdict,
    reason: str | None,
    red_flags: list[FactorKey],
) -> str:
    head = f"{cp.name} (SIREN {cp.siren}): {verdict.value}."
    if verdict is Verdict.NO_GO:
        flags = ", ".join(k.value for k in red_flags)
        return f"{head} Blocking red flag(s): {flags}. Referred to a human."
    if verdict is Verdict.ABSTAIN:
        return f"{head} Insufficient grounded evidence ({reason}). Referred to a human."
    return (
        f"{head} Eligible for human review: active, grounded, no red flag, "
        f"trading history sufficient. This is decision support, not an approval."
    )
