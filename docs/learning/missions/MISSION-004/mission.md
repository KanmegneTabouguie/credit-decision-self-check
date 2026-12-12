# MISSION-004: the autonomy ladder (graded autonomy v2, then the fully-autonomous agent v3)

- **Mode:** Guide. Giving a model verdict authority in an EU-AI-Act high-risk domain is a deliberate,
  risk-gated decision the owner made with the warnings visible. This mission ships both the graded
  router (v2) and the fully-autonomous agent (v3) behind compensating controls.
- **Objective:** let the model's judgement route autonomy (v2, code keeps the veto), then let the
  model choose its own skills and set the verdict (v3) - made safe by a sanctions legal floor, a
  deterministic shadow, a kill-switch, a bounded loop and an audit.

## Acceptance (met; v3 live-validated)
- v2 routing gate: `route_accuracy == 1.0` over `evals/autonomy.yaml`
  (`tests/test_eval.py::test_autonomy_routing_gate`); `tests/test_autonomy.py` pins the pure `route`
  rule and the agent end-to-end (acts alone on GO+low+small; escalates high/over-ceiling/NO_GO/
  ABSTAIN/kill-switch; never consults the model on a hard-flagged case).
- v3 offline: `tests/test_autonomous.py` pins the model-decides path, the sanctions floor
  (`test_sanctions_floor_overrides_a_model_go`, DELTA), the shadow divergence
  (`test_model_may_diverge_from_the_rules_and_it_is_logged`, GAMMA), and the bounded loop
  (`test_bounded_loop_abstains_if_the_model_never_decides`).
- Kill-switch: `app.py::decide_autonomous` raises when `AGENT_AUTONOMOUS` is off.
- Live smoke this session [verified: live run against the gateway, 2026-12]: ACME converged (model GO
  == shadow GO), DELTA converged to NO_GO (the model chose NO_GO itself; the sanctions floor was armed
  but did not need to fire), GAMMA DIVERGED (model ABSTAIN vs shadow NO_GO) and the shadow caught it.
  Temperature 0 still varies run to run - exactly why the model is never determinative.

## What was built
- `application/agent.py` (`AgentDecider`, v2) + `domain/rules.py::route` (the veto-then-judgement
  routing rule) + `application/advisory.py` (the concern it routes on).
- `application/autonomous.py` (`AutonomousCreditAgent`, v3): the tool catalog (`get_company`,
  `get_collective_procedure`, `screen_sanctions`, `submit_decision`), the bounded loop, the sanctions
  floor, the deterministic shadow, the audit record carrying `model/shadow/diverged/floor`.
- `infrastructure/litellm_agent.py` (`LiteLLMAgentLlm`: real function-calling via the gateway; errors
  fail safe to `LlmError`); `prompts.py::AGENT_SYSTEM`.
- `app.py`: `build_agent`, `build_autonomous_agent`, `decide_autonomous` (the kill-switch), the
  `AGENT_AUTONOMOUS`/`AUTONOMY_ENABLED` settings.

## What this teaches
The authority ladder and the controls that make each rung reversible: the model can route (v2) or even
decide (v3), but the sanctions floor, the shadow, the kill-switch and the audit keep it from being the
source of truth, and the divergence is the honest finding. See
[graded-and-full-autonomy](../../concepts/graded-and-full-autonomy.md). Reference ADRs AD4, AD5, AD6,
AD16.

## Deliverables
Decisions: AD4, AD5, AD6, AD16 (inline in architecture.md); this mission's
[decisions.md](decisions.md), [tutorial.md](tutorial.md), [exercises.md](exercises.md).

## Practice next
Do [exercises.md](exercises.md). Then re-run the autonomous smoke several times and record the GAMMA
divergence rate - turn "the model is not deterministic" into a number you can defend.
