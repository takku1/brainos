# BrainOS — Current Status

## Current Phase

2.0 greenfield rebuild (ADNE). 1.x preserved read-only at
`Z:\brainos-old`; nothing in this tree imports it.

## Active Focus

Slice-1b checkpoint COMPLETE, stopped per protocol (no QUAL).
1A replicated on seeds 21–23 (ordering + specialization hold).
Primary 1B question REFUTED for output-mixing consultation:
C-E ≡ C, F-E ≡ F0 ≡ F-R, F-P (capacity) wins outright; gate
promoted 16/16 (too permissive); population errors correlate
0.68–0.88 so nothing complementary exists to share. Next for
review: gate redesign (margin + capacity-matched baseline) and
composition vs consultation as the 1C candidate.

## Architecture Summary

One package (`src/brainos`) holds the trusted kernel (journal,
authority, budgets) and the ecology (cells, trainable edges,
scheduler, valuation, lifecycle). Cells keep persistent state and run
at native timescales; edges are trainable adapters with uncertainty
and usefulness; semantic and regulatory traffic ride separate planes;
teaching and lifecycle decisions are priced by marginal contribution,
selected with Thompson sampling so idle arms can still be discovered.

## Key Decisions

- Single design, not parallel systems: Taxis math lives in
  `valuation.py` as pure helpers called by the scheduler and
  lifecycle — no separate controller, runner, or ledger.
- Structural compatibility universal; representational compatibility
  learned per edge; functional compatibility earned by evidence.
- Oscillatory coordination is an optional regulatory experiment
  (slice 5), never the semantic substrate.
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

2026-11-30
