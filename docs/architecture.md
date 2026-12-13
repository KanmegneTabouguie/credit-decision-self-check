# Architecture: Credit-decision self-check (#5)

- **BMAD role:** Architect (HLD + key decisions). Low-level design in [lld.md](lld.md).
- **Project:** #5 · single-agent · Finance / Banking / Credit · builds on #2 (grounding, untrusted
  text), #3 (abstention, equivalence) and #4 (deterministic rails, agent discipline)
- **Date:** 2026-12-12 · **Status:** draft (for review)
- **Inputs:** [prd.md](prd.md) · [project-brief.md](project-brief.md) · **French version:** [architecture.fr.md](architecture.fr.md)

## 1. Context

```mermaid
flowchart LR
  U["Credit analyst<br/>Streamlit UI"] -->|"counterparty (SIREN/name) + exposure"| A(("Credit self-check<br/>Reflexion, LangGraph"))
  A -->|"resolve / factors (data ports)"| R["Recherche d'entreprises<br/>SIRENE · GLEIF · BODACC"]
  A -->|"screen_entity (sanctions/PEP)"| Y["#1 MCP / yente<br/>OpenSanctions, in-perimeter"]
  A -->|"draft + self-critique (+ advisory judgement)"| L["LiteLLM gateway<br/>Claude tiers, EU"]
  A -->|"spans, tokens, critique rounds"| T["Langfuse"]
  A -->|"factor + source + rationale"| D["Audit log<br/>(traceability, AI-Act Art.12)"]
  A -->|"GO / NO-GO / ABSTAIN (cited) OR refer"| U
  U -->|"HumanDecision (approve_review / decline / escalate)"| A
  A -.->|"advisory layer (feature-gated, non-binding)"| X[("GDELT adverse media<br/>optional, online")]
```
The verdict path (registry + BODACC + GLEIF + sanctions) is **core**; the advisory soft-signal layer
(and GDELT) is **feature-gated and non-binding**.

## 2. Architectural drivers (from the PRD)

