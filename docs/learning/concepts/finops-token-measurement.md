# FinOps: token measurement (pipeline vs single-pass vs Reflexion)

The shared method (count the real prompt tokens with tiktoken, pin the call counts in a test so a
regression is caught by CI not a bill) is the #4 concept:
github.com/KanmegneTabouguie/procurement-order-planner/blob/main/docs/learning/concepts/finops-token-measurement.md.
This doc only adds what is #5-specific.

## The #5 numbers

`bench/measure_tokens.py` counts input tokens (tiktoken `o200k_base`) of the real prompts for one
assessment (ACME SAS, GO), excluding model-dependent completion tokens. `bench/TOKENS.md` records:

| Strategy | LLM calls | Input tokens |
|----------|-----------|--------------|
| no-LLM pipeline (`DeterministicAssessor`) | 0 | 0 |
| single-pass (draft only) | 1 | 195 |
| Reflexion, faithful (draft + 1 critique) | 2 | 432 |
| Reflexion, worst case (draft + 2 critiques) | 3 | 669 |

(draft prompt = 195 tokens; critique prompt = 237 tokens.)

## The #5-specific reading

The verdict is **identical across all three** rows because of the equivalence gate (see
[reflexion-self-critique](reflexion-self-critique.md)): the pipeline, single-pass and Reflexion all
produce the same verdict. So **Reflexion buys ZERO on the decision** - its 195 -> 432 -> 669 token
climb is spent entirely on the self-critique, not on the outcome. That makes Reflexion's cost a
*quality bet*, not a *decision bet*: the only thing it can earn is a more honest explanation or a
justified downgrade to ABSTAIN. Whether that bet pays off is a quality question, answered by the
Langfuse model-quality home (see [evaluation-two-homes](evaluation-two-homes.md)), not by tokens.

The call counts are pinned offline so a regression cannot silently reintroduce extra rounds:
`tests/test_finops.py` asserts single-pass and faithful-Reflexion draft/critique call counts via the
`ScriptedLlm` counters.

## Where to look
`bench/measure_tokens.py`, `bench/TOKENS.md`, `tests/test_finops.py`, `infrastructure/litellm_llm.py`
(`draft_messages`, `critique_messages` - the prompts being measured). Decisions: AD2.
