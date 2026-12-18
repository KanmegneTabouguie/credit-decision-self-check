---
layout: ../../layouts/Post.astro
title: "Checking credit decisions and explaining their limits"
description: "Explicit rules, a model-reviewed explanation and an autonomy experiment compared with a reference."
---

<p class="lead">Project #5 is the first on my roadmap where the model genuinely decides. Credit is a
"high-risk" use under the EU AI Act, so I did not forbid autonomy: I wrapped it. The lesson: you do
not make a model safe by trusting it, you make it safe by assuming it will be wrong.</p>

## Project overview

### The problem, in one sentence

From a counterparty (SIREN or name) and a requested exposure, produce a **grounded, cited** credit
pre-check: `GO` (eligible for human review), `NO_GO` (hard red flag) or `ABSTAIN` (insufficient
evidence, refer to a human) - on real open data (Recherche d'entreprises, BODACC, GLEIF, INPI filed
accounts) and **without ever inventing a factor**.

### The app, for real

![The app: OMEGA SARL -> NO-GO, red flag financial_health=negative_equity (INPI filed accounts), every factor sourced, and the mandatory human decision](/credit-decision-self-check/proof/streamlit.png)

## System architecture

The engine combines available factors with credit rules. In the default path the model drafts an explanation. The optional knowledge base supplies citations.

[Design document](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/docs/architecture.md)

<div id="architecture-explorer"></div>

### Interfaces and dependencies

| Interface | Adapter | Related example |
|---|---|---|
| `RegistryPort` | `HttpRegistry` | `FixtureRegistry` |
| `GuidelinePort` | `LangChain` | `pgvector` |
| `AuditPort` | `InMemoryAudit` | `AuditRecord` |

[Follow the workflow](#arch-workflow) · [View the sequence](#arch-sequence)

## Architecture decisions

<div id="decisions"></div>

[Project references](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/docs/architecture.md)

<details><summary>Credit rules</summary>

Explicit rules make exclusions testable. Policy changes require updated references.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/domain/rules.py)

</details>

<details><summary>Python baseline</summary>

A model-free calculation gives a repeatable reference. It cannot assess writing quality.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/application/deterministic.py)

</details>

<details><summary>Reflexion</summary>

Critique can expose missing evidence. It adds calls and may lead to abstention.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/graph.py)

</details>

<details><summary>Retrieval</summary>

The index provides passages to cite. Its usefulness depends on ingestion and recall of expected sources.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/langchain_guidelines.py)

</details>

<details><summary>Routing</summary>

Concern can route a file to a person. Fixed-concern scenarios isolate this rule from the model.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/application/agent.py)

</details>

<details><summary>Autonomous mode</summary>

Explicit activation permits comparing a model verdict with the baseline. The paths may disagree.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/application/autonomous.py)

</details>

<details><summary>Audit</summary>

An in-memory audit simplifies tests. Durable retention requires persistent storage.

[Inspect code](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/audit.py)

</details>

## By default: a deterministic workflow, code decides

The verdict is not in the model's output. It is recomputed by pure code (`domain/rules.py:decide`) in
an order that is the whole safety story: hard flags -> policy -> missing factor -> stale evidence ->
too young -> else GO. Every factor comes from a **data-port** with its provenance; a `GO` can only
exist if the required factors were read from a source. So "no unsupported affirmative" is
**structural**. The hard flags include insolvency (BODACC), a sanctions hit, a ceased identity, an
excluded sector, and - from **INPI filed accounts** - **negative equity** (a distress signal
recognised in French law, not an invented score). A missing financial factor never forces an ABSTAIN:
it is additive.

<div class="card" data-label="Key insight">

**Reflexion can never upgrade a verdict.** The model drafts and **self-critiques** the explanation
(draft -> critique -> revise, bounded). But because the verdict is recomputed by code every round, the
self-critique can only **hold, re-fetch or abstain**, never turn a `NO_GO`/`ABSTAIN` into a `GO`. An
equivalence gate proves it: graph verdict == no-LLM pipeline.

</div>

## Like an analyst: it consults guidelines (cited-only)

A real analyst does not just read data, they consult the regulator's guidelines. So the agent has a
**knowledge base** of **7 documents** (EBA on loan origination, definition of default, NPE, ESG; the
EU AI Act; an ACPR notice and the Banque de France rating code) - a **real pgvector store**, queried
by semantic top-k.

<div class="card" data-label="Key insight">

**This is the one place I reached for LangChain, deliberately.** My framework rule is "the lowest layer
that works": for orchestration LangGraph suffices (I skipped LangChain on #2/#3/#4). But for **real
RAG**, LangChain's loaders/splitters/vector stores *are* the lowest layer that works - so I take them,
but **behind a port** (the core never imports LangChain). Ingestion is a **Dagster pipeline** (R2 PDF
-> parse/chunk -> embed -> pgvector), partitioned per document, with an asset check (every chunk cites
a known source) and an R2 sensor. Measured quality: **Recall@3 = 1.00** over 7 targeted queries. And
above all: **cited-only** - the guidelines never touch the verdict.

