# Deterministic grounding and abstention

This is the #5 restatement of a cross-project rule. The shared parts live in #2 (grounding +
untrusted text) and #3 (abstention + equivalence); this doc only adds what is #5-specific. See
#3 abstention: github.com/KanmegneTabouguie/policyholder-qa/tree/main/docs/learning/concepts and #4
grounding: github.com/KanmegneTabouguie/procurement-order-planner/blob/main/docs/learning/concepts/deterministic-grounding-and-feasibility.md.

## Grounding: a factor is a data-port value, never a model claim

Every `Factor` is produced by `application/engine.py::gather_factors` from a data-port read, and each
carries a `Provenance(source, ref)` plus a `fetched_at`. `domain/rules.py::grounded` enforces the
invariant: every factor must trace to a non-empty `provenance.source`. The eval turns that into a hard
gate: `evals/scorers.py::is_unsupported_affirmative` flags any `GO` that is not fully grounded, and
`tests/test_eval.py::test_offline_gate` asserts `unsupported_affirmative == 0` and
`grounding_rate == 1.0`.

"No unsupported affirmative" is therefore structural: a `GO` can only exist if every one of the six
required factors was read from a source. The model cannot manufacture a `GO` because it never writes
the verdict (see [reflexion-self-critique](reflexion-self-critique.md)).

## The verdict is a pure, ordered function

`domain/rules.py::decide` is the authority. Its order matters and is the whole safety story:

1. **Hard red flags -> NO_GO** (unconditional): a blocking `FactorOutcome` on existence, identity
   (ceased/struck-off), collective procedure, or sanctions (`value.startswith("hit")`).
2. **Policy veto -> NO_GO**: NAF prefix in `excluded_naf_prefixes` (see
   [credit-policy-and-guidelines](credit-policy-and-guidelines.md)).
3. **Missing required factor -> ABSTAIN**: `REQUIRED = frozenset(FactorKey)`; never guess.
4. **Stale evidence -> ABSTAIN**: per-source `FRESHNESS_DAYS` (`sanctions_pep` 1 day,
   `collective_procedure` 7, registry factors 30).
5. **Too young -> ABSTAIN**: `age_days < MIN_AGE_DAYS` (365, i.e. `policy.min_age_months * 30`).
6. Otherwise **GO** (eligible for human review, never "approved").

`test_hard_flag_wins_over_abstain_conditions` pins that a sanctions hit on a too-young company is
still `NO_GO` - the order is load-bearing: the veto is evaluated before the abstain conditions.

## Abstention is first-class, and fail-safe comes from the adapters too

Abstention is not an error path, it is a verdict. The live adapters are written so that "cannot
confirm" becomes "abstain", never "clear":

- `registry_http.py`: an unreachable API returns `Resolution(counterparty=None)` -> the use-case
  returns `abstain_unresolved`; an unparseable creation date yields `age_days = 0` -> ABSTAIN (age).
- `bodacc_http.py`: on an API error it marks the factor `fetched_at = now - 3650 days`, so the
  freshness rule fires and the verdict ABSTAINS rather than silently clearing insolvency.
- `screening.py::StubScreening`: with no sanctions screen wired, it returns a stale `unchecked`
  factor -> ABSTAIN. Honest: no screen, no GO.

## Where to look
`domain/rules.py` (`decide`, `classify_outcome`, `is_stale`, `grounded`, `FRESHNESS_DAYS`,
`MIN_AGE_DAYS`), `application/engine.py` (`gather_factors`, `abstain_unresolved`), `evals/scorers.py`,
`tests/test_rules.py`, `tests/test_eval.py`, `infrastructure/{registry,bodacc}_http.py`,
`infrastructure/screening.py`. Decisions: AD3, AD6, AD7, AD9.
