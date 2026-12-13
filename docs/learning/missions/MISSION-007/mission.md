# MISSION-007: data-source integrations - a financial factor + ready-to-wire live adapters

- **Mode:** Guide (a new verdict-affecting factor in a high-risk domain + external data sources; the
  owner asked to add data sources that actually change the verdict, plus KB automation).
- **Objective:** add a **financial** dimension to the verdict from filed annual accounts (INPI/RNE),
  staying inside the project's rule (deterministic, grounded, verifiable - no model-scored credit), and
  prepare the remaining live adapters (sanctions, INPI) that the shared-infra does not yet host.

## What was built
- **Financial factor (AD19)** - the headline, fully offline-validated:
  - `domain/models.py`: `FactorKey.financial_health` + a `Financials` model (equity, net result,
    turnover, fiscal year).
  - `domain/rules.py`: `REQUIRED` made an explicit 6-key set so the new factor is **additive, not
    required** (a firm that files no accounts is not forced to ABSTAIN); `classify_outcome` maps
    **negative equity -> blocking**, which flows through the existing hard-flag path to NO_GO.
  - `application/ports.py` `FinancialsPort` + `application/engine.py` `_financial_factor` (derives a
    grounded `financial_health` factor when accounts exist; threaded through `DeterministicAssessor`
    and the Reflexion graph so the equivalence gate holds, and through the autonomous shadow).
  - `infrastructure/fixtures.py` `FixtureFinancials` + two fixture firms: OMEGA SARL (negative
    equity -> NO_GO) and SIGMA SAS (healthy -> GO); `evals/scenarios.yaml` gains both cases.
  - `infrastructure/financials_http.py` `HttpFinancials` - the live INPI/RNE adapter, **fail-safe**
    (returns None without creds; never fabricates a number); online/opt-in.
- **KB automation (AD18 follow-up)** - an asset check `chunks_cite_known_sources` and an R2 sensor
  `r2_guidelines_sensor` (see [MISSION-006](../MISSION-006/mission.md) and `pipelines/README.md`).

## Acceptance (met)
- Offline gate green: `ruff` + `mypy` (strict, 31 pkg files) + `pytest` (78 passed). The eval gate now
  includes the negative-equity NO_GO and healthy-GO scenarios at accuracy 1.0.
- `tests/test_financials.py`: negative equity -> NO_GO (financial_health hard flag, cited to the
  filing); healthy equity -> GO with a cited factor; a firm with no accounts -> unchanged (no factor,
  no ABSTAIN); the fixture returns None when no accounts are filed.
- Verdict change validated via the app offline path: OMEGA -> NO_GO, SIGMA -> GO, ACME -> GO unchanged.

## Live financials - now wired (Recherche d'entreprises)
The live financial signal is **Recherche d'entreprises** (`financials_recherche.py`), the open API #5
already calls: its `finances` block gives resultat net + CA (no key, no block). A **net loss ->
concern** (a softer signal than the equity hard flag). Live-validated: OVH FY2025 returns real CA +
resultat net; the factor derives end-to-end. `KAPPA SAS` (fixture) exercises the net-loss concern
offline, and a new eval scenario pins that a net loss does NOT block the verdict.

## What is NOT done, and why (honest)
- **Live INPI financials (real equity -> hard flag):** `scripts/inpi_login.py` logs in to the RNE SSO
  and stores a token (works with a browser UA). But the data endpoint returns 403
  `Vous n'avez pas les droits` - a basic data.inpi.fr account can authenticate but lacks **RNE API data
  rights** (INPI grants those on request/validation). `HttpFinancials` is built + fail-safe, ready once
  the rights are granted. Pappers (free key exposes equity) is the other option, but its accounts need
  a paid tier.
- **Live sanctions (#1 yente):** `#1` is `01-underwriting-data-tools` and exposes no running
  `screen_entity` service; `StubScreening` stays the safe default (no screen -> ABSTAIN). The
  `ScreeningPort` seam is ready; wiring waits on that service.

## What this teaches
How to extend a high-risk deterministic verdict with a new data dimension **without** crossing into
model-scored creditworthiness: pick a factor that is verifiable and legally grounded (negative equity),
make it additive (absence never fabricates or forces a verdict), keep the live adapter fail-safe, and
prove the verdict change on fixtures. See AD19 and
[deterministic-grounding-and-abstention](../../concepts/deterministic-grounding-and-abstention.md).

## Practice next
Obtain an INPI RNE token, confirm the account JSON mapping in `HttpFinancials`, and add an online test.
Then, when #1 exposes `screen_entity`, wire `HttpScreening` onto it (same `ScreeningPort`).
