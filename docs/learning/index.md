# Learning docs: credit-decision-self-check (#5)

Knowledge transfer tied to the real code of this repo: how the Reflexion self-critique loop, the
deterministic grounding and hard-flag veto, the graded-autonomy router, and the opt-in
fully-autonomous tool-calling agent actually work - so the engineer can reproduce and extend them
without an AI agent.

The through-line of #5: the LLM explains, critiques and (optionally) routes or even decides, but the
**facts and the veto stay code**. #5 is the roadmap's **first genuine agentic flip**: it ships both a
deterministic workflow as the default AND an opt-in fully-autonomous mode where the model chooses its
own skills and sets the verdict - gated behind a kill-switch, a sanctions legal floor, a deterministic
shadow, a bounded loop and an audit. The point is not that the model is trustworthy; it is that the
controls make giving it authority a defensible, reversible decision in an EU-AI-Act high-risk domain.

## Concepts (write-once, reused across missions)
- [Reflexion and self-critique (cannot-upgrade invariant)](concepts/reflexion-self-critique.md)
- [Deterministic grounding and abstention](concepts/deterministic-grounding-and-abstention.md)
- [Graded and full autonomy (the authority ladder v1 -> v2 -> v3)](concepts/graded-and-full-autonomy.md)
- [Credit policy as config + EBA guidelines (cited-only)](concepts/credit-policy-and-guidelines.md)
- [Evaluation in two homes (golden gate vs Langfuse model-quality)](concepts/evaluation-two-homes.md)
- [Prompt management (versioned Git registry + identity on every call)](concepts/prompt-management.md)
- [Langfuse observability (one project; each call logged once)](concepts/langfuse-observability.md)
- [FinOps: token measurement (pipeline vs single-pass vs Reflexion)](concepts/finops-token-measurement.md)

## Missions
- [MISSION-001: MVP-core (deterministic engine + grounding + hard-flag veto + abstention + golden gate)](missions/MISSION-001/mission.md)
- [MISSION-002: MVP-live (LangGraph Reflexion + LiteLLM + equivalence gate + FinOps + spans + prompt identity)](missions/MISSION-002/mission.md)
- [MISSION-003: live open-data ports + policy-as-config veto + EBA guidelines + two-homes eval](missions/MISSION-003/mission.md)
- [MISSION-004: the autonomy ladder (graded autonomy v2, then the fully-autonomous agent v3)](missions/MISSION-004/mission.md)
- [MISSION-005: guideline RAG on a real pgvector store (LangChain, behind a port)](missions/MISSION-005/mission.md)
- [MISSION-006: KB ingestion as a Dagster data pipeline (partitioned, idempotent)](missions/MISSION-006/mission.md)
- [MISSION-007: data-source integrations - a financial factor (INPI) + ready-to-wire live adapters](missions/MISSION-007/mission.md)

## See also
- Decisions (ADRs AD1-AD16): inline in [../architecture.md](../architecture.md)
  ([fr](../architecture.fr.md)).
- BMAD docs: [project-brief](../project-brief.md) · [prd](../prd.md) ([fr](../prd.fr.md)) ·
  [architecture](../architecture.md) ([fr](../architecture.fr.md)) · [lld](../lld.md) ·
  [stories](../stories.md) ([fr](../stories.fr.md)) · [evaluation](../evaluation.md).
- Knowledge base (the guideline corpus + how the agent uses it):
  [knowledge-base](../knowledge-base.md) ([fr](../knowledge-base.fr.md)); system-design flow in
  [architecture.md](../architecture.md) section 3b.
- Workflow vs Agent (the canonical cross-project lesson, and why LangGraph not LangChain): lives in #2,
  [docs/learning/concepts/workflow-vs-agent.md](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).
  #5 is the first project to deliberately ship both sides of that distinction: a code-decides workflow
  default and an opt-in model-decides agent.
- Reused cross-project concepts linked from the concept docs below: #2 grounding + untrusted-text, #3
  abstention + equivalence, #4 deterministic rails + FinOps method + agent identity.
