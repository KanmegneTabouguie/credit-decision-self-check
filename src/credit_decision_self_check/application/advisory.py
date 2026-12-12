"""The feature-gated advisory layer: a NON-BINDING soft-signal judgement, revised by Reflexion.

Containment is structural: this runs separately from the verdict and returns an AdvisoryOpinion; it
is never passed into `rules.decide`, so `concern_level` cannot change the verdict (AD4/AD14, NFR6).
When OFF it raises a documented parked error (never a silent empty).
"""

from __future__ import annotations

from ..domain.models import AdvisoryOpinion, Assessment, Reflection
from .ports import AdvisorPort, AdvisoryParkedError


class AdvisoryLayer:
    def __init__(self, advisor: AdvisorPort, enabled: bool, max_rounds: int = 1) -> None:
        self._advisor = advisor
        self._enabled = enabled
        self._max_rounds = max_rounds

    def assess(self, assessment: Assessment, exposure: float | None = None) -> AdvisoryOpinion:
        if not self._enabled:
            raise AdvisoryParkedError(
                "advisory layer is OFF (ADVISORY_ENABLED=false); it is feature-gated and reversible"
            )
        opinion = self._advisor.propose(assessment, exposure)
        notes = list(opinion.reflection.notes)
        revised = False
        rounds = 0
        while rounds < self._max_rounds:
            rounds += 1
            critique = self._advisor.critique(opinion)
            if critique.satisfied:
                break
            revised = True
            notes.append(critique.note or "revised")
            new_concern = critique.revised_concern or opinion.concern_level
            opinion = opinion.model_copy(update={"concern_level": new_concern})
        return opinion.model_copy(
            update={
                "enabled": True,
                "reflection": Reflection(rounds=rounds, revised=revised, notes=notes),
            }
        )
