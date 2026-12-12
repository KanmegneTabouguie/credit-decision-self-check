# MISSION-003: live open-data ports + policy-as-config veto + EBA guidelines + two-homes eval

- **Mode:** Guide (real external services - Recherche d'entreprises / BODACC / GLEIF - and a real
  institution's credit policy; the owner authorized hitting the live open APIs and shaping a policy).
- **Objective:** replace the fixtures with live open-data adapters (keeping fixtures as the offline
  gate), make the institution's hard policy a configurable code veto, ground the agent in real EBA
  guideline text, and split evaluation into its two homes.

## Acceptance (met, with live parts opt-in)
- Offline gate unchanged and green: `tests/test_eval.py` (verdict + autonomy routing).
- Policy as config: `tests/test_policy.py` (excluded sector -> NO_GO, configurable min age, loads from
  `data/credit_policy.json`); live-validated this session (CASINO CO -> NO_GO reason
  `policy:excluded_sector`).
- Guidelines cited-only: `tests/test_guidelines.py` (verdict unchanged; snippets come from the real
  committed EBA chunks; `source.startswith("EBA")`); live assessments cited 2 EBA snippets without
  changing the verdict.
- Two-homes eval: concern scoring math offline (`tests/test_concern.py`); the Langfuse run is opt-in
  (`uv run --extra trace python -m evals.concern`).
- Live smoke: `tests/test_live.py` (`-m online`) resolves a real SIREN, confirms BODACC status, and
  returns a GLEIF LEI [verified-by-owner online; not part of CI].

## What was built
- `infrastructure/registry_http.py` (`HttpRegistry` on Recherche d'entreprises; status/age/NAF;
  unreachable -> unresolved -> ABSTAIN), `gleif_http.py` (`lookup_lei`), `bodacc_http.py`
  (`HttpInsolvency`; API error -> stale factor -> ABSTAIN), `httpclient.py` (certifi SSL context).
- `infrastructure/screening.py` (`StubScreening`: no screen -> stale -> ABSTAIN; the live #1 adapter
  slots in via the same `ScreeningPort`).
- `infrastructure/policy.py` (`load_credit_policy`), `data/credit_policy.json`.
- `scripts/ingest_guidelines.py` (EBA PDF in R2 -> committed JSON chunks),
  `data/guidelines/eba-gl-2020-06.chunks.json`, `infrastructure/guidelines.py`
  (`FileGuidelineRetriever`, lexical top-k, cited-only).
- `docs/evaluation.md`, `evals/concern.py` (`run_concern_eval` offline + `sync_and_run_langfuse`),
  `evals/concern_dataset.yaml`; `app.py::_build_ports` selects live ports when `CREDIT_LIVE` is set.

## What this teaches
Live grounding while the fixtures stay the gate (AD9); the clean separation of a hard code veto
(policy) from cited reference text (EBA guidelines); and the two-homes evaluation convention. See
[credit-policy-and-guidelines](../../concepts/credit-policy-and-guidelines.md),
[evaluation-two-homes](../../concepts/evaluation-two-homes.md),
[deterministic-grounding-and-abstention](../../concepts/deterministic-grounding-and-abstention.md).

## Deliverables
Decisions: AD9, AD10, AD6/AD7 (policy), AD8/AD12 (eval). Concepts as above.

## Practice next
Wire the live sanctions `ScreeningPort` onto #1 `screen_entity` so a live GO can clear; confirm the
stub's abstain-on-no-screen stays the fail-safe. Then run the Langfuse concern experiment and inspect
a per-item trace.
