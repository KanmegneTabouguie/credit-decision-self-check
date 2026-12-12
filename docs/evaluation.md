# Evaluation: two homes, by layer

This project evaluates in **two homes**, chosen by *what* is measured. It is not either/or.

## 1. Deterministic golden -> GitHub (in-repo + CI)
Anything with an **exact, verifiable ground truth** lives as versioned YAML + a pytest gate that
**blocks the build on regression**. Offline, free, 100% reproducible.

| Golden | File | Gate |
|--------|------|------|
| Verdict (`GO/NO_GO/ABSTAIN`), grounding, hard flags, policy veto | `evals/scenarios.yaml` | `tests/test_eval.py::test_offline_gate` |
| Autonomy routing (`agent_auto` vs `human_approval`), fixed concern | `evals/autonomy.yaml` | `tests/test_eval.py::test_autonomy_routing_gate` |

Rule: **exact + verifiable -> GitHub hard gate.** The verdict, the policy exclusions, who acts alone
vs who escalates, and the equivalence to the no-LLM reference are all kept here, in hard CI gates.

## 2. Model-quality eval -> Langfuse Datasets + Evaluations
Anything **soft / subjective** (is this `concern` justified? is the explanation faithful? is the right
EBA guideline cited?) lives as a Langfuse **dataset run**, scored by **LLM-as-judge + human
annotation**, compared **run-vs-run**, each item linked to its **trace** (the real prompt/generation).

- Source of truth stays **versioned YAML in Git** (`evals/concern_dataset.yaml`), **synced to Langfuse
  by script** (`evals/concern.py`), so Git remains the master and Langfuse is only the run engine +
  annotation/comparison UI, never a second diverging truth.
- Runs in the **dedicated #5 Langfuse project** (own keys), **opt-in / nightly** (not per-commit): the
  free Hobby plan has a shared 50k-unit/month quota.
- The scoring math (`concern_agreement`, agreement vs the human label) is a **pure function tested
  offline** (`tests/test_concern.py`); only the Langfuse sync/run needs the account + network.

Rule: **soft judgement -> Langfuse (human + judge over traces).**

## Why the split
A golden dataset only guards what has a correct answer. The model's *judgement quality* needs a
different instrument (a human + a judge, over the real traces). Conflating them either makes CI flaky
or leaves quality unmeasured. So: the decision and the autonomy routing are **hard-gated in GitHub**;
the bounded model judgement (the `concern` that routes autonomy, and the explanation/citation quality)
is **measured in Langfuse** — which is exactly where the honest finding lives: *does the bounded model
judgement add value over the deterministic rules, once the AI-Act cost is counted?*

## How to run
```bash
# deterministic golden (free, offline, every push)
uv run pytest -q                       # includes test_offline_gate + test_autonomy_routing_gate

# model-quality concern eval (opt-in, needs LiteLLM + the #5 Langfuse keys in .env, + the trace extra)
uv run --extra trace python -m evals.concern   # syncs the dataset to Langfuse #5 + logs a dataset run
```

## Best practices (aligned with the Langfuse golden-dataset guide)
Source: https://langfuse.com/resources/engineering/golden-dataset-evaluation

- **Golden = curated AND trusted:** a domain expert confirms the expected output. Unreviewed items
  produce scores teams ignore; trusted items block or promote releases.
- **One dataset per behaviour** (not mixed): here `scenarios` (verdict), `autonomy` (routing),
  `concern_dataset` (model judgement) are kept separate, on purpose.
- **Right-size by purpose:** ~10 for exploration, **100-1000 for CI regression**. Our current sets
  (verdict 11, autonomy 8, concern 6) are **seeds** - grow them toward real regression coverage; a
  dataset of easy cases "scores 95% forever and tells you nothing" (the #2 lesson), so we deliberately
  include failure modes (excluded sector, stale, ambiguous, injection, too-young, insolvency).
- **Build from production once live:** route production negatives (a wrong auto-action, an analyst
  override, a thumbs-down) into the dataset while fresh, with a corrected label.
- **Maintain as an append-mostly log:** dedupe on intake (keep the hardest variant), **retire by
  archiving** (not deleting), add **date metadata** for staleness + a quarterly review, and watch for
  **drift** (when experiment scores diverge from production feedback).
- **Evaluators:** reference-based where there is ground truth (our label agreement); add reference-free
  checks too (a guideline is cited, the non-determinative disclaimer is present).
- **Spot-check the judge:** confirm the LLM-judge/human verdict matches real quality on a few rows
  before trusting the aggregate. Pin dataset versions when comparing runs across days.
- **CI option:** Langfuse ships `langfuse/experiment-action` to run dataset experiments on a PR and
  fail on a regression threshold. We keep model-quality runs **nightly/opt-in** instead (free-tier
  quota), and reserve the per-push CI gate for the **deterministic** golden (home 1).

This two-homes convention is cross-project (see the roadmap/memory); #5 is the reference implementation.
