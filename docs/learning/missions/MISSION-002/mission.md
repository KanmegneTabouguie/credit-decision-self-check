# MISSION-002: MVP-live (LangGraph Reflexion + LiteLLM + equivalence gate + FinOps + spans + prompt identity)

- **Mode:** Autonome (knowledge transfer after).
- **Objective:** wire the deterministic core to a real runtime - a LangGraph Reflexion loop and a
  LiteLLM draft/critique adapter - without weakening any safety property, and prove the LLM earns (or
  does not earn) its cost.

## Acceptance (all met)
- `ruff` + `mypy` (strict) + `pytest` green offline; tests run against a `ScriptedLlm` and
  `NoopTrace`, so CI needs no network or keys.
- Equivalence: the graph's verdict equals the no-LLM `DeterministicAssessor` for all 11 queries
  (`tests/test_graph.py::test_graph_verdict_equals_deterministic`).
- Cannot-upgrade invariant pinned (`test_cannot_upgrade_a_no_go`,
  `test_unfaithful_without_refetch_abstains`, `test_critique_error_fails_safe_to_abstain`).
- Untrusted-text boundary: the injection text is present but inside `<data>`, and the system prompt
  guards it; fail-safe parse of a malformed critique (`tests/test_litellm.py`).
- FinOps: `bench/TOKENS.md` recorded (0 / 195 / 432 / 669); call counts pinned
  (`tests/test_finops.py`).
- Audit fail-closed: `test_audit.py::test_fail_closed_when_audit_fails`.
- Prompt identity on each call: `test_prompts.py::test_draft_call_attaches_prompt_identity_metadata`.
- Live-validated this session: with a LiteLLM gateway configured, `assess` runs the Reflexion graph
  and returns GO (ACME) / NO_GO (GAMMA, hard_flag) / ABSTAIN (ZETA, age<12m), every factor sourced,
  spans emitted to the dedicated #5 Langfuse project.

## What was built
- `infrastructure/graph.py`: `LangGraphReflexion` (`StateGraph`:
  resolve -> gather -> decide -> draft -> reflect -> refetch/finalize), verdict recomputed by
  `rules.decide` each pass; spans (`assess`/`draft`/`reflect`) + `flush`; fail-closed audit write.
- `infrastructure/litellm_llm.py`: `LiteLLMLlm` (draft + critique, temperature 0, injectable
  `complete`), `_facts_block`/`_guidelines_block`, `parse_critique` (fail-safe), the `<data>` boundary.
- `prompts.py`: the versioned registry (`DRAFT_SYSTEM`, `CRITIQUE_SYSTEM`, ...), `Prompt.hash`,
  `.identity()`.
- `infrastructure/langfuse_trace.py` (`NoopTrace`/`LangfuseTrace`/`build_tracer`),
  `infrastructure/settings.py`, `app.py` composition root (`build_assessor` selects the graph only
  when a LiteLLM gateway is set, else the deterministic engine).
- `bench/measure_tokens.py` + `bench/TOKENS.md`.

## What this teaches
A framework (LangGraph) added as an adapter justified by a bounded cyclic loop (AD1), proven
equivalent to the plain core; the model confined to drafting/critiquing the explanation; and the
honest FinOps reading that Reflexion buys zero on the decision. See
[reflexion-self-critique](../../concepts/reflexion-self-critique.md),
[finops-token-measurement](../../concepts/finops-token-measurement.md),
[prompt-management](../../concepts/prompt-management.md),
[langfuse-observability](../../concepts/langfuse-observability.md).

## Deliverables
Decisions: AD1, AD2, AD5, AD8 (untrusted), AD11, AD12. Concepts as above.

## Practice next
Set `max_rounds=0` and confirm the single-pass path (`test_single_pass_skips_critique`), then feed a
`ScriptedLlm` an unfaithful-then-faithful critique pair and watch a refetch round keep the verdict.
Then try to make the critique "talk the verdict up" - confirm it cannot.
