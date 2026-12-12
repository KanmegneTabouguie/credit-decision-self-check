# MISSION-004 exercises

Three exercises with measurable acceptance criteria. Solutions are at the end; try first. All can be
done fully offline.

## Exercise 1 (Beginner): prove the v2 veto beats the model

Using `tests/test_autonomy.py` as a model, drive `AgentDecider` with a scripted advisor returning
`low` concern, on a company that has a hard flag (GAMMA SAS, active collective procedure), with a small
exposure.

**Acceptance:** the route is `human_approval`, `outcome.concern_level is None` (the model was never
consulted), and `outcome.assessment.verdict is NO_GO`. State in one sentence *why* the model is not
consulted here (point at the guard in `application/agent.py::decide`).

## Exercise 2 (Intermediate): show the sanctions floor is the only override

In `tests/test_autonomous.py` style, script the agent so the model submits `GO` for a company with a
sanctions hit (DELTA SA), then separately for a company in an active collective procedure (GAMMA SAS).

**Acceptance:** for DELTA, `sanctions_floor_applied is True` and `assessment.verdict is NO_GO`; for
GAMMA, `diverged is True`, `sanctions_floor_applied is False`, and `assessment.verdict is GO` (the
model's call stands, not overridden). Explain in one sentence why GAMMA is *logged* but not overridden
while DELTA *is* overridden.

## Exercise 3 (Advanced): diagnose a drifting autonomous agent

A reviewer reports that the autonomous agent returned `NO_GO` for GAMMA on one run and `ABSTAIN` on
another, both at temperature 0, and asks "is the agent broken?".

**Acceptance:** (a) say where you would look to confirm what happened (the audit record's
`model=.. shadow=.. diverged=..` string written in `autonomous.py`); (b) explain why temperature 0 is
*not* determinism and why this is expected, not a bug; (c) name the control that makes this safe to run
anyway and the control that would have forced NO_GO if GAMMA had been *sanctioned*; (d) state why
"turn up determinism" is the wrong fix and what the right posture is (the model is never determinative;
the shadow + floor + kill-switch are the controls).

---

## Solutions

**1.** `AgentDecider.decide` only requests a concern inside `if self._autonomy_enabled and
assessment.verdict is Verdict.GO`. GAMMA's verdict is `NO_GO` (hard flag in `rules.decide`), so the
branch is skipped, `concern` stays `None`, and `route` returns `human_approval` with reason
`verdict:NO_GO`. The model is not consulted because the code veto already decided; asking the model
could only add noise, never authority. See `application/agent.py`, `domain/rules.py::route`.

**2.** DELTA: `floor_applied = sanctions_hit and model_verdict is GO` is true, so `final_verdict` is
`NO_GO`. GAMMA: no sanctions hit, so no floor; the shadow (NO_GO) disagrees with the model (GO), so
`diverged` is logged, but the shadow never overrides. The difference is that the sanctions floor is a
*legal/compliance* control (lending to a sanctioned party is illegal), which is absolute; the shadow is
a *monitor* in v3, because v3's whole premise is that the model decides. See
`application/autonomous.py` (the `floor_applied`/`shadow_verdict` block) and
[graded-and-full-autonomy](../../concepts/graded-and-full-autonomy.md).

**3.** (a) Look at the `AuditRecord.reason` written in `autonomous.py`:
`"autonomous model=.. shadow=.. diverged=.. floor=.."` - it records exactly what the model decided, what
the rules would have decided, and whether they diverged, for each run. (b) Temperature 0 lowers but
does not eliminate sampling variance, and tool-calling introduces path variance (the live GAMMA run
took 6 steps and abstained where an earlier run took 3 and said NO_GO); so a non-deterministic decider
can legitimately land on different verdicts across runs - this is the designed-for reality, not a
defect. (c) The **deterministic shadow** makes it safe to run (the divergence is visible and logged)
and the **kill-switch** makes it reversible; if GAMMA had been *sanctioned*, the **sanctions legal
floor** would have forced NO_GO regardless of the model. (d) "Turn up determinism" is wrong because the
model is intentionally never the source of truth - you do not fix a monitored, floored,
kill-switchable model by trusting it more; you keep the controls and, if you need the rules to win
every time, you run v2 (graded autonomy) instead of v3.
