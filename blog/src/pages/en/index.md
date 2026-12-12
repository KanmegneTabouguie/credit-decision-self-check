---
layout: ../../layouts/Post.astro
title: "I let a model decide a credit on its own, then built the guardrails that make it defensible"
description: "An SME credit pre-check on real French open data. By default, code decides and every factor is sourced. Optionally, the model genuinely decides - wrapped in a sanctions legal floor, a deterministic shadow and a kill-switch. The honest finding: on a real run the model diverged, and the shadow caught it."
---

<p class="tag">AI Engineering</p> <p class="tag">Credit & compliance</p> <p class="tag">EU AI Act</p>

# I let a model decide a credit on its own, then built the guardrails that make it defensible

<p class="lead">Project #5 is the first on my roadmap where the model genuinely decides. Credit is a
"high-risk" use under the EU AI Act, so I did not forbid autonomy: I wrapped it. The lesson: you do
not make a model safe by trusting it, you make it safe by assuming it will be wrong.</p>

## The problem, in one sentence

From a counterparty (SIREN or name) and a requested exposure, produce a **grounded, cited** credit
pre-check: `GO` (eligible for human review), `NO_GO` (hard red flag) or `ABSTAIN` (insufficient
evidence, refer to a human) - on real open data (Recherche d'entreprises, BODACC, GLEIF) and
**without ever inventing a factor**.

## The app, for real

![The app: a counterparty, a GO verdict eligible for human review, the explanation, and every factor sourced (recherche-entreprises, bodacc, screen_entity), with the mandatory human decision](/credit-decision-self-check/proof/streamlit.png)

## By default: a deterministic workflow, code decides

The verdict is not in the model's output. It is recomputed by pure code (`domain/rules.py:decide`) in
an order that is the whole safety story: hard flags -> policy -> missing factor -> stale evidence ->
too young -> else GO. Every factor comes from a **data-port** with its provenance; a `GO` can only
exist if all six required factors were read from a source. So "no unsupported affirmative" is
**structural**.

<div class="card">

**Reflexion can never upgrade a verdict.** The model drafts and **self-critiques** the explanation
(draft -> critique -> revise, bounded). But because the verdict is recomputed by code every round, the
self-critique can only **hold, re-fetch or abstain**, never turn a `NO_GO`/`ABSTAIN` into a `GO`. An
equivalence gate proves it: graph verdict == no-LLM pipeline.

</div>

## The proof, measured

![Metrics: 25 golden cases gating CI, 71 offline tests, 0 unsupported affirmatives, 1 of 3 autonomous runs diverged (the shadow caught it), and FinOps tokens 0 / 195 / 432 / 669 with an identical verdict across all](/credit-decision-self-check/proof/metrics-card.png)

The verdict is **identical** across the pipeline, the single pass and Reflexion (that is the
equivalence gate). So **Reflexion buys nothing on the decision**: its cost (195 -> 432 -> 669 tokens)
is a **quality bet** on the explanation, not a decision bet.

## The flip: the roadmap's first genuine agent

Until now (#2, #3, #4) code always decided: those were *workflows*. #5 adds, **opt-in and
disablable**, a mode where the **model chooses its own tools and sets the verdict** (a tool-calling
loop). It is the roadmap's first real workflow -> agent flip. The distinction, written up
[here](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

<div class="card">

**Autonomy is not forbidden, it is wrapped.** Four guardrails, all in code: a **kill-switch** (OFF by
default, so everything escalates to a human until it is armed); a **sanctions legal floor** (a model
`GO` on a sanctions hit becomes `NO_GO` - lending to a sanctioned party is illegal, not a credit
judgement); a **deterministic shadow** that runs in parallel, **logs every divergence** and never
overrides; a **bounded loop** and a full **audit**.

</div>

## The honest finding: the model diverged, the shadow caught it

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

## How it is built

- a **hexagonal** architecture: the core (rules + grounding) knows nothing of LangGraph / LiteLLM /
  the open APIs; you plug those in via **ports**;
- **LangGraph** orchestrates the bounded Reflexion loop, **LiteLLM** (temperature 0) does
  draft/critique and the tool-calling;
- a **credit policy as config** (`credit_policy.json`: min age, excluded sectors, exposure ceiling)
  enforced as a **code veto**, and the **EBA guidelines** (EBA/GL/2020/06, stored in the shared-infra
  S3/R2) **cited only**, never decision-making;
- evaluation in **two homes**: a deterministic golden in CI (a hard gate, 25 cases) and model quality
  in Langfuse; a **versioned prompt registry** whose identity is attached to every generation; and
  Langfuse observability where **each call is logged exactly once**.

## What I take from it

Giving a model authority in a regulated domain is not a switch, it is a **guardrail contract**:
oversight (kill-switch, floor, human escalation), traceability (audit + shadow + divergence) and
reversibility (every rung is a flag that defaults OFF). The design does not claim conformity; it
claims it does not contradict the requirement. And the real value is not "the agent works": it is
that, when it drifts, **you see it**.
