# Graded and full autonomy (the authority ladder v1 -> v2 -> v3)

#5 is the roadmap's first project to deliberately move the model up an authority ladder, and to make
every rung reversible. Each rung adds model authority and adds a compensating control.

## v1 - advisory (non-binding)

`application/advisory.py::AdvisoryLayer`. The model proposes a `concern_level` (low/medium/high) and
self-revises it (bounded Reflexion). It is **structurally contained**: the opinion is never passed
into `rules.decide`, so it cannot change the verdict. OFF by default; querying it while off raises a
documented `AdvisoryParkedError` (never a silent empty). `tests/test_advisory.py` pins containment
(`test_containment_concern_never_changes_the_verdict`) and the parked-off behaviour.

## v2 - graded autonomy (the model routes; code keeps the veto) - AD4

`application/agent.py::AgentDecider` + `domain/rules.py::route`. Now the model's `concern` is allowed
to *route* (decide who acts), but never to touch the *facts*. The routing rule, in order:

1. kill-switch off -> `human_approval` (reason `autonomy_disabled`);
2. verdict not `GO` -> `human_approval` (reason `verdict:NO_GO` / `verdict:ABSTAIN`; the agent cannot
   self-handle NO_GO or ABSTAIN);
3. exposure over the ceiling -> `human_approval` (reason `exposure_over_ceiling`);
4. no concern computed -> `human_approval` (reason `no_risk_judgement`);
5. concern not in `auto_allowed_concerns` (high) -> `human_approval` (reason `concern:high`);
6. else -> `agent_auto` (reason `auto:low` / `auto:medium`; provisional, reversible, audited).

The code keeps two vetoes the model can never override: the hard-flag/verdict veto and the exposure
ceiling (`data/credit_policy.json`). `AgentDecider.decide` only consults the model's concern on a
grounded `GO`; on a hard-flagged case the model is never asked
(`test_agent_escalates_hard_flag_without_consulting_model`). The full routing table is pinned by
`evals/autonomy.yaml` + `tests/test_eval.py::test_autonomy_routing_gate` (route accuracy = 1.0) and
`tests/test_autonomy.py`.

## v3 - fully autonomous (the model chooses skills AND sets the verdict) - AD16

`application/autonomous.py::AutonomousCreditAgent`. A bounded tool-calling loop: the model is given a
tool catalog (`get_company`, `get_collective_procedure`, `screen_sanctions`, `submit_decision`) and
loops, gathering then finalising. This is the genuine agentic flip - the model decides. It is only
defensible because of four compensating controls, all in code:

1. **Kill-switch (`AGENT_AUTONOMOUS`, OFF by default).** `app.py::decide_autonomous` raises if the
   flag is off: "autonomous agent is OFF ... kill-switch engaged". The code-decides workflow stays the
   default gate.
2. **Sanctions legal floor.** `floor_applied = sanctions_hit and model_verdict is GO` ->
   `final_verdict = NO_GO`. This is a *compliance* control, not a credit judgement: lending to a
   sanctioned party is illegal, so the floor stays regardless of what the model thinks. It is the one
   thing that overrides the model. `test_sanctions_floor_overrides_a_model_go` pins it (a scripted
   model GO on DELTA becomes NO_GO).
3. **Deterministic shadow.** `self._shadow.assess(request).verdict` runs the full no-LLM engine in
   parallel, every run. It logs `diverged = model_verdict is not shadow_verdict` to the audit record
   but **never overrides** (except via the floor). The equivalence gate from v1/v2 degrades here to a
   *divergence monitor*.
4. **Bounded loop + audit + prompt identity.** `max_steps` (default 6) -> if the model never submits,
   `model_verdict = ABSTAIN`, `reason = "max_steps"` (`test_bounded_loop_abstains...`). Every run is
   audited; every LLM call carries the prompt identity (`AGENT_SYSTEM.identity()`).

## The honest live finding (why the model is never determinative)

On a live smoke run against the real gateway this session [verified: live run, 2026-12]:

| Query | model | final | shadow | diverged | sanctions_floor | steps |
|-------|-------|-------|--------|----------|-----------------|-------|
| ACME SAS | GO | GO | GO | no | no | 3 |
| GAMMA SAS | ABSTAIN | ABSTAIN | NO_GO | **yes** | no | 6 |
| DELTA SA | NO_GO | NO_GO | NO_GO | no | no (armed) | 3 |

- **ACME converged** - model `GO` == shadow `GO`.
- **DELTA converged to NO_GO** - the model chose `NO_GO` itself (DELTA has a sanctions hit). The
  sanctions floor was armed but did not need to fire, because the floor only triggers on a model `GO`.
- **GAMMA DIVERGED** - the model returned `ABSTAIN` (after 6 steps) while the shadow said `NO_GO`
  (GAMMA is in an active collective procedure). The shadow caught it; the divergence was logged. The
  divergence here was in a safe direction (both are non-GO, so no credit is extended), but it is still
  a divergence worth surfacing.

GAMMA is the point of the whole mission: at temperature 0 the model still varies run to run (an
earlier run of the same case converged to NO_GO in 3 steps), so it cannot be the source of truth. The
offline test that mirrors this is `test_model_may_diverge_from_the_rules_and_it_is_logged` (there the
scripted model says `GO`, shadow `NO_GO`, `diverged=True`, not overridden). The finding is not "the
agent works"; it is "the shadow + floor + kill-switch make a drifting model safe to run, and visible
when it drifts".

## EU AI Act framing

Credit scoring is high-risk (Annex III). Giving a model verdict authority is a deliberate, risk-gated
owner decision made with the warnings visible: oversight (HITL on everything the agent does not
self-clear; the floor; the kill-switch), traceability (the audit record with model/shadow/diverged),
and reversibility (every rung is a flag that defaults OFF). The design does not claim conformity; it
claims it does not contradict it (architecture.md section 8).

## Where to look
`application/advisory.py`, `application/agent.py`, `application/autonomous.py`, `domain/rules.py`
(`route`), `infrastructure/litellm_agent.py`, `app.py` (`build_agent`, `build_autonomous_agent`,
`decide_autonomous`), `data/credit_policy.json`, `tests/test_advisory.py`, `tests/test_autonomy.py`,
`tests/test_autonomous.py`. Decisions: AD4, AD5, AD6, AD16.
