"""The no-LLM reference engine AND the real MVP-core engine.

`DeterministicAssessor` resolves the counterparty, gathers grounded factors via the data-ports, and
applies `rules.decide`. It is what the LangGraph Reflexion agent must stay equivalent to on the
verdict (the equivalence gate). No LLM here: the explanation is the deterministic template.
"""

from __future__ import annotations

from ..domain.models import Assessment, AssessmentRequest, CreditPolicy
from ..domain.rules import DEFAULT_POLICY, decide
from . import engine
from .ports import (
    ClockPort,
    FinancialsPort,
    GuidelinePort,
    InsolvencyPort,
    RegistryPort,
    ScreeningPort,
)


class DeterministicAssessor:
    def __init__(
        self,
        registry: RegistryPort,
        insolvency: InsolvencyPort,
        screening: ScreeningPort,
        clock: ClockPort,
        policy: CreditPolicy = DEFAULT_POLICY,
        guidelines: GuidelinePort | None = None,
        financials: FinancialsPort | None = None,
    ) -> None:
        self._registry = registry
        self._insolvency = insolvency
        self._screening = screening
        self._clock = clock
        self._policy = policy
        self._guidelines = guidelines
        self._financials = financials

    def assess(self, request: AssessmentRequest) -> Assessment:
        now = self._clock.now()
        resolution = self._registry.resolve(request.query)
        if resolution.counterparty is None:
            return engine.abstain_unresolved(request, resolution.ambiguous)
        cp = resolution.counterparty
        factors = engine.gather_factors(cp, self._insolvency, self._screening, self._financials)
        result = decide(cp, factors, now, self._policy)
        cited = engine.retrieve_guidelines(self._guidelines)
        explanation = engine.explain(cp, result)
        return engine.build_assessment(cp, result, factors, explanation, guidelines=cited)
