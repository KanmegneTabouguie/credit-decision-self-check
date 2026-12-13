"""Shared pure building blocks used by BOTH the DeterministicAssessor and the Reflexion loop.

Keeping gather / build / explain in one place is what makes the equivalence gate structural: the
Reflexion agent and the no-LLM reference compute the verdict from the *same* factors and rules.
"""

from __future__ import annotations

import hashlib

from ..domain.models import (
    Assessment,
    AssessmentRequest,
    Counterparty,
    Factor,
    FactorKey,
    GuidelineSnippet,
    Provenance,
    Reflection,
    Verdict,
)
from ..domain.rules import DecisionResult, classify_outcome
from .ports import FinancialsPort, GuidelinePort, InsolvencyPort, ScreeningPort

REGISTRY_SOURCE = "recherche-entreprises"
# The relevant EBA area for this agent (SME creditworthiness); used to retrieve cited passages.
GUIDELINE_QUERY = "creditworthiness assessment micro small enterprises borrower information"


def retrieve_guidelines(port: GuidelinePort | None, k: int = 2) -> list[GuidelineSnippet]:
    return port.retrieve(GUIDELINE_QUERY, k) if port is not None else []


def assessment_id(seed: str) -> str:
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


def gather_factors(
    cp: Counterparty,
    insolvency: InsolvencyPort,
    screening: ScreeningPort,
    financials: FinancialsPort | None = None,
) -> list[Factor]:
    registry_prov = Provenance(source=REGISTRY_SOURCE, ref=cp.siren)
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
    collective = insolvency.collective_procedure(cp.siren)
    sanctions = screening.screen_entity(cp.name, {"siren": cp.siren})
    factors = [*registry_factors, collective, sanctions]
    extra = _financial_factor(cp, financials)
    if extra is not None:
        factors.append(extra)
    return factors


def _financial_factor(cp: Counterparty, financials: FinancialsPort | None) -> Factor | None:
    """Optional, additive: derive a grounded financial_health factor from filed accounts, if any.

    Negative equity -> hard flag (legal distress). A net loss -> a softer concern. Absence of filed
    accounts does NOT abstain (not a required factor); it simply adds no factor."""
    if financials is None:
        return None
    acc = financials.get_financials(cp.siren)
    if acc is None:
        return None
    if acc.equity_eur is not None and acc.equity_eur < 0:
        value = "negative_equity"
    elif acc.net_result_eur is not None and acc.net_result_eur < 0:
        value = "net_loss"
    else:
        value = "ok"
    return Factor(
        key=FactorKey.financial_health,
        value=value,
        outcome=classify_outcome(FactorKey.financial_health, value),
        provenance=Provenance(source=acc.source, ref=f"{acc.siren}:FY{acc.fiscal_year}"),
        fetched_at=acc.fetched_at,
    )


def explain(cp: Counterparty, result: DecisionResult) -> str:
    """Deterministic, template explanation (the no-LLM path and the fail-safe)."""
    head = f"{cp.name} (SIREN {cp.siren}): {result.verdict.value}."
    if result.verdict is Verdict.NO_GO:
        flags = ", ".join(k.value for k in result.red_flags)
        return f"{head} Blocking red flag(s): {flags}. Referred to a human."
    if result.verdict is Verdict.ABSTAIN:
        return f"{head} Insufficient grounded evidence ({result.reason}). Referred to a human."
    return (
        f"{head} Eligible for human review: active, grounded, no red flag, trading history "
        "sufficient. This is decision support, not an approval."
    )


def build_assessment(
    cp: Counterparty,
    result: DecisionResult,
    factors: list[Factor],
    explanation: str,
    reflection: Reflection | None = None,
    guidelines: list[GuidelineSnippet] | None = None,
) -> Assessment:
    return Assessment(
        assessment_id=assessment_id(cp.siren),
        verdict=result.verdict,
        counterparty=cp,
        factors=factors,
        red_flags=result.red_flags,
        provenance=[f.provenance for f in factors],
        explanation=explanation,
        reason=result.reason,
        reflection=reflection or Reflection(),
        guidelines=guidelines or [],
    )


def abstain_unresolved(request: AssessmentRequest, ambiguous: bool) -> Assessment:
    reason = "ambiguous" if ambiguous else "unresolved"
    return Assessment(
        assessment_id=assessment_id(request.query),
        verdict=Verdict.ABSTAIN,
        counterparty=None,
        reason=reason,
        explanation=(
            f"Counterparty '{request.query}' could not be resolved ({reason}). Referred to a human."
        ),
    )
