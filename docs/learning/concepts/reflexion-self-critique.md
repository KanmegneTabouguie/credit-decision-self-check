# Reflexion and self-critique (the cannot-upgrade invariant)

## The pattern

**Reflexion** = draft -> critique your own draft -> revise, over a bounded number of rounds. In #5 the
model drafts the *explanation* of a verdict and then critiques that explanation. The key design move
(AD5): the **verdict is never in the model's output**. It is recomputed by pure code every round, so
the self-critique can only ever make the outcome *more* conservative, never more confident.

## The shape in code

The loop lives in `infrastructure/graph.py` (`LangGraphReflexion`), a compiled `StateGraph`:

```
resolve -> gather -> decide -> draft -> reflect --+--> finalize_emit    (faithful, or rounds spent)
                      ^                            |--> refetch -> decide   (a missing factor, bounded)
                      |                            |--> finalize_abstain    (unfaithful, nothing to refetch)
```

- `_decide` calls `domain.rules.decide` on the current factors. This is the authority.
- `_draft` asks the `LlmPort` to write the explanation (`litellm_llm.py::LiteLLMLlm.draft`).
- `_reflect` asks the model to critique its own draft (`LiteLLMLlm.critique`), returning a `Critique`
  (`faithful`, `missing_factor`, `stale`, `note`). It can route to `refetch`, `emit` or `abstain`.
- `_refetch` re-runs exactly one data-port fetch (sanctions or collective procedure), then loops back
  to `_decide`, which recomputes the verdict from the refreshed factors.

Because `decide` is recomputed after a refetch, a refetch can only turn up a *new hard flag or a stale
fact* - which moves the verdict down to `NO_GO`/`ABSTAIN`. There is no path where the critique adds a
factor that turns an `ABSTAIN`/`NO_GO` into a `GO`.

## The invariant, proven

`tests/test_graph.py` pins the invariant directly:

- `test_cannot_upgrade_a_no_go`: a faithful critique on a draft that literally says "Everything looks
  fine, GO." still returns `NO_GO` for GAMMA (which has an active collective procedure).
- `test_unfaithful_without_refetch_abstains`: not faithful and nothing to refetch -> `ABSTAIN`
  (`reason == "reflexion_unresolved"`), a downgrade, never an upgrade.
- `test_critique_error_fails_safe_to_abstain`: an `LlmError` in reflect -> `ABSTAIN`.
- `test_refetch_then_emit_keeps_verdict`: a refetch round then a faithful critique keeps `GO` and
  records `reflection.revised == True`, `rounds >= 1`.

Fail-safe parsing backs this up: `litellm_llm.py::parse_critique` returns
`Critique(faithful=False, stale=True, note="unparseable")` on any non-JSON, so a rambling model drives
the loop to abstain rather than to a false `GO`.

## Bounds (denial-of-wallet + termination)

Two bounds, both from config: `max_rounds` (default 2, `REFLEXION_MAX_ROUNDS`) caps critique rounds -
`_reflect` short-circuits to `emit` once `rounds >= max_rounds`; `max_refetches` (default 1) caps the
re-fetch. The LiteLLM call carries `max_tokens` (`REFLEXION_TOKEN_CAP`, default 6000) as the per-call
token cap. `max_rounds=0` is the single-pass baseline (`test_single_pass_skips_critique`: draft once,
no critique).

## The equivalence gate

The decisive safety property: the graph's verdict must equal the no-LLM `DeterministicAssessor` for
every scenario (`test_graph_verdict_equals_deterministic`, 11 queries). This is structural, not
coincidental, because both call the *same* building blocks: `application/engine.py` (`gather_factors`,
`build_assessment`, `explain`) and `domain/rules.py` (`decide`). The LLM sits strictly outside the
verdict path. The equivalence line is the #2/#3/#4 lesson carried forward; in the fully-autonomous
mode (v3) it degrades to a divergence *monitor* rather than a hard gate (see
[graded-and-full-autonomy](graded-and-full-autonomy.md)).

## Where to look
`infrastructure/graph.py`, `infrastructure/litellm_llm.py` (`parse_critique`, the untrusted
`<data>` boundary), `domain/rules.py` (`decide`), `application/engine.py`, `tests/test_graph.py`,
`tests/test_litellm.py`. Decisions: AD1, AD2, AD5. Related: #3 equivalence/abstention; #2
untrusted-text (`docs/learning/concepts/*` under
github.com/KanmegneTabouguie/{policyholder-qa,quote-assistant}).
