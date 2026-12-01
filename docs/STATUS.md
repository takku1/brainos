# BrainOS — Current Status

## Current Phase

2.0 greenfield rebuild (ADNE). 1.x preserved read-only at
`Z:\brainos-old`; nothing in this tree imports it.

## Active Focus

Slice-1B-C checkpoint COMPLETE with recorded protocol deviations
(developmental evidence, not exact prereg compliance; QUAL sealed).
Routing complementarity contradicted as a general property: all five
control envs FAIL the four-gate rule, asymmetry B1/B2/B5/B6 stay
redundant, B3 imposed masking creates directional diversity that B4
equalization erases. Slice E3 checkpoint COMPLETE (QUAL sealed):
compositional bilinear interfaces are unit-verified but show no
deployable advantage under full views — product F-C 0.117 vs F0
0.121, overlap F-C 0.086 vs F-E 0.080; all four E3 gates FAIL. The
binding constraint is who sees what, not the combination operator.
Next: masked-view representation exchange (registered follow-up),
then E4 peer teaching. E4 DONE: Forest.teach() with matched
control transfers under asymmetric histories (14/20 taught trials,
mean developmental index ~0.22) and correctly reports control under
symmetric training. Next: E5 internal rewiring + masked-view
representation exchange (the composition decider). Intent-0
vertical slice BUILT in demo/ only (prereg doc 21, env + loop +
arms A-E, tests/test_intent0.py; src/ untouched): intent persists,
all actions permit- and budget-gated, effects reconciled, held-out
phase trains nothing. First evidence (seed 7, matched 8M caps):
train availabilities A .843 B .821 C .879 D .800 E .850; held-out
A .847 B .810 C .869 D .784 E .835. E beats D on both phases but
spends ~3x D; no arm near the .99 target. Engineering gates pass.
Intent-0.1 DONE (doc 22, results/intent01/): trigger audit says all
development is schedule/local-gain driven, never intent-driven.
Frontier (C/D/E, ceilings 0.1-8M, seeds 7/11, fresh seals 9011/12,
blocked ticks count as unserved): C wins everywhere at 88k spend
(~0.87 held-out); D plateaus ~0.80 at 1.4M; E reaches 0.80-0.84
only at 4M+ (~47x C). Ablation @8M: gap carried by growth
(E-growth .862/.810 vs D .790/.806); edges neutral-to-negative,
teaching exactly D. Growth mostly loses to its train-only control;
teach mostly skipped-unaffordable. Diagnosis: lag-1 tracking fails
at regime shifts (B), tiny nets underfit (D RMSE ~14-49 units),
abstain never fires (cells overconfident). Taught trials followed
by +0.056 mean next-block intent delta (n=3, exploratory).
Verdict: development alongside intent, currently not worth its
compute; the V(m|s,g) selector is the P2 design target.
Analytical round (doc 28): break-even/myopic-gate/coverage derivations with numeric checks, Pareto comparison, M0 preservation rules; protocol still unfrozen.
Goal-0 priority (doc 35, candidate): endogenous goal formation ahead of M1; G0–G4 ladder with G1 baseline and G2 target; reactive-only scope; no implementation, no freeze.
Goal-0 pressure test (doc 36): explanation format with predictions/contradictions; belief/action split; measured identifiability with named overlaps; activation trade-offs quantified; headroom sweep (h=2.0 reaches 0.977, not 0.99); infeasibility rule; G2/G3 boundary. Verdict: CONDITIONALLY READY — freeze vote needs parameter decisions only.
Observatory round (doc 23 records the minimal-origin hypothesis,
review only): stale "not implemented" text corrected to
engine-capable-but-unwired vs truly absent (net spawning); Intent-0
runs as a live selectable environment with outcome, deficit,
blocked ticks, spend, an unexecuted monolithic reference, and
per-cell deployment share — "intent contribution unknown" stated
where unmeasured; N3 analysis: fewest slots (floor+rank scheduler
deprioritizes it), solo probe competitive, lift 0 on edges, no
retirement path wired in the live loop. Timeline split into
synchronized lanes; feed aggregates consultation chatter and labels
every developmental decision with its scheduled/local trigger.
Goal-0 protocol v1 FROZEN (doc 37, 2026-12-01): 48 balanced
episodes, G0/G1/G2/random/oracle arms, fresh seals 9021/9022,
split formation/resolution verdicts. This is now the next
implementation target; M1 stays candidate (doc 27) behind it.
Relational learning track renumbered 30→38 in the docs overhaul
(it was an uncommitted duplicate 30); docs 00/40–45 added:
index, module map, results catalog, demo guide, glossary,
developer guide, research frontier. Start at docs/current/00-index.md.

