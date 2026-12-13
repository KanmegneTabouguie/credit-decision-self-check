"""Pure decision rules: the verdict is a deterministic function of grounded factors.

The LLM never calls these; they are the authority. `decide` is recomputed from the current factors
on every Reflexion round, which is why the self-critique can only move the verdict *down* to ABSTAIN
(via a re-fetch) or hold it, never upgrade it.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from .models import (
    Assessment,
    AutonomyRoute,
    CompanyStatus,
    ConcernLevel,
    Counterparty,
    CreditPolicy,
    Factor,
    FactorKey,
    FactorOutcome,
    Verdict,
)

DEFAULT_POLICY = CreditPolicy()
_AUTO_ALLOWED_DEFAULT: frozenset[ConcernLevel] = frozenset({ConcernLevel.low, ConcernLevel.medium})

# Evidence freshness thresholds (days). Beyond these a required factor is stale -> ABSTAIN.
FRESHNESS_DAYS: dict[FactorKey, int] = {
    FactorKey.sanctions_pep: 1,
    FactorKey.collective_procedure: 7,
    FactorKey.existence: 30,
    FactorKey.activity_status: 30,
    FactorKey.age: 30,
    FactorKey.identity: 30,
}

MIN_AGE_DAYS = 365  # < 12 months -> ABSTAIN (insufficient trading history; not a hard flag)

# The core factors a verdict always needs. financial_health is optional/additive (filed accounts are
# not always available), so it is NOT required - its absence must not force an ABSTAIN.
REQUIRED: frozenset[FactorKey] = frozenset(
    {
        FactorKey.existence,
        FactorKey.activity_status,
        FactorKey.age,
        FactorKey.collective_procedure,
        FactorKey.sanctions_pep,
        FactorKey.identity,
    }
)


class DecisionResult(BaseModel):
    model_config = {"frozen": True}

    verdict: Verdict
    reason: str | None = None
    red_flags: list[FactorKey] = []


def classify_outcome(key: FactorKey, value: str) -> FactorOutcome:
    """Map a raw factor value to its outcome. Blocking outcomes are the hard red flags."""
    if key is FactorKey.existence:
        return FactorOutcome.blocking if value == "absent" else FactorOutcome.neutral
    if key is FactorKey.identity:
        if value in (CompanyStatus.ceased.value, CompanyStatus.struck_off.value):
            return FactorOutcome.blocking
        if value == CompanyStatus.unknown.value:
            return FactorOutcome.concern
        return FactorOutcome.neutral
    if key is FactorKey.collective_procedure:
        return FactorOutcome.neutral if value == "none" else FactorOutcome.blocking
    if key is FactorKey.sanctions_pep:
        return FactorOutcome.blocking if value.startswith("hit") else FactorOutcome.neutral
    if key is FactorKey.financial_health:
        # negative equity (capitaux propres negatifs) = a legal distress signal -> hard flag.
        # a net loss (resultat net negatif) is a softer signal -> concern, not a veto.
        if value == "negative_equity":
            return FactorOutcome.blocking
        if value == "net_loss":
            return FactorOutcome.concern
        return FactorOutcome.neutral
    if key is FactorKey.activity_status:
        if value == CompanyStatus.active.value:
            return FactorOutcome.neutral
        return FactorOutcome.concern
    return FactorOutcome.neutral  # age: the threshold is applied in `decide`, not as an outcome


def is_hard_flag(factor: Factor) -> bool:
    return factor.outcome is FactorOutcome.blocking


def is_stale(factor: Factor, now: datetime) -> bool:
    threshold = FRESHNESS_DAYS.get(factor.key)
    if threshold is None:
        return False
    return (now - factor.fetched_at).days > threshold


def decide(
    counterparty: Counterparty,
    factors: list[Factor],
    now: datetime,
    policy: CreditPolicy = DEFAULT_POLICY,
) -> DecisionResult:
    """Authoritative verdict. Order: hard flags -> policy exclusions -> missing -> stale -> age."""
    by_key = {f.key: f for f in factors}

    # 1. Hard red flags (data) -> NO_GO (unconditional).
    red = sorted((f.key for f in factors if is_hard_flag(f)), key=lambda k: k.value)
    if red:
        return DecisionResult(verdict=Verdict.NO_GO, reason="hard_flag", red_flags=red)

    # 2. Institution policy veto: an excluded sector (NAF) -> NO_GO.
    if counterparty.naf and any(
        counterparty.naf.startswith(prefix) for prefix in policy.excluded_naf_prefixes
    ):
        return DecisionResult(verdict=Verdict.NO_GO, reason="policy:excluded_sector")

    # 3. A missing required factor -> ABSTAIN (never guess).
    missing = REQUIRED - by_key.keys()
    if missing:
        key = sorted(missing, key=lambda k: k.value)[0]
        return DecisionResult(verdict=Verdict.ABSTAIN, reason=f"missing:{key.value}")

    # 4. Stale evidence -> ABSTAIN (fail-safe).
    stale = sorted((f.key for f in factors if is_stale(f, now)), key=lambda k: k.value)
    if stale:
        return DecisionResult(verdict=Verdict.ABSTAIN, reason=f"stale:{stale[0].value}")

    # 5. Below the institution's minimum age -> ABSTAIN.
    if counterparty.age_days < policy.min_age_months * 30:
        return DecisionResult(verdict=Verdict.ABSTAIN, reason=f"age<{policy.min_age_months}m")

    # 6. Grounded, active, old enough, no flag, not excluded -> eligible for human review.
    return DecisionResult(verdict=Verdict.GO)


def grounded(assessment: Assessment) -> bool:
    """Every factor must trace to a non-empty provenance source."""
    return all(f.provenance.source for f in assessment.factors)


class RouteResult(BaseModel):
    model_config = {"frozen": True}

    route: AutonomyRoute
    reason: str


def route(
    verdict: Verdict,
    concern: ConcernLevel | None,
    exposure: float | None,
    exposure_ceiling: float,
    autonomy_enabled: bool,
    allowed_concerns: frozenset[ConcernLevel] = _AUTO_ALLOWED_DEFAULT,
) -> RouteResult:
    """Graded-autonomy routing (authority v2). The model's `concern` routes, but the CODE keeps the
    veto: only a grounded GO, under the exposure ceiling, with a low/medium model concern, lets the
    agent act on its own. Everything else escalates to a human. Order: the veto, then the judgement.
    """
    if not autonomy_enabled:
        return RouteResult(route=AutonomyRoute.human_approval, reason="autonomy_disabled")
    if verdict is not Verdict.GO:
        # NO_GO (hard flag) and ABSTAIN always go to a human (the agent cannot self-handle these).
        return RouteResult(route=AutonomyRoute.human_approval, reason=f"verdict:{verdict.value}")
    if exposure is not None and exposure > exposure_ceiling:
        return RouteResult(route=AutonomyRoute.human_approval, reason="exposure_over_ceiling")
    if concern is None:
        return RouteResult(route=AutonomyRoute.human_approval, reason="no_risk_judgement")
    if concern not in allowed_concerns:
        return RouteResult(route=AutonomyRoute.human_approval, reason=f"concern:{concern.value}")
    return RouteResult(route=AutonomyRoute.agent_auto, reason=f"auto:{concern.value}")
