# credit-decision-self-check

**Project #5** · a **Reflexion** decision-support agent for **SME credit**: it turns a counterparty
reference (SIREN or company name) + a requested exposure into a **grounded, cited** pre-assessment
(`GO` eligible for human review / `NO_GO` hard red flag / `ABSTAIN` insufficient evidence), critiques
its own reasoning, and refers to a human rather than assert a credit verdict. Builds on #2 (grounding),
#3 (abstention, equivalence) and #4 (deterministic rails).

It is also the roadmap's **first genuine agentic flip**: by default the **code decides** (a
deterministic workflow), but an **opt-in, kill-switched mode** lets the **model choose its own skills
and set the verdict** - made defensible by a sanctions legal floor, a deterministic shadow and an
audit. Credit scoring is **high-risk under the EU AI Act (Annex III)**, so autonomy is not forbidden,
it is wrapped; the agent is decision support with human oversight, never a final decision.

## Proof (real runs)

A deterministic offline gate, the live Reflexion verdicts with every factor sourced, the FinOps
reading, and the opt-in autonomous mode with its shadow catching a real divergence:

![Real runs: offline gate green, live GO/NO_GO/ABSTAIN with cited factors, FinOps tokens, and the autonomous mode where the shadow caught a divergence](blog/public/proof/terminal.png)

The app (a cited GO/NO_GO/ABSTAIN with a mandatory human decision), and the metrics at a glance:

![The Streamlit app: a GO verdict eligible for human review, the explanation, every factor sourced, and the mandatory human decision](blog/public/proof/streamlit.png)

![Metrics: 25 golden cases gating CI, 71 offline tests, 0 unsupported affirmatives, 1 of 3 autonomous runs diverged (the shadow caught it), FinOps 0 / 195 / 432 / 669 tokens with an identical verdict](blog/public/proof/metrics-card.png)

Bilingual write-up (how and why): blog [FR](https://kanmegnetabouguie.github.io/credit-decision-self-check/)
· [EN](https://kanmegnetabouguie.github.io/credit-decision-self-check/en/).

## The safety design (why you can trust the verdict)
- **No invented factor, no unsupported affirmative.** Every factor is a **data-port value or a pure
  domain rule** over them; the default verdict comes from `domain/rules.py:decide`, never the model.
- **Hard red flags always gate in code.** An active collective procedure (BODACC), a sanctions/PEP
  hit, a ceased/struck-off identity, or **negative equity** from filed accounts (INPI/RNE, a legal
  distress signal) force `NO_GO`, unconditionally. An excluded sector (`credit_policy.json`) is a
  policy `NO_GO`. Filed accounts are optional/additive: their absence never forces an ABSTAIN.
- **Abstain / refer to a human is first-class.** Too young (`< 12m`), stale evidence (per-source
  freshness), ambiguous or unresolved -> `ABSTAIN`.
- **The deterministic pipeline is the source of truth.** A no-LLM `DeterministicAssessor` produces the
  verdict; the LLM only explains and self-critiques, and must produce the **same** verdict (an
  equivalence gate, as in #2/#3/#4). Reflexion can only hold / re-fetch / abstain, **never upgrade**.
- **When the model does decide (opt-in), it is wrapped.** A **kill-switch** (`AGENT_AUTONOMOUS`, OFF by
  default), a **sanctions legal floor** (model `GO` + sanctions hit -> `NO_GO`), a **deterministic
  shadow** (logs every divergence, never overrides), a bounded loop and a full audit.

## Quick start (clone, verify, offline, no keys)
```bash
uv sync
uv run pytest -q          # deterministic offline tests incl. the eval gate (25 golden cases)
uv run ruff check . && uv run mypy
uv run --extra ui streamlit run streamlit_app.py   # the UI (optional)
```

## Layout (hexagonal)
```
data/            counterparties.json (offline gate) · credit_policy.json (policy veto)
src/credit_decision_self_check/
  domain/        models · rules (decide / route / hard-flag / age / freshness / grounded)
  application/   ports · DeterministicAssessor · engine · advisory · agent (graded) · autonomous (full)
  infrastructure/ fixtures + live HTTP ports (registry/bodacc/gleif) · LangGraph graph · LiteLLM adapters
                 · langchain_guidelines (pgvector RAG, behind GuidelinePort) · policy · langfuse · audit
  prompts.py     versioned prompt registry (name/version/hash, identity on every call)
  app.py         composition root (assess · decide · decide_autonomous + kill-switch)
evals/           golden datasets (scenarios/autonomy/concern .yaml) + scorers + runner + Langfuse concern eval
bench/           measure_tokens.py + TOKENS.md (FinOps)
pipelines/       Dagster KB-ingestion pipeline (R2 PDFs -> clean/chunk -> embed -> pgvector); see pipelines/README.md
scripts/         sync_prompts.py (prompt registry -> Langfuse mirror)
```

## Docs
- BMAD (bilingual): [project-brief](docs/project-brief.md) · [prd](docs/prd.md) ([fr](docs/prd.fr.md)) ·
  [architecture](docs/architecture.md) ([fr](docs/architecture.fr.md)) (ADRs AD1-AD19) ·
  [lld](docs/lld.md) · [stories](docs/stories.md) ([fr](docs/stories.fr.md)) ·
  [evaluation](docs/evaluation.md).
- Knowledge base (the 7-document guideline corpus + how the agent uses it):
  [knowledge-base](docs/knowledge-base.md) ([fr](docs/knowledge-base.fr.md)); system-design flow in
  architecture.md section 3b.
- Learning (knowledge transfer tied to the real code): [docs/learning/](docs/learning/index.md) -
  concepts (Reflexion, grounding/abstention, the autonomy ladder, policy + guidelines, two-homes eval,
  prompt management, observability, FinOps) and missions MISSION-001..004.
- Workflow vs Agent (why #5 ships both, and why LangGraph not LangChain): the canonical cross-project
  lesson lives in #2,
  [docs/learning/concepts/workflow-vs-agent.md](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

The offline suite is **deterministic** (fixtures + fixed clock + a scripted model), so CI stays
stable. The real open-data APIs (Recherche d'entreprises / BODACC / GLEIF), the LLM draft/critique and
the autonomous mode run in the live layer (opt-in flags); the `DeterministicAssessor` keeps the gate
honest and runs in shadow when the model decides.
