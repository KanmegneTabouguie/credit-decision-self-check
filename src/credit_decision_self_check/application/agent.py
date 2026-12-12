"""Graded-autonomy agent (authority v2): the model's risk judgement ROUTES, the code keeps the VETO.

For a grounded GO under the exposure ceiling with a low/medium model concern, the agent acts on its
own (a provisional, reversible, audited outcome). Hard flags (NO_GO), ABSTAIN, a high concern, an
exposure over the ceiling, or the kill-switch (autonomy disabled) all escalate to a human. The facts
verdict stays deterministic (equivalence gate); the model never overrides the veto.
"""

from __future__ import annotations

from ..domain.models import AgentOutcome, AssessmentRequest, AuditRecord, CreditPolicy, Verdict
from ..domain.rules import DEFAULT_POLICY, route
from .advisory import AdvisoryLayer
from .ports import Assessor, AuditPort, ClockPort, LlmError


class AgentDecider:
    def __init__(
        self,
        assessor: Assessor,
        advisory: AdvisoryLayer,
        audit: AuditPort,
        clock: ClockPort,
        autonomy_enabled: bool,
        policy: CreditPolicy = DEFAULT_POLICY,
    ) -> None:
        self._assessor = assessor
        self._advisory = advisory
        self._audit = audit
        self._clock = clock
        self._autonomy_enabled = autonomy_enabled
        self._policy = policy

    def decide(self, request: AssessmentRequest) -> AgentOutcome:
        assessment = self._assessor.assess(request)

        # The model's risk judgement is only needed (and only trusted to route) for a grounded GO.
        concern = None
        if self._autonomy_enabled and assessment.verdict is Verdict.GO:
            try:
                concern = self._advisory.assess(assessment, request.exposure_amount).concern_level
            except LlmError:
                concern = None  # no judgement -> the route falls back to a human (fail-safe)

        result = route(
            verdict=assessment.verdict,
            concern=concern,
            exposure=request.exposure_amount,
            exposure_ceiling=self._policy.exposure_ceiling_eur,
            autonomy_enabled=self._autonomy_enabled,
            allowed_concerns=frozenset(self._policy.auto_allowed_concerns),
        )
        outcome = AgentOutcome(
            assessment=assessment,
            concern_level=concern,
            route=result.route,
            provisional=result.route.value == "agent_auto",
            reason=result.reason,
            exposure=request.exposure_amount,
            exposure_ceiling=self._policy.exposure_ceiling_eur,
        )
        self._audit.record(
            AuditRecord(
                assessment_id=assessment.assessment_id,
                query=request.query,
                verdict=assessment.verdict,
                factors=assessment.factors,
                reason=f"{result.route.value}:{result.reason}",
                reflection=assessment.reflection,
                created_at=self._clock.now(),
            )
        )
        return outcome
