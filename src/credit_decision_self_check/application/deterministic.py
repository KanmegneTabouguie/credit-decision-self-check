"""The no-LLM reference engine AND the real MVP-core engine.

`DeterministicAssessor` resolves the counterparty, gathers grounded factors via the data-ports, and
applies `rules.decide`. It is what the LangGraph Reflexion agent must stay equivalent to on the
verdict (the equivalence gate). No LLM here: the explanation is the deterministic template.
"""

from __future__ import annotations

from ..domain.models import Assessment, AssessmentRequest
from ..domain.rules import decide
from . import engine
from .ports import ClockPort, InsolvencyPort, RegistryPort, ScreeningPort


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
            return engine.abstain_unresolved(request, resolution.ambiguous)
        cp = resolution.counterparty
        factors = engine.gather_factors(cp, self._insolvency, self._screening)
        result = decide(cp, factors, now)
        return engine.build_assessment(cp, result, factors, engine.explain(cp, result))
