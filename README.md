# credit-decision-self-check

**Project #5** · a **Reflexion** decision-support agent for **SME credit**: it turns a counterparty
reference (SIREN or company name) + a requested exposure into a **grounded, cited** pre-assessment
(`GO` eligible for human review / `NO_GO` hard red flag / `ABSTAIN` insufficient evidence), then
critiques its own reasoning and **abstains / refers to a human** rather than assert a credit verdict.
Builds on #2 (grounding), #3 (abstention, equivalence) and #4 (deterministic rails).

Status: **MVP-core (deterministic, offline, no LLM / no keys)**. The verdict is **code** over grounded
open-data facts; the LLM (MVP-live, next) only drafts and critiques the explanation. Credit scoring is
**high-risk under the EU AI Act (Annex III)**, so this is decision support with human oversight, never
an autonomous decision.

## The safety design (why you can trust the verdict)
- **No invented factor, no unsupported affirmative.** Every factor is a **data-port value or a pure
  domain rule** over them; the verdict comes from `domain/rules.py:decide`, never the model.
- **Hard red flags always gate in code.** An active collective procedure (BODACC), a sanctions/PEP
  hit, or a ceased/struck-off identity force `NO_GO`, unconditionally.
- **Abstain / refer to a human is first-class.** Too young (`< 12m`), stale evidence (per-source
  freshness), ambiguous or unresolved -> `ABSTAIN`.
- **The deterministic pipeline is the source of truth.** A no-LLM `DeterministicAssessor` produces the
  verdict; the LLM (later) only explains and self-critiques, and must produce the **same** verdict
  (an equivalence gate, as in #2/#3/#4). Reflexion can only hold / re-fetch / abstain, **never upgrade**.

## Quick start (clone, verify, offline, no keys)
```bash
uv sync
uv run pytest -q          # deterministic offline tests incl. the eval gate
uv run ruff check . && uv run mypy
```

## Layout (hexagonal)
```
data/                        counterparties.json  (open-data stand-in = offline gate)
src/credit_decision_self_check/
  domain/        models · rules (decide / hard-flag / age / freshness / grounded)
  application/   ports + DeterministicAssessor (the MVP-core engine)
  infrastructure/ fixture data-ports + clock  (live HTTP ports + LangGraph/LiteLLM added next)
evals/           golden dataset (scenarios.yaml) + scorers + runner
```

## Docs (BMAD) · bilingual
- [project-brief](docs/project-brief.md) · [prd](docs/prd.md) ([fr](docs/prd.fr.md)) ·
  [architecture](docs/architecture.md) ([fr](docs/architecture.fr.md)) · [lld](docs/lld.md) ·
  [stories](docs/stories.md) ([fr](docs/stories.fr.md))

The offline suite is **deterministic** (fixtures + fixed clock + a scripted model later), so CI stays
stable. The real open-data APIs (Recherche d'entreprises / BODACC / GLEIF / SIRENE) and the LLM
draft/critique run in the live/online layer; the `DeterministicAssessor` keeps the gate honest.
