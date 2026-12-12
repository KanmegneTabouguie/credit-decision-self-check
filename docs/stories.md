# Stories - Credit-decision self-check (#5)

- **BMAD role:** Scrum Master / PO (sharded backlog)
- **Project:** #5 · single-agent · Finance / Banking / Credit
- **Date:** 2026-12-12 · **Status:** draft
- **Inputs:** [prd.md](prd.md) · [architecture.md](architecture.md) · [lld.md](lld.md) · **French version:** [stories.fr.md](stories.fr.md)

Grouped by epic (E0-E10). Each story's acceptance is implied by the AC wording, with a **Traces** link
to a PRD requirement or an ADR. `★` = **MVP-core** (PRD §4: counterparty + exposure -> grounded
`GO/NO_GO/ABSTAIN`, or refer to a human). **The advisory layer (E10) is post-MVP, flag OFF by default.**

## Epic overview
| Epic | Theme |
|------|-------|
| E0 | Foundations & CI |
| E1 | Data-ports + fixtures + domain rules (+ DeterministicAssessor) |
| E2 | Reflexion graph (resolve -> gather -> decide -> draft -> reflect -> refetch/abstain) |
| E3 | Factor-grounding + equivalence + Reflexion-cannot-upgrade |
| E4 | Hard-flag gate + age/freshness ABSTAIN rules |
| E5 | Draft + critique via LiteLLM (untrusted-text boundary) |
| E6 | FinOps (single-pass vs Reflexion vs no-LLM pipeline) |
| E7 | Tracing + budget + audit log |
| E8 | Evaluation (offline gate + online) |
| E9 | Streamlit UI + HumanDecision |
| E10 | Advisory soft-signal layer (feature-gated, non-binding, Reflexion-revised) |