| Driver | Consequence |
|--------|-------------|
| No unsupported / hallucinated credit verdict (safety, regulated) | **factors are data-port values or pure domain rules**, never LLM; the **verdict is code**; it **equals a no-LLM pipeline** |
| Hard red flags must never be bypassed | active collective procedure / sanctions-PEP hit / unverifiable identity **force `NO_GO` in code**, independent of the model |
| Reflexion must improve honesty, not invent authority | the self-critique runs on the **explanation**; a found gap triggers **re-fetch or `ABSTAIN`**; the verdict is **recomputed in code** each round so critique **can never upgrade** it |
| A bounded model judgement is allowed, but only as advice | the **advisory soft-signal layer** is **feature-gated, non-binding, reversible** (flag off -> documented parked error); it never changes the verdict |
| High-risk use case (AI Act Annex III) | **human oversight** (`GO` = eligible for review, a `HumanDecision` is mandatory), **traceability** (audit log), **transparency** (AI-generated, non-determinative), fail-safe `ABSTAIN` |
| LLM must earn its cost | Reflexion measured vs **single-pass** and a **no-LLM pipeline**; the sharp finding is whether the self-check / advisory judgement earn their cost |
| Untrusted text (company name, registry narrative) | observations boundary (reuse #2): text is data, never instructions |
| Observable + evaluable | Langfuse trace per run + per critique round; offline-deterministic eval gate + online |

## 3. Style: hexagonal (ports & adapters)
Core (domain + application) knows nothing about LangGraph/LiteLLM/HTTP/Streamlit. **Data-ports (I/O)
are separate from pure domain rules**: the rules are domain code the use-case calls, not "tools".
- **domain/ (pure):** `Counterparty`, `Factor` (+ `FactorOutcome`), `Assessment` (verdict),
  `AdvisoryOpinion`, `HumanDecision`, `Provenance`; the **decision rules** (hard-flag gate; age
  threshold; freshness threshold; `GO`/`NO_GO`/`ABSTAIN` mapping; grounding = every factor traces to a
  data-port value or a rule over them) as pure, testable functions.
- **application/:** **data-ports** (`RegistryPort`: resolve + status/age; `InsolvencyPort`: BODACC
  collective procedures; `LeiPort`: GLEIF; `SirenePort`; `ScreeningPort`: #1 `screen_entity`;
  `FinancialsPort`: INPI/RNE filed accounts; `GuidelinePort`: cited guideline retrieval) + infra
  ports (`LlmPort` draft/critique/advise, `ClockPort`, `TracePort`, `AuditPort`) + the `AssessCredit`
  use-case (resolve -> gather -> **decide (code)** -> draft -> **reflexion loop** -> [advisory] -> emit)
  + a **no-LLM `DeterministicAssessor`** reference for the equivalence test.
- **infrastructure/:** LangGraph **Reflexion graph**; LiteLLM adapter (draft + critique + advise,
  temp 0); **fixture ports** (the offline gate) and **live HTTP adapters** (Recherche d'entreprises /
  BODACC / GLEIF / SIRENE; INPI/RNE filed accounts, fail-safe); a `ScreeningPort` adapter onto #1; the
  **guideline RAG** adapter (LangChain PGVector over pgvector, behind `GuidelinePort`, AD17); Langfuse
  tracer; an **audit-log store**. The KB corpus is built out-of-band by a **Dagster ingestion pipeline**
  (`pipelines/`, AD18) - see 3b.

## 3b. Knowledge base (RAG) + ingestion pipeline

Two separate flows. The **ingestion pipeline** (offline, out-of-band) builds the corpus; the **agent**
reads it at assessment time, cited-only. The full catalogue of documents and their use is in
[knowledge-base.md](knowledge-base.md) ([fr](knowledge-base.fr.md)).

```mermaid
flowchart LR
  subgraph Ingest["Ingestion - Dagster pipeline (pipelines/, AD18)"]
    R2[(R2: guideline PDFs)] --> SP[source_pdf]
    SP --> DC[document_chunks<br/>parse / clean / chunk / filter / id]
    DC --> PI[pgvector_index<br/>per-doc refresh + embed + upsert]
    GW1[LiteLLM gateway: embed] --> PI
    PI --> PG[(pgvector<br/>cdsc / eba_guidelines)]
    CHK[asset check:<br/>chunks_cite_known_sources] -.-> PI
    SENS[R2 sensor:<br/>auto-refresh on change] -.-> SP
  end
  subgraph Agent["Assessment (runtime)"]
    Q[GUIDELINE_QUERY] --> RET[GuidelinePort:<br/>LangChain PGVector top-k]
    PG --> RET
    GW2[LiteLLM gateway: embed] --> RET
    RET --> AS[Assessment.guidelines<br/>cited only - never changes the verdict]
  end
```

- **Cited-only (the rail):** retrieved snippets are attached to the assessment and the draft cites them;
  they are never passed to `rules.decide`. Verdict is identical with or without them (AD17).
- **Offline/CI:** no `DATABASE_URL` -> `GuidelinePort` is absent -> nothing cited; the deterministic
  gate needs neither pgvector nor the gateway. Live retrieval is an opt-in `online` test.
- **Corpus:** seven EBA/EU/FR guideline documents (see [knowledge-base.md](knowledge-base.md)).
- **Maintenance:** add a document = PDF in R2 + a partition key in `pipelines/kb_ingest/documents.py`;
  the asset check gates provenance and the R2 sensor automates refresh.

## 4. The Reflexion graph (decide in code, critique the explanation)

Deterministic code **decides** the verdict from grounded factors; the LLM **drafts** the explanation,
then **critiques its own draft** over a **bounded** number of rounds; a found gap triggers a **re-fetch**
(which may move the verdict only **downward**, to `ABSTAIN`) or forces `ABSTAIN`. Safety is enforced by
**code rails around the graph**. The advisory layer is a separate, feature-gated sub-flow.

```mermaid
stateDiagram-v2
  [*] --> Resolve
  Resolve --> Abstain: counterparty unresolved / ambiguous
  Resolve --> Gather: resolved (SIREN, name, legal form)
  Gather --> Decide: factors gathered (registry, BODACC, GLEIF, sanctions) each with provenance
  Decide --> Draft: deterministic verdict GO / NO_GO / ABSTAIN
  Draft --> Reflect: LLM explanation (cites factor provenance)
  Reflect --> Emit: no gap (every stated factor is sourced; nothing missed)
  Reflect --> Refetch: a cited factor lacks a source OR a signal was missed (bounded rounds)
  Reflect --> Abstain: unresolvable gap or rounds / budget exhausted
  Refetch --> Gather: re-run the missing fetch
  Emit --> Advisory: advisory flag ON (non-binding)
  Emit --> AwaitHuman: advisory flag OFF (parked)
  Advisory --> AwaitHuman: attach non-binding concern (Reflexion-revised)
  AwaitHuman --> [*]: HumanDecision recorded
  Abstain --> AwaitHuman: ReferredToHuman (cited reason)
```

| Node | Responsibility | Port |
|------|----------------|------|
| **Resolve** (code) | resolve the counterparty (SIREN/name -> legal unit); unresolved/ambiguous -> `ABSTAIN` | `RegistryPort` + `SirenePort` |
| **Gather** (code) | fetch factors: existence/status/age (registry), **collective procedure** (BODACC), **LEI** (GLEIF), **sanctions/PEP** (`screen_entity`), **financial_health** from filed accounts (INPI/RNE, optional/additive); each factor carries `provenance` + `fetched-at`; also retrieves cited **guideline** snippets (RAG, 3b); "now" via `ClockPort` | `RegistryPort` + `InsolvencyPort` + `LeiPort` + `ScreeningPort` + `FinancialsPort` + `GuidelinePort` + `ClockPort` |
| **Decide** (code rail) | pure rules -> `GO`/`NO_GO`/`ABSTAIN`: **hard flags force `NO_GO`**; age `< 12m` / stale / conflicting -> `ABSTAIN`; else `GO` (eligible for review). The model does not decide | domain |
| **Draft** | the LLM **explains** the verdict, citing factor provenance; **no arithmetic, no verdict choice** | `LlmPort` |
| **Reflect** (bounded) | the LLM critiques its **own draft**: is every stated factor sourced, was a gathered signal ignored, is any fact stale? Gap -> **Refetch** or **Abstain**; never upgrade | `LlmPort` |
| **Refetch** (code) | re-run the specific missing fetch, then Decide + Draft again. **MVP: at most 1 re-fetch round** (bounded by rounds + token budget); a second unresolved gap -> `ABSTAIN` | the data-ports |
| **Advisory** (feature-gated) | flag ON: the LLM rates soft signals (activity-vs-purpose, registry consistency, optional adverse media) as a **non-binding** `concern_level` with cited evidence, then **Reflexion revises its own judgement**; flag OFF -> documented parked error | `LlmPort` (+ optional GDELT) |
| **AwaitHuman** | record the mandatory `HumanDecision`; the AI output is input, never a substitute | `AuditPort` |

**Rails (code, not the model):** factors are **data-port values or pure domain rules**; the **verdict
is recomputed in code** from the current factors every round (so the critique can only cause a
**downward** move to `ABSTAIN` via re-fetch, never an upgrade); the verdict **must equal the no-LLM
`DeterministicAssessor`** (equivalence, as #2/#3/#4); **hard red flags always gate**; the **advisory
layer is non-binding + feature-gated + reversible**; a token budget + max critique rounds bound the
loop (**MVP: at most 1 re-fetch round**; exceed -> `ABSTAIN`); every factor + source + rationale is
written to the **audit log** (the audit write is **fail-closed**: no assessment is returned without its
record, Art. 12).

## 5. Data contracts
- **Counterparty**: `{ siren, name, legal_form, age_days, status, lei? }`, each field with provenance.
- **Factor**: `{ key, value, outcome: neutral|concern|blocking, provenance, fetched_at }`. Keys:
  `existence`, `activity_status`, `age`, `collective_procedure`, `sanctions_pep`, `identity`.
- **Assessment**: `{ assessment_id, verdict: GO|NO_GO|ABSTAIN, counterparty, factors[], red_flags[],
  provenance[], explanation (no arithmetic), reason, reflection: {rounds, revised, notes[]} }`.
- **AdvisoryOpinion** (non-binding): `{ enabled, concern_level: low|medium|high, signals[]:
  {key, observation, cited_evidence, confidence}, reflection: {rounds, revised, self_critique[]},
  disclaimer }`. `enabled=false` -> a **documented parked error**, never a silent empty.
- **HumanDecision**: `{ assessment_id, decision: approve_review|decline|escalate, analyst, decided_at,
  note }`. Mandatory for any downstream use.
- **AuditRecord** (per run): every factor + source + `fetched_at`, the verdict rationale, the Reflexion
  rounds, and the advisory rationale (AI-Act Art. 12 traceability).

> *Scope note:* fixtures are the **offline deterministic gate**; the **real open-data APIs are the
> live ports** (used online + in the UI). The BODACC insolvency case is **fixtured** for the offline
> gate (API flakiness). RAG over filings (#10+) and DPO-tuned abstention (#16) remain out of scope.

## 6. Key decisions (ADR summary)

| # | Decision | Why |
|---|----------|-----|
| AD1 | **LangGraph** orchestration, justified by the **bounded Reflexion cycle** (draft -> critique -> re-fetch/revise, with carried critique state). **No durable checkpointer/HITL here** (unlike #4): `HumanDecision` is synchronous in the UI, so LangGraph is justified by the cycle, not by HITL | a genuine cyclic/stateful control need; the single-pass line is kept as a reference; YAGNI on the checkpointer |
| AD2 | **Reflexion** (draft, self-critique, revise) + **single-pass and no-LLM-pipeline baselines** + a FinOps comparison | the reasoning pattern for #5; honest FinOps (does the self-check earn its cost?) |
| AD3 | **Factors from data-ports or pure domain rules; the verdict is code; the LLM only drafts + critiques the explanation** | makes "no invented factor / no unsupported affirmative" **structural**; verified by equivalence |
| AD4 | **Authority boundary v2 = graded autonomy**: the deterministic verdict stays code, but the model's **concern (low/med/high) now ROUTES autonomy**. Agent **acts on its own** (provisional, reversible, audited) only on a grounded **GO + low/medium concern + exposure under the ceiling**; **high concern / over-ceiling / NO_GO / ABSTAIN -> human approval** (HITL). **Code keeps the VETO** (hard flags + exposure ceiling the agent can never override) + a **kill-switch** (autonomy OFF -> all human) + human **override** + full audit. (v1 was the non-binding advisory; v2 lets the concern bind the *routing*, never the *facts*.) | real bounded agency with demanding guardrails; the facts verdict still equals the no-LLM pipeline (equivalence); AI-Act oversight kept via HITL on high-risk cases + override + audit + ceiling |
| AD5 | **Reflexion-cannot-upgrade invariant**: the verdict is **recomputed in code** from factors each round; the critique may only trigger re-fetch or `ABSTAIN` | the self-check improves honesty, never manufactures a more confident verdict |
| AD6 | **Hard red flags gate in code**: active collective procedure (BODACC), sanctions/PEP hit, unverifiable identity -> `NO_GO`, unconditionally | the non-negotiable safety floor of a credit tool |
| AD7 | **Abstention / referral is first-class**; **age `< 12m`** and **freshness** (`sanctions <=1d`, `BODACC <=7d`, `registry <=30d`) are **deterministic** `ABSTAIN` rules | fail-safe on thin/stale evidence; conservative by design |
| AD8 | **Untrusted-content boundary** (reuse #2) | company name + registry/narrative text are data, never instructions |
| AD9 | **Real open-data integration** (Recherche d'entreprises / BODACC / GLEIF / SIRENE) as the **live ports**; **fixtures stay the offline gate**; the insolvency case is fixtured | real grounding like #2/#4; deterministic CI stays stable |
| AD10 | **Reuse #1 `screen_entity`** (yente + OpenSanctions, in-perimeter) for sanctions/PEP | the spine; no re-build; in-perimeter screening |
| AD11 | **LiteLLM gateway + temperature 0** (reuse #2/#3/#4) | routing, budget, EU, no keys in repo; reproducible draft + critique |
| AD12 | **Langfuse: a dedicated project for #5** (own keys + dashboard). The **app `TracePort` emits spans only** (resolve/gather/decide/draft/critique rounds; variant + advisory on/off tags); **generations are owned by the LiteLLM gateway** so **each LLM call is logged exactly once** (free 50k-unit/mo quota); target = per-key logging + `trace_id` propagation; **eval runs are not traced** | one project per product = real isolation; no double-counted units; attribute cost at the gateway |
| AD13 | **Audit-log store** (factor + source + fetched-at + rationale + reflection + advisory) | AI-Act Art. 12 traceability; the oversight record |
| AD14 | **Feature-gating + reversibility** for the advisory layer: flag OFF by default -> documented parked error | the roadmap's gating/reversibility rule; the decision layer never depends on advice |
| AD15 | **AI-Act high-risk control mapping** (oversight, transparency, non-determinative, accuracy, data governance) is a design input, not an afterthought | Annex III creditworthiness; see 8 |

| AD16 | **Optional fully-autonomous mode (authority v3), kill-switch OFF by default** (`AGENT_AUTONOMOUS`): a bounded tool-calling agent where the **model chooses the skills AND decides the verdict**. Compensating controls: a **sanctions/PEP legal floor** (a model GO on a hit -> NO_GO; a compliance control, not a credit judgement), the **deterministic engine in shadow** (divergence logged, never overrides), **bounded steps -> ABSTAIN**, full **audit** + HITL, prompt identity on each call | the user explicitly chose full autonomy; this is the defensible build of it (floor + shadow + audit + kill-switch); the equivalence gate becomes a **divergence monitor**, not a hard gate, in this mode |
| AD17 | **Guideline RAG on a real pgvector store, via LangChain, behind `GuidelinePort`** (supersedes the earlier committed-JSON + lexical top-k). EBA PDFs in R2 -> `PyPDFLoader` + `RecursiveCharacterTextSplitter` -> embeddings through the LiteLLM gateway -> `langchain-postgres` PGVector on the shared-infra Postgres (`vector` ext, ADR 0015 of IKIP). Embedding ingestion is **throttled/batched** (shared Azure embedding tier is rate-limited). Offline/CI: no `DATABASE_URL` -> guidelines disabled (cited-only, nothing cited); a live run is an opt-in `online` test | this is the one place LangChain earns its keep per the framework rubric (loaders/splitters/vector stores shine for RAG); kept an infrastructure detail behind the port so the core never imports LangChain; **cited-only**, so it never changes the verdict |
| AD18 | **KB ingestion is a Dagster asset pipeline** (`pipelines/kb_ingest/`), partitioned per document: `source_pdf` (R2 download) -> `document_chunks` (parse/clean/chunk/filter/dedupe/content-id; pure, unit-tested) -> `pgvector_index` (embed + upsert). A **project-local code location** (shared-infra runs no Dagster), consuming the shared data plane (R2, gateway, pgvector) via Dagster resources read from the same `.env`; shared-infra is not modified. Adding a KB document = a new partition key + its PDF in R2 | the owner wanted data-engineering discipline for the ingest (observable, retriable, partitioned, idempotent) rather than a one-off script; the pure processing stage is testable offline; `dagster dev` gives lineage/observability without new infra. A data-quality asset check (`chunks_cite_known_sources`) + an R2 sensor (auto-refresh on PDF change) gate and automate it |
| AD19 | **Financial factor from filed accounts** (`FinancialsPort`): an **optional, additive, grounded** factor with two strengths. **Negative equity** (capitaux propres negatifs) is a **hard flag -> NO_GO** (a legally-recognised distress signal; needs equity, available from INPI/RNE or Pappers). A **net loss** (resultat net negatif) is a softer **concern** (available live, no key, from Recherche d'entreprises `finances`). Healthy -> neutral; **absence files no factor** (NOT required -> no spurious ABSTAIN). Live source today is Recherche d'entreprises (`financials_recherche.py`, live-validated); the INPI adapter (`financials_http.py`, real equity) is built + fail-safe but **blocked on RNE API data rights** (`Vous n'avez pas les droits`), ready once granted | adds a **financial** dimension while staying inside the project's rule (deterministic, verifiable, grounded; no model-scored creditworthiness); signal strength matches data availability - equity is a veto, a bare net loss is only a concern |

Each becomes a short ADR file at implementation (as in #1-#4's `docs/adr/`), **code-verified** with
explicit feature-gating + reversibility (AD4/AD14) and the oversight/SoD controls (AD6/AD13/AD15).

## 7. Security / threat model (STRIDE-lite)
| Threat | Mitigation |
|--------|------------|
| **Prompt injection** via company name / registry narrative | observations boundary (AD8); verdict from deterministic rules |
| **Unsupported / hallucinated verdict** | factors from data-ports + verdict in code + equivalence (AD3); hard gate = 0 |
| **Missed hard flag** (insolvency / sanctions) | hard-flag gate (AD6); sources re-checked; fail-safe `ABSTAIN` on data gaps |
| **Reflexion rationalises** (critique upgrades a verdict) | verdict recomputed in code each round; critique -> re-fetch/abstain only (AD5) |
| **Advisory leaks into the decision** | non-binding by construction; containment check; feature-gated + reversible (AD4/AD14) |
| **Stale / tampered source** | freshness thresholds -> `ABSTAIN` (AD7); provenance + fetched-at logged; source integrity assumed (noted) |
| **Secret leakage** (INSEE/PISTE keys) | keys in the vault; never in repo; RGPD data minimisation |
| **Denial of wallet** | token budget + max critique rounds -> `ABSTAIN` |

## 8. AI Act & oversight
**High-risk (Annex III, creditworthiness).** Controls mapped to code: **human oversight** (Art. 14 -
`GO` = eligible for review; a `HumanDecision` is mandatory; the UI shows cited factors and warns on
automation bias); **traceability / record-keeping** (Art. 12 - the audit log, AD13); **transparency**
(Art. 13 - AI-generated + non-determinative label; advisory disclaimer); **accuracy / robustness**
(Art. 15 - grounding + equivalence + hard gates + untrusted-content + fail-safe `ABSTAIN`); **data
governance / RGPD** (Art. 10 - public company data only, minimised; secrets in the vault). The model
**never** gains decision authority: the verdict is code, Reflexion cannot upgrade, the advisory layer
is non-binding and reversible. Full conformity assessment / registration is out of scope for a
learning build; the design does not contradict it.

## 9. Testability & evaluation
- **Offline (deterministic, CI gate):** resolution + factor gathering over fixtures, the verdict rules,
  **hard-flag integrity**, number/factor-grounding, **equivalence to the `DeterministicAssessor`**, the
  **Reflexion-cannot-upgrade** invariant (critique can only hold/refetch/abstain), and **advisory
  containment** (verdict unchanged; flag-off -> parked error) via a **scripted `LlmPort`** + fixed
  fixtures + an in-memory audit store. BODACC insolvency is fixtured.
- **Online (local/opt-in):** real-model explanation faithfulness (LLM-as-judge), advisory-judgement
  quality + inter-run consistency, the FinOps comparison (single-pass vs Reflexion vs pipeline), and
  live data from the real APIs + #1 screening.
- Pure units: decision rules (hard flags, age, freshness), grounding, the equivalence check, the
  Reflexion state machine (bounds + downgrade-only).

## 10. Next (BMAD)
Sharded stories by epic: E0 scaffold/CI · E1 data-ports + fixtures + domain rules (+
`DeterministicAssessor`) · E2 Reflexion graph (resolve -> gather -> decide -> draft -> reflect ->
refetch/abstain) · E3 factor-grounding + equivalence + Reflexion-cannot-upgrade · E4 hard-flag gate +
age/freshness `ABSTAIN` rules · E5 draft + critique via LiteLLM (untrusted-text boundary) · E6 FinOps
(single-pass vs Reflexion vs pipeline) · E7 Langfuse + budget + audit log · E8 eval (offline gate +
online) · E9 Streamlit UI + HumanDecision · **E1-live: real registry/BODACC/GLEIF/SIRENE ports + #1
screening** (used online/UI; fixtures stay the gate) · **E10 advisory layer (feature-gated,
non-binding, Reflexion-revised) + containment tests**. Own repo `credit-decision-self-check`. LLD:
[lld.md](lld.md).
