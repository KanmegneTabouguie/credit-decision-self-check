# Evaluation in two homes (golden gate vs Langfuse model-quality)

The convention (also in memory, and in `docs/evaluation.md`): evaluate in **two homes**, chosen by
*what* is measured. #5 is the reference implementation; it extends to other roadmap projects.

## Home 1 - deterministic golden -> GitHub/CI, a HARD GATE

Anything with an exact, verifiable ground truth is versioned YAML + a pytest gate that blocks the
build on regression. Offline, free, reproducible. Three golden sets, kept separate on purpose:

| Golden | File | Count | Gate |
|--------|------|-------|------|
| Verdict + grounding + hard flags + policy veto | `evals/scenarios.yaml` | 11 | `tests/test_eval.py::test_offline_gate` |
| Autonomy routing (agent_auto vs human) | `evals/autonomy.yaml` | 8 | `tests/test_eval.py::test_autonomy_routing_gate` |
| Concern labels (model judgement) | `evals/concern_dataset.yaml` | 6 | scoring math in `tests/test_concern.py` |

The verdict gate asserts `verdict_accuracy == 1.0`, `grounding_rate == 1.0`,
`unsupported_affirmative == 0`, `hard_flag_integrity is True` (`evals/config.py::run_eval`). The
routing gate asserts `route_accuracy == 1.0` over a scripted-concern path, so the full
query -> policy verdict -> route is deterministic. 25 cases total (11 + 8 + 6). The CI workflow
(`.github/workflows/ci.yml`) runs ruff + mypy + `pytest -q` with no live/trace extras, so the gate is
network-free.

## Home 2 - model-quality -> Langfuse Datasets + Evaluations

Soft/subjective questions (is this `concern` justified? is the explanation faithful? is the right EBA
guideline cited?) go to a Langfuse dataset run, scored by LLM-judge + human annotation, each item
linked to its trace. The concern dataset (`evals/concern_dataset.yaml`) is the human-labelled source.

The split that keeps CI honest: the *scoring math* is a pure function tested offline
(`evals/scorers.py::concern_agreement`, exercised by `tests/test_concern.py`), while only the
*Langfuse sync + run* needs the account and network (`evals/concern.py::sync_and_run_langfuse`,
invoked by `uv run --extra trace python -m evals.concern`). The dataset upsert uses a stable item `id`
so re-runs do not duplicate items (Langfuse enforces ids unique **per project across datasets**, so a
dataset is cleaned by deleting orphan items, not by renaming). Live-validated: the `concern-baseline`
experiment ran on the dedicated #5 project over the clean 6-item dataset.

A second home-2 eval covers the **RAG retrieval quality** (does the right guideline come back?):
`evals/retrieval.yaml` maps targeted queries to the expected guideline, `evals/retrieval.py` runs
top-k against pgvector and computes **Recall@K** (`scorers.retrieval_hit_at_k` is the pure, offline
scorer). Live-validated: **Recall@3 = 1.00** over 7 queries across the seven documents.

## The single source of truth is Git

Versioned YAML is master; Langfuse is only the run engine + annotation/comparison UI, never a second
diverging truth. This is the same rule as the prompt registry (see
[prompt-management](prompt-management.md)): Git holds identity, Langfuse mirrors it.

## Why the split (the honest reason)

A golden dataset only guards what has a correct answer. Judgement quality needs a human + a judge over
real traces. Conflating them either makes CI flaky or leaves quality unmeasured. So the decision and
the autonomy routing are hard-gated in GitHub; the bounded model judgement is measured in Langfuse -
which is exactly where the honest finding lives: *does the bounded model judgement add value over the
deterministic rules once the AI-Act cost is counted?* The current sets are small seeds (11/8/6); the
evaluation doc is explicit that they must grow toward 100-1000 for real regression coverage, and that
easy datasets "score 95% forever and tell you nothing" (the #2 lesson).

## Where to look
`docs/evaluation.md`, `evals/config.py` (`run_eval`, `run_autonomy_eval`), `evals/concern.py`,
`evals/scorers.py`, `evals/{scenarios,autonomy,concern_dataset}.yaml`, `tests/test_eval.py`,
`tests/test_concern.py`, `.github/workflows/ci.yml`. Decisions: AD8 (eval), AD12 (Langfuse).
Cross-project: #2 golden-dataset lesson.