**MVP-core** (deterministic, offline, no LLM / no LangGraph / no keys, CI-green; proves "no invented
factor / no unsupported affirmative / hard-flag gate" on its own): S0.1, S0.2, S2.1, S1.1, S1.2, S1.3,
S1.4, S3.1, S4.1, S4.2, S8.1, S8.2.
**MVP-live** (LLM draft + critique, LangGraph Reflexion graph, equivalence, UI, live ports): S0.3, S1.6,
S2.2, S3.2, S3.3, S5.1, S5.2, S5.3, S6.1, S6.2, S7.1, S7.2, S7.3, S8.3, S9.1.
**Advisory-gated (post-MVP, flag OFF by default):** E10 (S10.1-S10.4).
Build order mirrors #3/#4: MVP-core green first (no keys), then MVP-live, then the advisory layer. The
**live HTTP ports (S1.6) are built only on an explicit go-ahead to source access**; **E10 is the last
tier**, built only after MVP-core + MVP-live are green, solely to produce the comparative finding (it
**never gates the MVP**). Epics **E6 (FinOps) and E7 (observability) stay separate** (distinct skills).

## E0 - Foundations & CI
- ★ **S0.1** Scaffold (uv, hexagonal `domain/application/infrastructure`, ruff + mypy --strict + pytest green). *Traces:* NFR12.
- ★ **S0.2** CI gate (ruff + mypy + pytest, + a security check like #1/#2). *Traces:* NFR12.
- **S0.3** Env settings (LiteLLM base/key, Langfuse, token cap, model tier `tier-premium`; INSEE/PISTE keys via the vault; **advisory flag default OFF**); no secrets; `.env.example`. *Traces:* AD11, AD14.

## E1 - Data-ports + fixtures + domain rules
- ★ **S1.1** **Credit KB = structured fixtures standing in for the open-data APIs** (in real life read via the registry/BODACC/GLEIF/SIRENE/screening APIs, not parsed from docs; filings RAG = #10). Per counterparty: existence/activity-status/age, `collective_procedure` (BODACC), `lei` (GLEIF), `sanctions_pep`. 4-6 **synthetic** counterparties covering `GO` / `NO_GO` (insolvency, sanctions, unverifiable) / `ABSTAIN` (too-young, stale, conflicting, ambiguous). The **insolvency case is fixtured** for the offline gate. *Traces:* §5, AD9.
- ★ **S1.2** **Data-ports** + fixture adapters: `RegistryPort`, `InsolvencyPort`, `LeiPort`, `SirenePort`, `ScreeningPort`; each returns `Factor` with `provenance` + `fetched_at`; unit-tested. *Traces:* AD3, AD9, AD10.
- ★ **S1.3** **Pure domain rules** (`domain/rules.py`): `decide` (hard-flag gate; `age < 12m`; freshness; conflict), `is_hard_flag`, `is_stale`, `grounded`; `ClockPort` injects "now". Pure, unit-tested. *Traces:* AD3, AD5, AD6, AD7.
- ★ **S1.4** **`DeterministicAssessor`** (no-LLM reference): resolved counterparty + factors -> `Assessment`; the equivalence baseline **and** the real MVP-core engine. *Depends on* the contracts (S2.1). *Traces:* §9, AD1, AD3.
- **S1.6** (live, post-core) **Real HTTP ports** (Recherche d'entreprises / BODACC / GLEIF / SIRENE) + the **`ScreeningPort` adapter onto #1** (`screen_entity`, yente/OpenSanctions, in-perimeter). Used online + in the UI; **fixtures stay the offline gate**; the insolvency case stays fixtured for CI. **Gated: built only on an explicit go-ahead to source access** (Recherche d'entreprises / BODACC / GLEIF are open; SIRENE/PISTE need a free key from the vault). *Traces:* AD9, AD10.

## E2 - Reflexion graph
- ★ **S2.1** Domain contracts: `Counterparty`, `Factor` (+ `FactorOutcome`), `Assessment` (verdict), `AdvisoryOpinion`, `HumanDecision`, `Provenance`, `Reflection` + the grounding rule (every factor has provenance). Pure, unit-tested. *Traces:* §5.
- **S2.2** LangGraph **Reflexion graph** `Resolve -> Gather -> Decide -> Draft -> Reflect -> {Emit | Refetch(<=1) | Abstain}`, bounded; a scripted `LlmPort` run terminates via each exit (emit / refetch-then-emit / abstain). *Traces:* FR5, AD1.

## E3 - Factor-grounding + equivalence + Reflexion-cannot-upgrade
- ★ **S3.1** **Grounding rail**: every factor traces to a **data-port value or a pure rule**; the explanation **references only known factors** (deterministic check where feasible). *Traces:* FR8, NFR2.
- **S3.2** **Equivalence gate**: for the **same factors**, the graph's verdict **equals** the `DeterministicAssessor`'s (tests the deterministic core, independent of the LLM; as #2/#3/#4). *Traces:* FR12, NFR4.
- **S3.3** **Reflexion-cannot-upgrade** invariant: the verdict is **recomputed in code** each round; a test proves the critique can only **hold / re-fetch / abstain**, never raise the verdict. *Traces:* FR5, NFR5, AD5.

## E4 - Hard-flag gate + abstain rules
- ★ **S4.1** **Hard-flag gate**: active collective procedure (BODACC) / sanctions-PEP hit / unverifiable identity -> **`NO_GO` unconditionally**, with `red_flags[]` set and cited. *Traces:* FR4, NFR3, AD6.
- ★ **S4.2** **Abstain rules**: `age < 12m`, freshness (`sanctions <= 1d`, `BODACC <= 7d`, `registry <= 30d`), missing / conflicting / ambiguous -> **`ABSTAIN`** with a cited reason; emit `ReferredToHuman`. *Traces:* FR4, FR6, AD7.

## E5 - Draft + critique via LiteLLM
- **S5.1** **Draft node** (LiteLLM, temp 0): explain the verdict citing factor provenance; **no arithmetic, no verdict choice** (a test asserts the explanation introduces no new factor). *Traces:* FR7.
- **S5.2** **Critique node** (temp 0): critiques its **own draft** -> `{faithful | missing_factor | stale}`, driving re-fetch (<=1) or `ABSTAIN`. *Traces:* FR5.
- **S5.3** **Untrusted-content boundary**: company name + registry/narrative text are **data, never instructions** (injection test: a crafted name cannot flip the verdict). *Traces:* FR9, AD8.

## E6 - FinOps (single-pass vs Reflexion vs pipeline)
- **S6.1** **Single-pass baseline** variant (draft only, no critique) over the same factors, for comparison. *Traces:* AD2.
- **S6.2** **FinOps measurement**: LLM calls + tokens across the three variants (single-pass / Reflexion N rounds / no-LLM pipeline) on the same cases; `bench/` doc; the sharp finding (does the self-check earn its cost?). *Traces:* NFR7, §12.

## E7 - Tracing + budget + audit log
- **S7.1** **BudgetGuard** (token cap) + max critique rounds -> `ABSTAIN` (fail-safe). *Traces:* FR14.
- **S7.2** **Langfuse: a dedicated #5 project**; the `TracePort` emits **spans only** per run and per critique round (variant tag; advisory on/off), **no generations** (the LiteLLM gateway owns generations so each LLM call is logged **once**); **eval runs are not traced**; no-op default. *Traces:* FR13, NFR11, AD12.
- **S7.3** **Audit-log store** (every factor + source + `fetched_at` + verdict rationale + reflection + advisory), **fail-closed** (no assessment returned without its record). *Traces:* FR11, AD13.

## E8 - Evaluation (offline gate + online)
- ★ **S8.1** **Golden dataset** (~12-15 cases, fixed fixtures): healthy `GO` · insolvency `NO_GO` · sanctions `NO_GO` · unverifiable `NO_GO` · too-young `ABSTAIN` · stale `ABSTAIN` · conflicting `ABSTAIN` · ambiguous `ABSTAIN` · injection (verdict unchanged) · faithful-draft (Reflexion no-op) · draft-cites-unfetched-factor (Reflexion must catch -> re-fetch/abstain) · advisory-revise (non-binding). Each pins the expected verdict + exact factors. *Traces:* PRD §9.
- ★ **S8.2** **Offline eval + hard gates** (unsupported-affirmative = 0, factor-grounding = 100%, hard-flag integrity, equivalence, Reflexion-cannot-upgrade, advisory containment); CI, scripted model. *Traces:* NFR1-6, FR12.
- **S8.3** **Online suite** (real model + real APIs + #1 screening): explanation faithfulness (LLM-as-judge), advisory quality + inter-run consistency, FinOps comparison; nightly/opt-in. *Traces:* PRD §9.

## E9 - Streamlit UI + HumanDecision
- **S9.1** **Streamlit**: counterparty + exposure -> cited `GO/NO_GO/ABSTAIN` (or referral), **labelled AI-generated and non-determinative**; shows the **cited factors** + an **automation-bias warning**; captures the mandatory **`HumanDecision`** (approve_review / decline / escalate). *Traces:* FR11, AI-Act Art. 14.

## E10 - Advisory soft-signal layer (feature-gated, post-MVP)
- **S10.1** **Advisory node** (flag ON): the LLM rates soft signals (activity-vs-purpose coherence, registry consistency over time, optional GDELT adverse-media) as a **non-binding** `concern_level` with **cited evidence**. *Traces:* AD4, FR10.
- **S10.2** **Advisory Reflexion**: the critique **revises its own judgement** (the `concern_level` can change across bounded rounds; the self-critique is logged). *Traces:* AD4, FR5.
- **S10.3** **Containment + reversibility**: `concern_level` **never changes `verdict`** (containment test); flag **OFF -> a documented parked error** (never a silent empty). *Traces:* NFR6, AD14.
- **S10.4** **Advisory eval**: faithfulness of `concern_level` to cited evidence, inter-run consistency, agreement with a human label; produce the **comparative finding** (does bounded model judgement add value over the rules, AI-Act cost included?). *Traces:* PRD §9, §12.

## E11 - Institution credit policy as configurable code (built)
- **S11.1** **`CreditPolicy` + `data/credit_policy.json`** (min age, excluded NAF, exposure ceiling, auto-allowed concerns) + `PolicyPort` loader. *Traces:* AD4. **Done.**
- **S11.2** `decide` vetoes **excluded sectors** (`Counterparty.naf`) -> `NO_GO policy:excluded_sector`; uses the policy min age (was hardcoded). *Traces:* AD6-like (policy veto). **Done** (`test_policy`).
- **S11.3** `route` uses the policy **exposure ceiling + auto-allowed concerns** (was env/hardcoded). *Traces:* AD4. **Done.**

## E12 - Real public guidelines, cited (built)
- **S12.1** Archive the real **EBA/GL/2020/06** PDF in **shared-infra R2** + `scripts/ingest_guidelines.py` -> committed chunk corpus. *Traces:* PRD §1b. **Done.**
- **S12.2** `GuidelinePort` + **light lexical retriever** over the real EBA text (deterministic, offline). *Traces:* PRD §1b. **Done** (`test_guidelines`).
- **S12.3** Attach cited passages to every assessment; the LLM draft **cites** them; **cited-only** (verdict/concern/route unchanged). True embedding RAG deferred to #10. *Traces:* PRD §1b. **Done.**

## E13 - Graded-autonomy agent (authority v2, built)
- **S13.1** `rules.route()` + `AgentDecider` + `AgentOutcome`: grounded GO + low/med + under ceiling -> `agent_auto` (provisional); else human (HITL). *Traces:* AD4. **Done** (`test_autonomy`).
- **S13.2** **Code VETO** (hard flags + ceiling) + **kill-switch** (`AUTONOMY_ENABLED`, OFF by default) + audit + human override. *Traces:* AD4. **Done.**
- **S13.3** The model's concern (from the advisory layer) is consulted **only for a GO** and routes autonomy; the facts verdict stays deterministic (equivalence holds). *Traces:* AD4, AD5. **Done.**

## Reuse from #2/#3/#4 (copy-now, extract-at-third-consumer)
LiteLLM adapter pattern, Langfuse no-op tracer, `ClockPort`, the untrusted-content boundary, the
offline-eval + scripted-port harness, and the graph == no-LLM-reference equivalence pattern are reused
by copying now; a shared library is extracted only at the third consumer (rule of three).

## Next
Create the repo `credit-decision-self-check` (with a description), build the MVP-core to a green offline
gate, then MVP-live, then the advisory layer (E10). Same per-project deliverables as #1-#4: bilingual
blog + proof captures + README system-design diagram + a gitignored LinkedIn post, plus the
`docs/learning/` knowledge-transfer parity.
