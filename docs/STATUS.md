# BrainOS — Current Status

## Current Phase

2.0 greenfield rebuild (ADNE). 1.x preserved read-only at
`Z:\brainos-old`; nothing in this tree imports it.

## Active Focus

Slice-1B-R checkpoint COMPLETE, stopped per protocol (no QUAL).
All 11 validity + governance defects repaired with failing-first
regressions (50 tests green); 1A/1B rerun on dev seeds, two init
replicates. Deployable routing shows no systematic edge-arm gain
(F-E ≡ F0 holds honestly); margin gate + revalidation retain 12–15
edges with small-but-positive removal utility; signed error
correlation 0.83–0.92 confirms the complementarity gap is real;
allocation sign fixed (Herfindahl now ≈ uniform). Next for review:
conditions for complementarity — NOT composition, NOT 1C.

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

## Deprecated / Legacy

- `Z:\brainos-old` full 1.x tree (34 specs, taxis runners, results,
  model payloads): reference only.
- Fixed capability vectors, static contracts, task-centric execution
  as primary abstraction: replaced by cells + edges + lifecycle.

## Last Updated

2026-12-01
