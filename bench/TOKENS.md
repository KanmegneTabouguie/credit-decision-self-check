# FinOps: token cost by strategy (#5)

Input tokens of the real prompts (tiktoken o200k_base), one assessment (ACME SAS, GO).
Completion tokens are model-dependent and excluded. The no-LLM pipeline is the floor.

| Strategy | LLM calls | Input tokens |
|----------|-----------|--------------|
| no-LLM pipeline (DeterministicAssessor) | 0 | 0 |
| single-pass (draft only) | 1 | 195 |
| Reflexion, faithful (draft + 1 critique) | 2 | 432 |
| Reflexion, worst case (draft + 2 critiques) | 3 | 669 |

draft prompt = 195 tokens; critique prompt = 237 tokens.

## The honest reading
The verdict is identical across all three (equivalence gate), so Reflexion buys **zero**
on the decision; its cost is the extra critique call(s). Whether that is justified is a
**quality** question (does the critique catch unfaithful drafts / justify abstention?),
measured by the online suite and the advisory layer, not by tokens alone.
