# Project Brief: credit-decision-self-check (#5)

**BMAD artifact: Analyst.** Captures the bounded context, the ubiquitous language and the domain
events. No architecture here (that is the Architect's job); this fixes *what* we build and *why*, and
the boundaries that make it safe.

## One sentence

A **decision-support** assistant that assembles a grounded SME credit pre-assessment from **real
French open data**, then applies **Reflexion** (decide, critique its own reasoning, revise) to catch
missed signals and to **abstain / refer to a human** when the evidence is insufficient. It never
decides the loan on its own.

## The problem

A credit analyst looking at a small-business loan request must gather scattered facts (does the
company exist, how old is it, is it in a collective/insolvency procedure, is it sanctioned) and reach
a defensible first opinion, fast and without inventing anything. A naive LLM would produce a
plausible-but-wrong verdict with a confident narrative. For a credit decision that is the worst
possible failure, and it is also a **regulated** one.

## Why Reflexion (the roadmap concept for #5)

The reasoning pattern is **Reflexion**: produce a first assessment, then have the agent **critique its
own reasoning** ("which signal did I ignore, which factor is unsupported by evidence, is any number
not grounded?") and **revise**. The critique is bounded (a fixed number of rounds), its memory of
prior critiques carries between rounds, and a review that finds an unsupported or missing factor
pushes the outcome toward **revise** or **abstain**, never toward a more confident guess. The useful
output of the self-check is not a higher score; it is a **caught mistake** or a **justified
abstention**.

## The safety spine (what the LLM must not do)

- **The decision is code, grounded in real data.** Eligibility factors come from a **data port**
  (company registry, insolvency bulletins, legal identifier, sanctions screen) or from a **pure
  domain rule** over them. The model never sets the verdict and never invents a factor.
- **Reflexion improves faithfulness, not authority.** The self-critique can downgrade confidence,
  demand more evidence, or force abstention; it cannot upgrade a decision the rules do not support.
- **Abstain / refer to a human is a first-class outcome** (prepares #16, "Credit approval with
  abstention"). Missing or stale evidence, a sanctions hit, or an active insolvency procedure
  escalates to a human rather than being resolved by the model.
- **This is an agent pattern implemented as a workflow.** The code owns the control flow; a
  deterministic reference reproduces the verdict (an equivalence gate, as in #2-#4). See the
  canonical [workflow-vs-agent](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md)
  concept.

## Regulatory framing (must shape the design from day one)

**Credit scoring / creditworithiness assessment of natural or legal persons is high-risk under the EU
AI Act (Annex III).** Consequence for #5: it is a **decision-support tool with mandatory human
oversight**, not an autonomous decider. This means: human-in-the-loop on the final decision,
traceability of every factor to its source, the right to a human review, and transparency that an AI
assisted. RGPD data minimisation applies (we query public company data, not personal credit history).
These constraints are **features of the brief**, not afterthoughts; the PRD will carry the explicit
AI-Act tier and oversight requirements.

## Domain: Finance / Banking, bounded context = Credit

### Ubiquitous language (sample)
- **Creditworthiness** - the grounded judgement of a counterparty's ability/standing to take on
  credit, here for an SME.
- **Counterparty** - the company requesting credit (identified by SIREN/SIRET, and LEI when it has one).
- **Exposure** - the requested credit amount under assessment.
- **Collective procedure (procédure collective)** - a court-opened insolvency/recovery process
  (sauvegarde, redressement, liquidation) published in **BODACC**; a strong negative signal.
- **Negative signal / red flag** - a grounded fact that blocks or escalates (insolvency procedure,
  sanctions/PEP hit, company too young or inactive, unverifiable identity).
- **Assessment** - the structured, cited pre-opinion the tool produces.
- **Abstention / referral** - the safe non-decision when evidence is insufficient or a red flag fires.
- **Reflection / critique** - a self-review round over the current assessment.

### Real data sources (all free / open, in-perimeter where possible)
- **Recherche d'entreprises** (fully open) - existence, age, activity status, head office, legal form.
- **BODACC** - collective procedures and insolvency announcements (the key negative signal).
- **GLEIF** - the Legal Entity Identifier (LEI) when the company has one (identity strength).
- **SIRENE** (INSEE, free key) - establishment/legal-unit reference when needed.
- **Sanctions / PEP** - reuse #1's `screen_entity` (yente + OpenSanctions, in-perimeter).
- **Frankfurter / World Bank** - optional macro context (FX, country indicators), never a decider.

Fixtures mirror these sources for the **deterministic offline gate**; the live adapters hit the real
APIs (the online layer), exactly as #2 used #1's real server and #4 used real Odoo.

### Domain events (the language of what happens)
- `CreditAssessmentRequested` (counterparty + requested exposure)
- `CounterpartyResolved` (registry facts gathered)
- `RedFlagRaised` (insolvency procedure / sanctions hit / unverifiable identity)
- `AssessmentDrafted` (first grounded opinion)
- `ReflectionCompleted` (a critique round finished; revised or confirmed)
- `AssessmentAbstained` / `ReferredToHuman` (safe non-decision)
- `AssessmentIssued` (final decision-support opinion, human-reviewable)

## Scope

**In (MVP-core, offline deterministic):** the grounded factor engine over fixtures; the rule-based
eligibility + red-flag logic; the Reflexion loop (bounded, with abstention); the equivalence gate; a
golden eval with a faithfulness/abstention metric.

**In (MVP-live):** real-data adapters (Recherche d'entreprises, BODACC, GLEIF, SIRENE, sanctions),
the LiteLLM-driven draft + critique, a LangGraph Reflexion graph, a Streamlit UI, an online eval; the
**feature-gated advisory soft-signal layer** (flag off -> documented "parked" error) where Reflexion
genuinely revises a non-binding judgement.

**Out (later / parked):** an autonomous credit decision (never); consumer-credit scoring; DPO-tuned
abstention (that is #16); multi-agent orchestration (#7+); any write-back to a core banking system.

## Non-goals (stated so they cannot creep in)
- Not an autonomous or final credit decision; always decision-support + human oversight.
- Not a personal-data credit-history system (RGPD minimisation: public company data only).
- The LLM never computes a number or sets the verdict; Reflexion cannot overrule the rules upward.

## Definition of success
- A grounded, cited SME pre-assessment with **zero invented factor** and **zero unsupported
  affirmative** (measured, held at zero on every build).
- The sharp finding, measured: **does bounded model judgement (the advisory layer, with Reflexion)
  add decision value over the deterministic rules, once the AI-Act cost is counted?** Measured as
  Reflexion's effect on explanation faithfulness and justified abstention (decision layer) and on
  the soft-signal judgement's faithfulness / inter-run consistency / agreement with a human label
  (advisory layer).
- Clean abstain/refer behaviour on red flags and thin evidence, validated live against the real APIs.

## Decision boundary: how much authority the model gets (SELECTED: the synthesis)

**Selected direction: the A+B synthesis below** (deterministic decision + a feature-gated advisory
judgement layer). Options A and B are kept documented for the record; the synthesis is to be
formalised as an authority-boundary ADR in the architecture phase. How much authority does the model
get? **In both options the hard red flags stay deterministic**
(active collective procedure, sanctions/PEP hit, unverifiable identity always gate in code,
non-negotiable). The fork is whether there is a bounded zone where the model forms a genuine
(advisory) judgement.

### Option A - pure workflow (safest, cleanest AI-Act)
- The decision is 100% deterministic rules over grounded facts: GO (eligible for human review) /
  NO-GO (hard flag) / ABSTAIN (thin or stale evidence).
- **Reflexion acts on the explanation**, not the verdict: it checks "did I ground every stated
  factor, did I miss pulling a signal?" and can trigger a re-fetch or abstention. It raises
  faithfulness and completeness; it can never flip the verdict upward.
- Equivalence gate covers the whole verdict. Honest finding: Reflexion does not change the decision
  (equivalence holds) but measurably improves explanation faithfulness / justified abstention.

### Option B - bounded model judgement on soft signals (more agentic, heavier justification)
- Hard flags still deterministic. **A separate, explicitly advisory module lets the model rate soft
  signals** (activity-vs-purpose coherence, adverse-media tone, registry-consistency over time) as a
  concern level **with cited evidence**.
- **Reflexion is genuinely agentic here**: the model critiques its *own* soft-signal judgement
  ("is this concern supported by the evidence, or am I over-reading?") and revises - the self-check
  changes an output the code did not predetermine.
- The soft-signal rating is **non-binding**: it feeds the human, never auto-converts to GO/NO-GO.
  Equivalence gate still holds on the hard-flag verdict; the soft layer is evaluated separately
  (faithfulness to cited evidence, inter-run consistency, agreement with a human label).
- **AI-Act cost:** a model judgement that informs a credit decision is closer to a scoring input, so
  it demands stronger transparency, logged model rationale, explicit non-determinative labelling and
  human-in-the-loop. More documentation burden; still decision-support (defensible) as long as the
  output is advisory and fully traced.

### Selected synthesis - A as the decision, B as a feature-gated advisory layer
Build **Option A** as the decision (keeps the equivalence gate and the AI-Act story clean), and add
**Option B's soft-signal judgement as an explicitly advisory, feature-gated, reversible module**
(flag off -> documented "parked" error, per the roadmap's gating + reversibility rule). This lets #5
**empirically answer the sharp question** the roadmap-level project is really about: *does bounded
model judgement add decision value over deterministic rules, once the AI-Act cost is counted?* The
equivalence gate protects the decision; the advisory layer is where Reflexion genuinely decides,
safely. To be formalised as an ADR (authority boundary + feature gate + SoD/oversight) in the
architecture phase.

## Build discipline
BMAD (Analyst -> PM -> Architect incl. HLD + `lld.md` + ADRs -> PO/stories), framework-selection grid
(LangGraph justified by the Reflexion cycle; LiteLLM gateway; no LangChain), hexagonal + clean code,
bilingual docs from the PRD onward, and the full comms + proof deliverables at the end.
