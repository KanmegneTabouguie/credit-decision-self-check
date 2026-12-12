# MISSION-001: MVP-core (deterministic engine + grounding + hard-flag veto + abstention + golden gate)

- **Mode:** Autonome (knowledge transfer after).
- **Objective:** a verifiable, offline, deterministic core that turns a counterparty reference into a
  grounded `GO`/`NO_GO`/`ABSTAIN` pre-assessment, with the verdict as code and abstention first-class -
  no LLM, no keys, no network.

## Acceptance (all met)
- `uv run ruff check . && uv run mypy && uv run pytest -q` green offline [verified this session].
- Offline golden gate: `verdict_accuracy == 1.0`, `grounding_rate == 1.0`,
  `unsupported_affirmative == 0`, `hard_flag_integrity is True`
  (`tests/test_eval.py::test_offline_gate`, `evals/scorers.py`).
- The decision rules pinned by `tests/test_rules.py` (11 tests: hard flags, age, freshness, missing,
  ordering, determinism).

## What was built
- `domain/models.py`: `Verdict`, `FactorKey`/`FactorOutcome`, `CompanyStatus`, `Counterparty`,
  `Factor`, `Provenance`, `CreditPolicy`, `Assessment`, `AssessmentRequest`, `HumanDecision`.
- `domain/rules.py`: `decide` (ordered: hard flags -> policy -> missing -> stale -> age -> GO),
  `classify_outcome`, `is_stale`, `grounded`, `FRESHNESS_DAYS`, `MIN_AGE_DAYS`.
- `application/ports.py`: `RegistryPort`, `InsolvencyPort`, `ScreeningPort`, `ClockPort`, `Assessor`.
- `application/engine.py`: shared building blocks (`gather_factors`, `build_assessment`, `explain`,
  `abstain_unresolved`) - the thing that later makes equivalence structural.
- `application/deterministic.py`: `DeterministicAssessor` (resolve -> gather -> decide -> explain).
- `infrastructure/fixtures.py` (offline data-ports), `clock.py` (`FixedClock`/`SystemClock`),
  `audit.py` (`InMemoryAudit`).
- `data/counterparties.json` (ACME/BETA/GAMMA/DELTA/EPSILON/ZETA/ETA/THETA + ambiguous/unresolved),
  `data/credit_policy.json`.
- `evals/scenarios.yaml` (11 golden cases), `evals/scorers.py`, `evals/config.py` (`run_eval`).

## What this teaches
Grounding, the hard-flag veto and abstention as **code invariants**: the verdict is a pure ordered
function, "no unsupported affirmative" is structural, and "cannot confirm" becomes ABSTAIN. See
[deterministic-grounding-and-abstention](../../concepts/deterministic-grounding-and-abstention.md).

## Deliverables
Decisions: AD3, AD6, AD7 (inline in architecture.md). Concept:
[deterministic-grounding-and-abstention](../../concepts/deterministic-grounding-and-abstention.md).

## Practice next
Add a counterparty whose sanctions factor is exactly 1 day stale and a matching ABSTAIN scenario;
watch the gate stay green by abstaining, not by clearing. Then flip `min_age_months` in the policy and
confirm a borderline company moves between GO and ABSTAIN.
