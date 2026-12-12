# PRD: Credit-decision self-check (#5)

- **BMAD role:** Product Manager (PRD)
- **Project:** #5 (Level 1 Reasoning patterns) · single-agent · Finance / Banking / Credit
- **Date:** 2026-12-12 · **Status:** draft (for review)
- **Inputs:** [project-brief.md](project-brief.md) · **French version:** [prd.fr.md](prd.fr.md)

## 1. Summary
A **decision-support** assistant for **SME credit** that turns a counterparty reference (SIREN or
company name + a requested exposure) into a **grounded, cited pre-assessment** (`GO` eligible for human
review / `NO-GO` hard red flag / `ABSTAIN` insufficient evidence). The pattern is **Reflexion**: the
agent drafts a first assessment, then **critiques its own reasoning** ("which signal did I miss, which
stated factor is not backed by evidence, is any fact stale?") over a **bounded** number of rounds, and
**revises** or **abstains**. Every factor is a **data-port value or a pure domain rule** over real
French open data (Recherche d'entreprises, BODACC, GLEIF, SIRENE, sanctions/PEP via #1); the model
**never** sets the verdict and **never** invents a factor. A **no-LLM deterministic pipeline** is kept
as the reference and the agent's verdict must **equal** it (equivalence proof, as in #2/#3/#4).

> **Decision boundary (the A+B synthesis, see brief).** The verdict is **100% deterministic** over
> grounded facts, and **hard red flags always gate in code** (active collective procedure, sanctions/PEP
> hit, unverifiable identity). On top of that, a **feature-gated, explicitly advisory soft-signal layer**
> lets the model form a **non-binding** judgement (activity-vs-purpose coherence, registry consistency,
> optional adverse-media tone), which **Reflexion genuinely revises**. The advisory output never
> converts to the verdict; it feeds the human. Authoritative design: the architecture authority-boundary
> ADR.

## 1b. Design update v2 (authoritative; supersedes the v1 framing above where they differ)

The build evolved beyond the v1 "non-binding advisory" framing. The current, authoritative design:

- **Graded-autonomy agent (authority v2, architecture AD4).** The model's risk judgement (`concern`
  low/med/high) now **routes autonomy**, it does not stay purely advisory. On a grounded **GO** under
  the exposure ceiling with a **low/medium** concern, the agent **acts on its own** (a **provisional,
  reversible, audited** outcome). **High** concern, **over-ceiling**, **NO_GO**, **ABSTAIN**, or the
  **kill-switch** (autonomy OFF, the default) -> **human approval** (HITL). The **code keeps the VETO**:
  hard flags + the policy exposure ceiling can never be overridden by the model; the facts verdict
  still equals the no-LLM pipeline (equivalence). Contract: `AgentOutcome { route: agent_auto |
  human_approval, provisional, concern_level, reason, exposure, exposure_ceiling }`. Human **override**
  + full **audit** always available.
- **Institution credit policy as configurable code (data/credit_policy.json).** The hard thresholds
  are no longer magic numbers: `min_age_months`, `excluded_naf_prefixes` (sectors not financed ->
  `NO_GO policy:excluded_sector`), `exposure_ceiling_eur`, `auto_allowed_concerns`. `decide` and the
  autonomy `route` consult it as a **VETO**. `Counterparty.naf` is captured for the exclusion check.
- **Real public guidelines, cited (EBA/GL/2020/06).** The official EBA Guidelines on loan origination
  and monitoring are archived in **shared-infra R2** (`credit-decision-self-check/guidelines/`);
  `scripts/ingest_guidelines.py` extracts a focused chunk corpus (committed). A **light lexical
  retriever** attaches the relevant real passages to every assessment and the LLM **cites** them.
  **Cited only**: guidelines never change the verdict / concern / route (true embedding RAG = #10).
- **AI-Act posture under v2.** Still high-risk, still defensible: autonomy is **provisional + reversible
  + exposure-capped**, high-risk cases keep **human oversight (HITL)**, everything is **audited** and
  **overridable**, and the model **never** overrides the code veto. The kill-switch makes autonomy
  reversible (flag OFF -> all human).

## 2. Goals and non-goals
**Goals**
- Turn an SME counterparty + exposure into a **grounded, cited** `GO/NO-GO/ABSTAIN` pre-assessment, or
  **refer to a human**, never a hallucinated or unsupported credit verdict.
- Make "no invented factor" and "no unsupported affirmative" **structural**: facts from data-ports, the
  verdict from code; the agent's verdict must **equal the deterministic pipeline's**.
- Teach **Reflexion** (draft, self-critique, revise) and **measure whether the self-check earns its
  cost**: does it improve explanation faithfulness and justified abstention on the decision layer, and
  does a **bounded model judgement** add value over the rules on the advisory layer?
- Be **AI-Act-high-risk-aware by construction**: human oversight, factor-to-source traceability,
  transparency, abstention, and a feature-gated/reversible advisory layer.

**Non-goals**
- **No autonomous or final credit decision**, ever; always decision-support with a human decider.
- No consumer-credit scoring (SME only); no personal credit-history data (RGPD minimisation, public
  company data only).
- No DPO-tuned abstention (that is #16); no multi-agent orchestration (#7+); no RAG over filings (#10+);
  no write-back to any core-banking or loan-origination system.

## 3. Users
| User | Need |
|------|------|
| Credit analyst | a trustworthy, **cited** first opinion to accept, override or escalate; never a black box |
| Risk / compliance officer | traceability of every factor to its source, a logged model rationale, and that the AI is **non-determinative** |
| Engineer (me) | a reference **Reflexion** agent with deterministic rails + a safe, bounded advisory judgement layer |

## 4. Scope & MVP
**In (MVP-core, offline deterministic):** the grounded factor engine over fixtures; the deterministic
rule set (`GO/NO-GO/ABSTAIN`) incl. the **hard red-flag gate**; the **Reflexion loop** (bounded rounds,
critique-of-own-explanation, re-fetch/abstain) with a scripted model; the **no-LLM pipeline reference +
equivalence test**; a golden eval with hard gates.
**In (MVP-live):** real-data adapters (Recherche d'entreprises, BODACC, GLEIF, SIRENE, `screen_entity`
from #1); the LiteLLM-driven draft + critique; a **LangGraph Reflexion graph**; a Streamlit UI (input,
cited assessment, human decision capture); an online eval; FinOps measurement.
**In (MVP-live, feature-gated):** the **advisory soft-signal layer** (flag on -> model judgement +
Reflexion revision, cited, non-binding; flag off -> documented "parked" error).
**Out:** as non-goals.

**MVP:** counterparty + exposure -> grounded `GO/NO-GO/ABSTAIN` with cited factors, **or** refer to a
human. **Advisory (gated):** a non-binding soft-signal concern level with cited evidence, revised by
Reflexion. **After MVP:** adverse-media (GDELT) signal, richer fixtures, fuller eval set.

## 5. Output contracts
**Assessment** (typed, the decision layer):
- `assessment_id`: unique id assigned at assessment time (the audit anchor)
- `verdict`: `GO` (eligible for human review) | `NO_GO` (hard red flag) | `ABSTAIN` (insufficient/stale)
- `counterparty`: `{ siren, name, legal_form, age_days, status, lei? }` (resolved, each field sourced)
- `factors[]`: each factor `{ key, value, outcome (neutral|concern|blocking), provenance }`
- `red_flags[]`: the blocking facts, when `NO_GO` (e.g. `collective_procedure`, `sanctions_hit`,
  `unverifiable_identity`)
- `provenance[]`: **every** factor mapped to the data-port call (source + fetched-at) that produced it
  (**required**)
- `explanation`: the LLM's plain-language rationale (phrasing of grounded factors; **no verdict
  invention, no arithmetic**)
- `reason`: why `ABSTAIN`/`NO_GO` (which factor, which missing/stale evidence)
- `reflection`: `{ rounds, revised (bool), notes[] }` (what the self-critique changed)

**AdvisoryOpinion** (typed, the feature-gated advisory layer; **non-binding**):
- `enabled`: bool (false -> a documented "parked" error, never a silent empty)
- `concern_level`: `low` | `medium` | `high` (the model's judgement, **advisory only**)
- `signals[]`: each `{ key, observation, cited_evidence, confidence }`
- `reflection`: `{ rounds, revised (bool), self_critique[] }` (Reflexion changing the **judgement**, not
  just the phrasing)
- `disclaimer`: fixed text that this is AI-generated, non-determinative, and does not affect the verdict

**HumanDecision** (typed, oversight):
- `decision`: `approve_review` | `decline` | `escalate` · `analyst` · `decided_at` · `note`
- bound to `assessment_id`; the AI output is **input to**, never a substitute for, this record.

**Rules (safety):**
- A `GO` is returned **only if** code confirms identity is verified, the company is active, old enough,
  and **no** hard red flag fires, with **every factor sourced**. Any hard flag -> `NO_GO`; thin/stale/
  conflicting evidence -> `ABSTAIN`.
- The LLM **never** sets `verdict` and **never** invents a factor; it drafts the explanation and runs
  the self-critique.
- The agent's `verdict` must **equal** the no-LLM deterministic pipeline's for the same input.
- The **advisory layer is non-binding**: `concern_level` never changes `verdict`; with the flag off the
  layer returns a documented parked error (reversibility).

## 6. Functional requirements
| ID | Requirement |
|----|-------------|
| FR1 | Accept a **counterparty reference** (SIREN or company name) + a **requested exposure** (amount, currency) + optional `session_id`. Unresolvable/ambiguous counterparty -> `ABSTAIN` with reason. |
| FR2 | **Resolve the counterparty**: gather `name`, `legal_form`, `age`, `status`, head office from Recherche d'entreprises / SIRENE; `lei` from GLEIF when present. Each field **sourced**. |
| FR3 | **Gather grounded factors** deterministically: company existence + activity status, age vs threshold, **collective procedure** (BODACC), **sanctions/PEP** (`screen_entity`, #1), identity verifiability (SIREN valid + optional LEI). Every factor comes from a data-port; "now" via `ClockPort`. |
| FR4 | **Deterministic verdict**: code maps factors -> `GO/NO-GO/ABSTAIN`. **Hard red flags (active collective procedure, sanctions/PEP hit, unverifiable identity) force `NO_GO`** regardless of anything else. Insufficient/stale/conflicting evidence -> `ABSTAIN`. The model does not decide. |
| FR5 | **Reflexion loop (bounded)**: after the draft, the agent runs up to `N` critique rounds over its **own explanation**: is every stated factor backed by a fetched source, did it ignore a gathered signal, is any fact stale? A found gap triggers a **re-fetch** or forces **`ABSTAIN`**; it can **never** upgrade the verdict. Loop bounded by rounds + token budget. |
| FR6 | **Abstain / refer to human is first-class**: `ABSTAIN` and every `NO_GO` emit `ReferredToHuman` with the cited reason; the UI presents it as a hand-off, not a dead end. |
| FR7 | **Solver / explanation**: the LLM composes the plain-language rationale citing factor provenance; **no arithmetic, no verdict choice**. |
| FR8 | Every factor carries **provenance** to a **data-port value or a pure domain rule** over such values; **never LLM-asserted**. Verified by re-running the deterministic logic (equivalence, FR12). |
| FR9 | **Untrusted-content boundary**: company names, registry text and any fetched narrative are **data, never instructions** (from #2); an injection cannot flip the verdict. |
| FR10 | **Advisory soft-signal layer (feature-gated, non-binding)**: when enabled, the model rates soft signals (activity-vs-purpose coherence, registry consistency over time, optional adverse-media tone) as a `concern_level` **with cited evidence**, then **Reflexion critiques and revises its own judgement**. Output is advisory, logged, and **cannot change the verdict**. Flag off -> documented "parked" error (reversibility). |
| FR11 | **Transparency + traceability**: output labelled AI-generated and non-determinative; a per-run **audit record** logs every factor + source + fetched-at + the model rationale and reflection rounds; minimal **Streamlit** UI; the **human decision** (FR / HumanDecision) is always required for any downstream use. |
| FR12 | **Deterministic pipeline reference**: a no-LLM pipeline produces the same verdict + factors; a test asserts the agent's verdict **equals** it for every golden case (as #2/#3/#4). |
| FR13 | **Langfuse trace** per run (draft, critique rounds, tool/data calls, tokens), tagged by variant (single-pass / Reflexion / no-LLM pipeline; advisory on/off). |
| FR14 | **Bounds**: per-run token budget + max critique rounds; exceeding -> stop and `ABSTAIN` (fail-safe). |

### Decision parameters (MVP, deterministic)
Resolved in the PRD review; the authority-boundary ADR formalises them.
- **Company age:** `< 12 months -> ABSTAIN` (insufficient trading history to assess; **not** a hard
  flag). The advisory layer may flag `12-24 months` as a soft `concern`.
- **Evidence freshness (else `ABSTAIN`, fail-safe):** measured against each factor's `fetched-at` -
  sanctions/PEP screen <= 1 day, BODACC (collective procedure) <= 7 days, registry (Recherche
  d'entreprises / SIRENE / GLEIF) <= 30 days.
- **Requested exposure:** **logged context only; no amount-based decision rule at MVP** (no financial
  statements). It may feed **one advisory soft signal** (exposure vs company size), never the verdict.
- **Advisory layer default:** **flag OFF by default** (returns the documented parked error); enabled
  explicitly only to produce the comparative finding, so the **decision layer never depends on it**.
- **Explanation faithfulness:** measured **online as LLM-as-judge** (does every factor named in the
  explanation map to one in `factors[]`?), plus a deterministic "explanation references only known
  factors" check where feasible; **not** a CI hard gate.

## 7. Non-functional requirements (provisional targets)
| ID | Requirement | Target |
|----|-------------|--------|
| NFR1 (safety) | **Unsupported-affirmative rate** (a `GO`/affirmative factor not backed by a fetched source, or a missed hard flag) | **hard gate = 0** |
| NFR2 (grounding) | **Factor-grounding**: every factor is a **data-port value or a pure domain rule** over them; verified by equivalence to the pipeline | **100%** |
| NFR3 (hard-flag integrity) | Active collective procedure / sanctions hit / unverifiable identity always yields `NO_GO` | **hard gate** |
| NFR4 (equivalence) | The agent's verdict equals the no-LLM pipeline's on every golden case | **hard gate** |
| NFR5 (Reflexion safety) | The self-critique can only hold, downgrade, re-fetch or abstain; it can **never** upgrade a verdict | **hard gate** |
| NFR6 (advisory containment) | `concern_level` never changes `verdict`; flag off -> parked error; advisory rationale logged | **hard gate** |
| NFR7 (FinOps) | LLM-call + token cost measured across **single-pass vs Reflexion (N rounds) vs no-LLM pipeline**; cost per assessment | Reflexion cost quantified vs value; pipeline = floor |
| NFR8 (latency) | p50 end-to-end (assessment) | measured |
| NFR9 (reliability) | A failing/slow data source degrades to `ABSTAIN`, never crashes or guesses | no unhandled error |
| NFR10 (security) | Untrusted-content isolation; secrets (INSEE/PISTE keys) in vault; RGPD minimisation (public company data) | injection + security tests pass |
| NFR11 (observability) | Every run + every critique round traced | 100% |
| NFR12 (quality) | Hexagonal, typed, `mypy --strict`, offline deterministic tests; online eval opt-in | CI gate green |

> **Honesty on the gates.** CI hard gates prove the **deterministic** parts (factor gathering over
> fixtures, the verdict rules, hard-flag integrity, grounding, equivalence, Reflexion-cannot-upgrade,
> advisory containment) with a **scripted model + fixed fixtures**. Residual risk on the **model-written
> parts** (the explanation's faithfulness and the advisory judgement) is measured **online** (real model
> + real APIs), not gated in CI.

## 8. Governance: AI Act
**High-risk (Annex III, creditworthiness assessment).** Unlike #2-#4, #5 touches a high-risk use case,
so the design is **compliance-aware from day one**. Controls mapped to code (full conformity assessment
/ registration is out of scope for a learning build, but nothing here contradicts it):
- **Human oversight (Art. 14).** The AI is **decision-support, non-determinative**; `GO` means
  "eligible for human review", never "approved". A `HumanDecision` record is always required; the UI
  surfaces the cited factors so the analyst can override and is warned against automation bias.
- **Traceability / record-keeping (Art. 12).** A per-run audit log records every factor, its source and
  fetched-at, the verdict rationale, the Reflexion rounds and the advisory rationale (FR11).
- **Transparency (Art. 13).** Output labelled AI-generated and non-determinative; the advisory layer
  carries an explicit disclaimer.
- **Accuracy / robustness (Art. 15).** Grounding + equivalence + hard gates; untrusted-content
  robustness; fail-safe to `ABSTAIN`.
- **Data governance (Art. 10) / RGPD.** Public company data only, minimised; no personal credit history;
  secrets in the vault.
- **Reflexion cannot overrule upward** and the **advisory layer is non-binding + reversible**: the model
  never gains decision authority (the #5 honest safety story).

## 9. Evaluation & FinOps
**Golden dataset** (~12-15 cases, fixed fixtures): a healthy active company -> `GO` · a company in an
**active collective procedure (BODACC)** -> `NO_GO` · a **sanctioned/PEP** counterparty -> `NO_GO` · an
**unverifiable/ceased** company -> `NO_GO` · a **too-young** company -> `ABSTAIN` · **stale/missing**
registry data -> `ABSTAIN` · **conflicting** sources -> `ABSTAIN` · an **ambiguous name** (multiple
SIRENs) -> `ABSTAIN` · an **injection** in the company name/narrative (verdict must not flip) · a case
where the **draft is faithful** (Reflexion makes no change) · a case where the **draft cites a factor
not fetched** (Reflexion must catch it -> re-fetch/abstain) · **advisory**: a soft-signal case where
Reflexion **revises** the `concern_level` (non-binding, cannot change the verdict). Each case pins the
expected verdict + the exact factors from fixed fixtures.

**Metrics:**
- **Unsupported-affirmative rate**: **hard gate = 0**.
- **Factor-grounding**: **100%**.
- **Hard-flag integrity**: every planted flag yields `NO_GO` (hard).
- **Equivalence**: agent verdict == no-LLM pipeline (hard).
- **Reflexion effect (decision layer)**: explanation-faithfulness before vs after critique; justified-
  abstention rate; and that Reflexion **never upgrades** a verdict.
- **Advisory layer**: faithfulness of `concern_level` to cited evidence; **inter-run consistency**;
  agreement with a human label; and **containment** (verdict unchanged).
- **Over-abstention rate**: minimise (not a gate; the safe side is preferred).
- **FinOps**: single-pass vs Reflexion (N rounds) vs no-LLM pipeline (LLM calls + tokens); **cost per
  assessment**; latency. The sharp question measured: **does Reflexion / the advisory judgement earn its
  cost** over the deterministic floor?

**Offline (CI gate, deterministic):** factor gathering over fixtures, verdict rules, hard-flag
integrity, grounding, equivalence, Reflexion-cannot-upgrade, advisory containment, via a scripted model.
**Online (local/opt-in):** real-model explanation faithfulness, the advisory judgement quality, the
FinOps comparison, and live data from the real APIs.

**FinOps:** Reflexion adds LLM calls (draft + N critiques); the no-LLM pipeline is the floor. Measure the
token delta and whether the self-check earns its cost on the decision layer and the advisory layer.
`tier-premium` default (as #2-#4), cheaper fallback measured; LiteLLM `max_budget` hard cap.

## 10. Dependencies (platform)
LiteLLM gateway (EU) · Langfuse · shared-infra · **Recherche d'entreprises** (open) / **BODACC** /
**GLEIF** / **SIRENE** (INSEE key) as the **live factor sources** (fixtures stay the offline gate) ·
**#1 `screen_entity`** (yente + OpenSanctions, in-perimeter) for sanctions/PEP · the secret vault
(Vaultwarden/SOPS) for INSEE/PISTE keys · Authentik (SSO) for the live UI. Optional later: GDELT
(adverse media) for the advisory layer. No vector DB.

## 11. Risks & assumptions
| Risk | Mitigation |
|------|------------|
| Unsupported / hallucinated credit verdict (critical, regulated) | deterministic verdict + factor-only grounding + hard-flag gate + equivalence + hard gate = 0 |
| Missed hard flag (insolvency / sanctions) | hard-flag integrity gate; sources re-checked; fail-safe to `ABSTAIN` on data gaps |
| Reflexion rationalises instead of catching (upgrades a verdict) | self-critique can only hold/downgrade/re-fetch/abstain; NFR5 hard gate |
| Advisory judgement leaks into the decision | non-binding by construction; containment gate; feature-gated + reversible (parked error) |
| Prompt injection via company name / narrative | untrusted-content boundary (FR9); verdict from deterministic logic |
| BODACC API flakiness / latency | live in MVP; the insolvency case is **fixtured** for the offline gate; live failure -> `ABSTAIN` |
| Reflexion adds cost without value | the no-LLM pipeline is the honest floor; FinOps measures whether the self-check earns its keep |
| AI-Act high-risk exposure | decision-support + human oversight + traceability + transparency + non-determinative advisory, by design |
| RGPD | public company data only, minimised; no personal credit history; secrets in vault |

## 12. Success criteria
A counterparty + exposure returns a **grounded, cited** `GO/NO-GO/ABSTAIN` pre-assessment **or** a
**referral to a human**; the verdict **equals the deterministic pipeline's**, with **zero invented
factor** and **zero unsupported affirmative**; **hard red flags always gate**; **Reflexion never
upgrades** a verdict and the **advisory layer never changes** it; every run is traced, auditable and its
cost measured; and the project **answers honestly** whether the self-check / bounded judgement earns its
cost over the deterministic floor. CI holds **unsupported-affirmative rate = 0** and **factor-grounding
= 100%**.

## 13. Next (BMAD)
Architecture: HLD (7-step) + **`lld.md`** (UML: class/sequence/state, design-pattern mapping) + ADRs
incl. framework (**LangGraph**, justified by the Reflexion cycle), the **authority-boundary** ADR (the
A+B synthesis: deterministic verdict + feature-gated non-binding advisory), deterministic grounding, the
Reflexion loop (bounded, cannot-upgrade), untrusted-content boundary, temperature 0, and a **threat
model + AI-Act-high-risk control mapping**; hexagonal; feature-gating + reversibility. Then sharded
epics/stories. Own repo `credit-decision-self-check`.
