# Operational Intent & Autonomous Niches (doc 58)

Historical vocabulary below is clarified by
[145](145-purpose-drives-goals-and-intentions.md) and ADR 0022. In current usage,
an intention is an adopted commitment, not necessarily self-generated; selecting
an action alone does not establish it. The original audit and fixture results
remain historical evidence under their original definitions.

## 1. Terminology (settled)

Purpose (why the organism exists) > Objective (outcome sought) >
Intent (a cell's CURRENTLY SELECTED objective/course of action) >
Activity (operation actually executing). Competence (demonstrated),
Worldview (locally available observations/knowledge/relationships),
Authority (permitted operations — competence never grants it),
Contribution (measured marginal purpose value; UNKNOWN until
measured, and unknown contribution never implies unknown activity).

## 2. Intent audit of existing source

| Structure | Represents | Intent? |
|---|---|---|
| goal0_seq accumulator/posterior/resolution | objective selection from executed evidence | YES — closest core intent: deficiency -> investigate -> select resolution, journaled |
| Forest slot allocation (rho/GainPerCost) | activity scheduling by measured gain | NO — follows ranking; no selected objective record |
| Forest teach/growth trials | candidate ops with matched controls + verdicts | PARTIAL — developmental decisions with evaluation, no intent record |
| Lifecycle dorm/wake/retire | governed state transitions | authority/activity only |
| Scheduler/Cell (runtime) | tick execution | activity only |
| demo tasks UCB | task selection by skill | activity selection, success-objective only |
| demo creation/devops proposals | need, votes, curriculum, outcome | PARTIAL — developmental intent traces (demo) |
| Intent-0/0.1 envs | application contract (external task) | NOT cell intent (user-prompt sense) |

Missing for cell-level operational intentionality: a structured
per-cell record {objective, evidence, expected outcome, authority,
activity, expenditure, outcome, retention} attached to actual
execution — specified in §3, prototyped as fixture intent traces.

## 3. Cell operational state / observability spec

Per cell, from execution records only (no fabricated narrative):
functional identity (formed, retrospective), current intent
(selected objective + trigger evidence), current activity,
local worldview (direct signals; via-neighbour signals;
unavailable — three distinct states), relationships (provider/
consumer with measured benefit or UNKNOWN), developmental
economics (expenditure metered; marginal contribution UNKNOWN
until a with/without measurement exists), authority scope.
Inspector reorganizes around these; mechanical fields remain
available but secondary.

## 4. Developmentally bounded agency (proposal)

Cells decide from local state s_i=(theta, beliefs, objective,
competence, resources): worldview updates from direct
observations + retained knowledge + incoming messages; actions
selected from the AUTHORIZED set only. Lane discipline: a cell
needs deep local knowledge and thin global awareness; outside
its competence it may consult, investigate, learn, or transfer
— never silently act. Niches are revisable (reprogramming via
suspend/reactivate/reallocation), never permanent assignments.

## 5. Autonomous niche fixture — results

Fixture: demo/autonomous_fixture.py (6 seeds, fixed pop, intent
traces in report). Separable: A solo 0.247, B task-conditioned
solo 0.231, C identical 0.232, D random 0.185, E assigned
0.040, F learning-progress 0.125±0.134, G usefulness 0.214,
H combined 0.167. Verdicts:
- Autonomous allocation: PARTIAL. Learning-progress (F) closes
  over half the gap from identical (0.232) toward assigned
  (0.040) and differentiates (D 0.039) — but variance is huge:
  some seeds herd/collapse. Not yet approaching assigned.
- Usefulness (G) FAILS as specified: population-deficiency
  scores make every cell chase the same regime (D 0.001).
  Marginal usefulness must be relative to what OTHERS already
  cover, not raw deficiency — recorded as the design flaw.
- Task ambiguity is NOT the solo explanation: context (B)
  barely helps (0.231 vs 0.247). One-block interference probe
  shows no sequential forgetting (−0.009); gradient-alignment
  measurement remains the open instrument before claiming
  interference causally (doc direction §6).
- Controls behave: homogeneous/entangled — no autonomous arm
  beats identical, and differentiation is correctly ~0.

## 6. Next gate

Fix G's herding (usefulness = deficiency MINUS population
coverage, i.e. marginal), stabilize F (bounded exploration +
anti-herding), then re-run with gradient-alignment logged per
cycle. Only if autonomous approaches assigned does peer
influence on allocation (doc §10) get its fixture. Intent
traces from F/G/H are the observability prototype for §3.