## Architecture Summary

One package (`src/brainos`) holds the trusted kernel (journal,
operation-bound authority, atomic hold/charge/release budgets) and
the ecology (cells, evidence-gated edges with revalidation, deadline
scheduler, valuation). Cells keep persistent state; allocation ranks
validated improvement per flop (rho, sign-fixed) with GainPerCost as
the magnitude diagnostic beside the binary Thompson baseline. Routing
is label-blind by construction; the oracle is a labeled bound only.
A demo observatory (`demo/`) exposes competence, utility, retention
and governance instruments over the validation probe.

## Key Decisions

- Single design, not parallel systems: Taxis math lives in
  `valuation.py` as pure helpers called by the scheduler and
  lifecycle — no separate controller, runner, or ledger.
- Structural compatibility universal; representational compatibility
  learned per edge; functional compatibility earned by evidence.
- Oscillatory coordination is an optional regulatory experiment
  (slice 5), never the semantic substrate.
- 1B-R established: reserve-before-compute everywhere; rollback keeps
  expenditure; recurrences serve fresh observations (salted); mask
  penalty is L1 on gains; edge init is hash-stable; permits bind
  operation; losers keep deadlines; measurement rides a declared
  budget, always reported.
- Contribution-aware selection, never global fitness: a cell earns
  sunlight by improving the system, teaching, redundancy, or rare
  knowledge — not by solo benchmark score.
- Stdlib-only kernel; no model payloads tracked.
- REJECTED precision-as-currency (starvation paradox: confused cells
  need compute most); currency is marginal productivity, precision an
  input. Stationary bandit guarantees do not transfer to the
  ecology; Thompson is heuristic + canopy gaps. Rejected
  humanoid-first (confounds); forest ecology first, embodiment after.
  Novelty and failure-lead-time claims held as unverified. See
  docs/current/03-alternatives.md.
- Store hygiene from live data (200MB live.db, ~170k terminal
  holdings, ~12k dead permits): indexes on records(kind) and
  effects(state); terminal holdings and revoked/expired permits are
  removed only by explicit reclaim (engine methods + observatory
  operator op), never inline, so audit math and refusal semantics
  are untouched. Journaled events are never deleted.
- Transaction batching integrated (re-entrant store join, one
  commit per train slot and per experiment tick; teach/growth
  explicitly unbatched; no intent caching — caps re-read live).
  synchronous=FULL kept. Failure-semantics gate green (8 tests),
  full suite green, Intent-0 evidence bit-identical, harness
  16.86s -> 2.69s (chili fits, report + notes in TEMP i01checks).
  Frozen for the Intent-0.1 frontier at 9b2b564 (linkage fix
  included; no frontier evidence existed before it).
- Three costs, kept separate: cognitive (flops — the scientific
  budget, unchanged by this work), governance (authorization,
  accounting, journaling, persistence — reduced by batching),
  physical (wall time, memory, energy — measured, never conflated
  with flop budgets). Wall-clock speedups must never silently
  change the experimental resource model.
- Reclaim exercised on a copy of live.db (2026-12-01): chain verified,
  global invariant balanced before and after, all per-root audits
  balanced, 170,633 holdings + 12,139 permits removed, chain
  re-verified. Deletion alone did not shrink the file (203MB before
  and after); VACUUM on the copy reduced it to ~134MB. Live DB untouched.

## Deprecated / Legacy

- `Z:\brainos-old` full 1.x tree (34 specs, taxis runners, results,
  model payloads): reference only.
- Fixed capability vectors, static contracts, task-centric execution
  as primary abstraction: replaced by cells + edges + lifecycle.

## Last Updated

2026-12-01