</div>

## Measured results

The two test_eval.py suites check verdicts and routing. Seven retrieval questions and six qualitative assessment examples belong to separate datasets.

<figure class="chart"><b>Prompt cost on ACME SAS</b>
<div>Python<span><i style="width:0.0%"></i></span><strong>0</strong></div>
<div>Draft<span><i style="width:29.1%"></i></span><strong>195</strong></div>
<div>+1<span><i style="width:64.6%"></i></span><strong>432</strong></div>
<div>+2<span><i style="width:100.0%"></i></span><strong>669</strong></div>
<figcaption>Input tokens for rules alone, a draft, then one or two critiques. Model outputs are excluded. The counts measure cost without grading quality.</figcaption></figure>

[See measurements](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/bench/TOKENS.md) · [Evaluation diagram](#arch-evaluation)

### The proof, measured

[14 verdict cases](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/evals/scenarios.yaml) · [8 routing cases](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/evals/autonomy.yaml)

The verdict is **identical** across the pipeline, the single pass and Reflexion (that is the
equivalence gate). So **Reflexion buys nothing on the decision**: its cost (195 -> 432 -> 669 tokens)
is a **quality bet** on the explanation, not a decision bet.

## Security and oversight

In autonomous mode the shadow engine flags disagreements. A separate rule overrides GO on a sanctions signal. This view describes the prototype controls.

[Explore the controls](#arch-security)

### The flip: the roadmap's first genuine agent

Until now (#2, #3, #4) code always decided: those were *workflows*. #5 adds, **opt-in and
disablable**, a mode where the **model chooses its own tools and sets the verdict** (a tool-calling
loop). It is the roadmap's first real workflow -> agent flip. The distinction, written up
[here](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

<div class="card" data-label="Key insight">

**Autonomy is not forbidden, it is wrapped.** Four guardrails, all in code: a **kill-switch** (OFF by
default, so everything escalates to a human until it is armed); a **sanctions rule** (a model
`GO` on a sanctions hit becomes `NO_GO`); a **deterministic shadow** that runs in parallel, **logs every divergence** and never
overrides; a **bounded loop** and a full **audit**.

</div>

### The honest finding: the model diverged, the shadow caught it

On a real run against the live gateway, at temperature 0:

| Case | model | final | shadow | diverged | floor |
|---|---|---|---|---|---|
| ACME SAS | GO | GO | GO | no | no |
| GAMMA SAS | ABSTAIN | ABSTAIN | NO_GO | **yes** | no |
| DELTA SA | NO_GO | NO_GO | NO_GO | no | no (armed) |

On GAMMA (active collective procedure), the model answered `ABSTAIN` while the rules said `NO_GO`. The
**shadow caught it** and logged it. An earlier run of the same case converged to `NO_GO`: temperature
0 is **not** determinism. That is the whole point of the design: you make a non-deterministic decider
safe by assuming it drifts, not by trusting it.

## Observability

For GAMMA SAS the model returned ABSTAIN and the shadow engine returned NO_GO. Audit data separates this disagreement from a forced override. Another run may differ.

[Implementation](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/src/credit_decision_self_check/infrastructure/audit.py)

## Testing and continuous integration

CI compares verdicts, hard flags and routing with YAML references. Explanation quality and live retrieval need separate evaluations.

[GitHub Actions](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/.github/workflows/ci.yml) · [Tests](https://github.com/KanmegneTabouguie/credit-decision-self-check/blob/main/tests/test_eval.py)

<details><summary>Run the offline test</summary>

<div data-file="tests/test_eval.py">

```bash
uv run pytest -q tests/test_eval.py
```

</div>

</details>

### How it is built

- a **hexagonal** architecture: the core (rules + grounding) knows nothing of LangGraph / LiteLLM /
  LangChain / the open APIs; you plug those in via **ports**;
- **LangGraph** orchestrates the bounded Reflexion loop, **LiteLLM** (temperature 0) does
  draft/critique and the tool-calling, **LangChain** only the RAG layer (behind a port);
- a **Dagster data pipeline** for KB ingestion (partitioned per document, asset check + R2 sensor), on
  the shared-infra **Postgres + pgvector**;
- a **credit policy as config** (`credit_policy.json`: min age, excluded sectors, exposure ceiling)
  enforced as a **code veto**, and the **guidelines** (7 EBA/EU/FR docs in R2) **cited only**, never
  decision-making;
- evaluation in **two homes**: a deterministic golden in CI (a hard gate, 14 verdicts and 8 routing cases) and model quality
  in Langfuse (concern + **Recall@3 = 1.00** on retrieval); a **versioned prompt registry** whose
  identity is attached to every generation; and Langfuse observability where **each call is logged
  exactly once**.

## What I take from it

Giving a model authority in a regulated domain is not a switch, it is a **guardrail contract**:
oversight (kill-switch, floor, human escalation), traceability (audit + shadow + divergence) and
reversibility (every rung is a flag that defaults OFF). The design does not claim conformity; it
claims it does not contradict the requirement. And the real value is not "the agent works": it is
that, when it drifts, **you see it**.
