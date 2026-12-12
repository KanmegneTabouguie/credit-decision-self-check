# MISSION-004 decisions

Non-trivial choices made while building the autonomy ladder. Each: problem -> choice -> why here ->
alternative -> trade-off -> when the alternative wins. Canonical ADRs (AD4, AD5, AD6, AD16) are inline
in [../../architecture.md](../../architecture.md); this is the mission-level reasoning.

## D1. The model may ROUTE autonomy, but never touch the FACTS (AD4)

- **Problem:** we want real bounded agency (the agent handles easy cases alone) without letting a model
  decide creditworthiness.
- **Choice:** `rules.route` lets the model's `concern` choose `agent_auto` vs `human_approval`, but the
  verdict stays `rules.decide`; `AgentDecider` only even asks the model for a concern on a grounded GO.
- **Why here:** routing is reversible and auditable; the facts verdict still equals the no-LLM pipeline
  (equivalence intact at v2).
- **Alternative:** let the concern adjust the verdict (e.g. a high concern downgrades a GO).
- **Trade-off:** our split means a model that is "worried" cannot block on its own - it escalates
  instead.
- **Alternative wins when:** never for the binding verdict in this domain; a concern adjusting the
  verdict is exactly the authority an Annex-III system must withhold from the model.

## D2. The sanctions floor overrides the model; nothing else does (AD16)

- **Problem:** in full-autonomy the model decides, but lending to a sanctioned party is illegal
  regardless of any judgement.
- **Choice:** `floor_applied = sanctions_hit and model_verdict is GO -> NO_GO`. It is the single
  override; the shadow never overrides.
- **Why here:** it is a compliance control, not a credit judgement, so it is defensible to keep it
  absolute while leaving the rest of the verdict to the model.
- **Alternative:** let the deterministic shadow override the model on *any* divergence.
- **Trade-off:** our choice means a model GO on an insolvent-but-not-sanctioned company is *not*
  overridden - only logged as a divergence.
- **Alternative wins when:** you are not actually doing "full autonomy" - if you want the rules to win
  every time, you want v2 (graded), not v3.

## D3. The deterministic engine runs in SHADOW, logging divergence, never overriding (AD16)

- **Problem:** how do you let the model decide and still know when it is wrong?
- **Choice:** `self._shadow.assess(request)` runs the full no-LLM engine every run; `diverged` and both
  verdicts go to the audit record; it does not change the outcome (except the floor).
- **Why here:** it turns the equivalence gate into a divergence monitor - you keep visibility without
  taking authority back from the model (which would make v3 a lie).
- **Alternative:** no shadow (cheaper, simpler).
- **Trade-off:** the shadow is a second full pass of the data-ports per run.
- **Alternative wins when:** the mode is off anyway; but if v3 is ever on, dropping the shadow removes
  the only honest signal that the model drifted (the live GAMMA divergence would go unseen).

## D4. A kill-switch, OFF by default, outside the agent (AD16)

- **Problem:** full autonomy must be trivially and reversibly disablable.
- **Choice:** `AGENT_AUTONOMOUS` defaults false; `app.py::decide_autonomous` raises before building the
  agent if it is off. v2 has its own `AUTONOMY_ENABLED`; both default off.
- **Why here:** the control lives at the composition root, not inside the agent, so disabling it cannot
  be argued around by the agent's own logic.
- **Alternative:** an internal flag the agent checks.
- **Trade-off:** the caller must know to set the env var; nothing runs autonomously by accident.
- **Alternative wins when:** never here - defence for an irreversible-adjacent capability belongs
  outside the thing being defended.

## D5. The bounded loop fails to ABSTAIN, not to a guess (AD5/AD16)

- **Problem:** a tool-calling loop can run forever or fail mid-way.
- **Choice:** `max_steps` (default 6); if the model never submits, `ABSTAIN` with `reason="max_steps"`;
  an `LlmError` breaks the loop to the same safe default.
- **Why here:** the fail-safe direction is always toward "a human looks", matching the whole project.
- **Alternative:** return the best decision gathered so far.
- **Trade-off:** a slow/looping model yields no decision rather than a partial one.
- **Alternative wins when:** a low-stakes, reversible task where a best-effort answer beats no answer -
  not credit.
