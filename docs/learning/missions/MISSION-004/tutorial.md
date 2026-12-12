# MISSION-004 tutorial: run and understand the autonomy ladder

Reproduce v2 (graded) and v3 (fully-autonomous) from a clean environment, offline first, then explain
the safety controls. Detailed enough to do without an AI agent.

> Safety: v3 gives a model verdict authority in a high-risk domain. Keep `AGENT_AUTONOMOUS` OFF unless
> you are deliberately exercising it; never put secrets in the repo or in printed output.

## Prerequisites
- Python with `uv`; this repo cloned; `uv sync`.
- For the live LLM parts only: a LiteLLM gateway URL + key in a gitignored `.env`
  (`LITELLM_BASE_URL`, `LITELLM_API_KEY`, `LITELLM_MODEL_TIER`). The offline tutorial needs none.

## Step 1: run the whole offline gate
```
uv run pytest -q
```
Expected: green, including `tests/test_eval.py` (verdict + autonomy routing), `tests/test_autonomy.py`
(v2), `tests/test_autonomous.py` (v3), all offline over fixtures + scripted LLMs.

## Step 2: read v2's routing rule in one place
Open `domain/rules.py::route`. It is six ordered checks, veto first:
kill-switch -> verdict!=GO -> over-ceiling -> no-concern -> concern-not-allowed -> else `agent_auto`.
Confirm with `tests/test_autonomy.py::test_route_*` that each reason string matches
(`autonomy_disabled`, `verdict:NO_GO`, `exposure_over_ceiling`, `no_risk_judgement`, `concern:high`,
`auto:low`). Key insight: the model's concern is only consulted *after* the code vetoes pass.

## Step 3: watch v2 escalate a hard flag without asking the model
`tests/test_autonomy.py::test_agent_escalates_hard_flag_without_consulting_model` (GAMMA, active
collective procedure): the outcome is `human_approval`, and `concern_level is None` - the advisory was
never called because the verdict was already NO_GO. Trace it in `application/agent.py::decide`: the
`if ... assessment.verdict is Verdict.GO` guard is why.

## Step 4: run v3 offline and read the four controls
`tests/test_autonomous.py` is the readable spec. For each test, find the control in
`application/autonomous.py`:
- `test_model_decides_go_when_clean` (ACME): the model's GO stands; shadow also GO; `diverged=False`.
- `test_sanctions_floor_overrides_a_model_go` (DELTA): `floor_applied=True`,
  `assessment.verdict is NO_GO` - the floor is the only override.
- `test_model_may_diverge_from_the_rules_and_it_is_logged` (GAMMA): model GO, shadow NO_GO,
  `diverged=True`, NOT overridden (only the floor overrides).
- `test_bounded_loop_abstains_if_the_model_never_decides`: `max_steps` exhausted -> ABSTAIN,
  `reason="max_steps"`.

## Step 5: prove the kill-switch
In code (no LLM needed), call the composition root with the flag off:
```
AGENT_AUTONOMOUS=false uv run python -c \
"from credit_decision_self_check.app import decide_autonomous; print(decide_autonomous('ACME SAS'))"
```
Expected: `RuntimeError: autonomous agent is OFF (AGENT_AUTONOMOUS=false); kill-switch engaged`.

## Step 6 (optional, live): the honest divergence finding
With a LiteLLM gateway configured and `AGENT_AUTONOMOUS=true`, run the autonomous agent against ACME,
DELTA and GAMMA and read each `AutonomousOutcome`. The smoke run this session saw ACME converge, DELTA
converge (the model chose NO_GO itself), and GAMMA diverge (model ABSTAIN vs shadow NO_GO), at
temperature 0. Re-run a few times: GAMMA may land differently run to run (an earlier run converged to
NO_GO). That variance is the lesson - the shadow + floor are why it is safe to run a non-deterministic
decider.

## Verification checklist
- `uv run ruff check . && uv run mypy && uv run pytest -q` green.
- You can name, for each v3 test, which line in `autonomous.py` enforces it.
- The kill-switch raises with the flag off; nothing runs autonomously by accident.

## Common mistakes and recovery
- **"The shadow should have blocked GAMMA."** No - in v3 only the sanctions floor overrides. The shadow
  *monitors*. If you want the rules to win every time, use v2 (`AgentDecider`), not v3.
- **Autonomy seems to do nothing.** Both `AUTONOMY_ENABLED` (v2) and `AGENT_AUTONOMOUS` (v3) default
  OFF; everything escalates to a human until you opt in.
- **A live run gives a different verdict than last time.** Expected at temperature 0; that is why the
  model is never determinative. Read the audit record's `diverged` field.
