# BrainOS — Current Status

## Current State

BrainOS 2.0 is a research program in resource-bounded
developmental intelligence (README), currently implemented as
ADNE: one package (`src/brainos`) with a trusted kernel
(journal, operation-bound authority, atomic hold/charge/release
budgets, one governed-operation primitive) and an ecology (cells,
evidence-gated edges, deadline scheduler, valuation by marginal
productivity) plus a cognition layer (Goal-0 loop, research
service), split into
`kernel/`, `ecology/`, `cognition/`, `app/`, `experiments/` with
flat names resolved by one alias finder (doc 57). 1.x is
preserved read-only at `Z:\brainos-old` and never imported.
The forest, intent, and minimal-origin lines are measured and
closed; Goal-0 (endogenous goal formation) is the open line.
Start at [00 Index](current/00-index.md).

## Roadmap

Next framework (proposed, not validated): [99 Discovery, competence and mentored functional fission](current/99-discovery-competence-mentored-fission.md), gates D0–D6.
Evidence so far ([doc 100](current/100-evidence-doc99-d0-d1.md)): D0 passed; D1 partial (useful induced concepts, ARI 0.69). D3 needs a richer observation space; D2 is next.

Communication Rev2 (root proposal): G0 audit and source review in [doc 101](current/101-communication-rev2-audit-and-review.md); minimal governed transport `src/brainos/ecology/exchange.py` passes G1–G3 and G4 is reported in [doc 102](current/102-evidence-communication-slice-g1-g4.md) (reuse halves cost when stable, is clearly harmful under drift; exchange equals an ordinary cache on quality). [Doc 103](current/103-evidence-communication-freshness-directory-live.md): freshness (age-only re-query is too blunt; a verification probe cuts drift damage from +0.178 to +0.045), a learned expertise directory (G5; held-out: a third less error than random at equal cost, survives expert rotation), and live research deliveries now travel as governed messages with lineage (G6, read-only; training unchanged). Mentorship, archival recall and cell-to-cell requests remain open.

P0 correctness track: [97 Cross-system correctness and liveness audit](current/97-cross-system-correctness-audit.md).
Shared trial progress, fair admission, observer purity, lifecycle references,
fault recovery, research epoch guards and native clock validation have targeted
regressions and stateful/metamorphic coverage. **Full Observatory continuation
equivalence and global atomic dependency reconciliation remain open**; passing
bounded tests is not indefinite-liveness certification. The live store/source
baseline is preserved under `results/correctness-audit-20261201/`.

The supplied root `BrainOS_Cumulative_Cognitive_Architecture_Rev3.html` is now
reconciled with the implementation in [doc 95](current/95-rev3-execution-consolidation.md),
with a [primary-source gap review](current/96-rev3-primary-research-gap-review.md).
The opt-in activity path uses the existing Runtime/Scheduler/cell registry,
binding-local working state, immutable inputs, version-checked staged updates,
and durable kernel job receipts. `demo/rev3_execution.py` exercises scripted
raw operations in serial/interleaved controls with observer-count invariance.
This is an engineering foundation, not unified Forest/Organization development
or evidence of autonomous research. No live Observatory migration was made.

Endogenous Epistemic Development now has an experimental acquisition foundation
([doc 93](current/93-endogenous-epistemic-development.md)). Generic source/action
learning is in `src/brainos/cognition/acquisition.py`; governed primitive
registration is in `src/brainos/capabilities/primitives.py`. The simulated estate,
its observations and interventions remain in `demo/discovery/`, with a separate
`demo/epistemic_development.py` runner. This preserves the existing cyber benchmark.
Problem discovery, research-method invention and emergent specialization remain
unproved; the initial source channel and tabular learner are engineering controls.

[52 Unified core roadmap](current/52-unified-core-roadmap.md)
is the integration plan (parallel tracks per Gate A review:
cognitive research × runtime engineering). [53 Gate A
audit](current/53-gate-a-audit.md): CONDITIONAL PASS — kernel
sound, demo division/prune gaps documented and gated.
[54 Closure + certification](current/54-gate-a-closure-certification.md):
Gate A CLOSED (fail_cost accounting, `fund`, `structure.py`,
episode permit, Table A fidelity, persistence fixture green).
[55 Readiness](current/55-goal0-readiness-manifest.md) froze
the experiment (fresh seeds 200–279, calibration recorded).
[56 Evidence](current/56-evidence-goal0-science.md): formation
PASS (G2>random +0.45, G2>G1 +0.30, controls clean, W-flat);
developmental success NOT passed (task −0.035) → formation-only.
Gate C scoped wiring green (`demo/governed_ops.py` + tests).
Cyber is the first application ecosystem, not core architecture.

## Immediate Next Action (Rev3, docs 81/82)

Rev3 spec accepted: F1 multi-unit governance, F2 finite-pool strict mode,
F3 lineage-aware pooling, F4 perf caches, F5 tooling gates — then phases
1–4. Goal-0 science has run (doc 56: formation-only). Fresh seeds
200–279 are spent; any further Goal-0 round needs a new manifest
and calibration at the post-refactor `goal0_seq` hash (doc 57 —
never regenerate the old one). Open decisions: (a) next Goal-0
round vs closing the line, (b) Gate B onward per doc 52, (c)
application track: build on doc 60's coordination SUPPORT and
doc 66's specialization result, (d) cumulative track: docs 84/85 done; next is a relative,
continuing check for non-plastic inheritance (capped copies pass a
one-shot check) and crediting the check step, fresh seeds + prereg,
(e) epistemic track: cut change-detection false alarms
(sequential test, calibrated on separate seeds) and test the VOI
gate where low-value questions exist (doc 70). Observatory data
was reset for a fresh live run after the overhaul. Seeds 31–110
and seals 9021/9022 stay out of any tuning.

## Track G — Spiral recurrent primitive (separate line, in progress)

Primitive in `src/spiral/` (framework), benchmark app in `demo/spiral_bench/` (kernel never imports either; venv at
`.venv`, CUDA). Question: is a learned norm-preserving rotation with
radial + excitation feedback a useful recurrent primitive vs GRU/LSTM?
Doc 88 = design (guarantees proved + tested). Phases 0–2 done (cell,
13 mechanics tests, baselines, generators A–D, runner, sweeps); Phase 3
smoke running. Final seeds 500–504 sealed until the Phase 5 prereg.
No usefulness claim yet.

Continuation check: the 5-node Phase 3 probes have no admissible training
tables: validation/test exclusions cover all 24 single cycles. Their empty
logs are not learning failures. The generator now rejects exhausted splits;
small feasible spaces are sampled exactly and cached. The completed 10-node
GRU run (12,000 updates) scored 0.141/0.104/0.092 across the three hop bands.
A fresh 8-node GRU diagnostic (seed 3, 1,500 updates) scored
0.125/0.109/0.121, with one-hop accuracy 0.141 (chance 0.125).
See [continuation evidence](current/89-spiral-continuation.md).
Phase 3 remains open; no pilot or final comparison is justified yet.

The dedicated one-hop gate is now set up and passed: eight-node GRU,
2,000 updates, seed 4, 1,039 disjoint held-out tables at every start.
One-step accuracy is 100%; one hop plus 31 hold steps is 99.904%, vs
12.5% chance and a 100% lookup oracle. Run `spiral_bench.probe` per
`demo/spiral_bench/README.md`. This establishes baseline lookup/retention
learnability, not multi-hop competence or a Spiral advantage.

Fixed-hop follow-up (same seed/split, 2,000 updates, 32 steps): GRU k=2
74.013%, k=3 25.866%, k=4 60.912%; every oracle 100%, all below the 90%
gate. Outputs: `results/spiral/fixed_hop_gate_v1/`. Composition gate remains
unpassed; five focused pointer tests pass. See continuation evidence for
controls, limitations and the next discriminating diagnostic.

## Demonstrated Findings

- Allocation by marginal productivity beats fixed scheduling
  (1A/1B-R, docs 05/09); the monolith forgets (1.39×), the
  population does not.
- Routing complementarity is contradicted as a general property:
  all five 1B-C control environments FAIL the four-gate rule;
  diversity is imposed by masking (B3), erased by equalization
  (B4), never discovered under symmetric conditions (doc 13).
- Composition (bilinear, E3) is unit-verified but shows no
  deployable advantage under full views — all four gates FAIL
  (doc 17). The binding constraint is who sees what.
- Peer teaching (E4) conditionally passes: 14/20 taught under
  asymmetric histories (~0.22 developmental index), correctly
  absent under symmetric training (doc 19).
- Intent-0/0.1: the EWMA monolith (arm C) wins at ~88k FLOPs
  (~0.87 held-out); developmental machinery needs 4M+ to reach
  0.80–0.84, with the gap carried by growth, not edges or
  teaching. All observed developmental triggers are
  schedule/local-gain driven, never intent-driven (doc 22).
- The availability-only objective is degenerate (max-allocation
  scores 0.997–1.000, doc 29); waste must be priced.
- Governance holds under load: reserve-before-compute,
  rollback keeps expenditure, explicit-only reclaim
  (170,633 holdings + 12,139 permits reclaimed on a copy,
  chain re-verified; doc 43 lists the invariants).

- Cumulative development (docs 68/69): inheriting a predecessor's
  weights reaches competence at 0.20× the cost of rediscovery
  (24/24 paired), with an unrelated-succession control clean. It
  buys time, not a better ceiling (final error equal). Stale
  inheritance was harmless (Rogers' paradox refuted in TinyNet);
  a parallel critical probe costs more than it protects.

- Endogenous fission (doc 67): a cell divides on its own measured
  interference (lookahead transfer) only where division pays:
  4/4 separable, 0/16 homogeneous/entangled; the trial gate
  rejected all 10 false alarms. Two responsibilities only.
- Epistemic development (doc 70): retained knowledge matches
  researching everything at ~1/7 the spend; change detection
  rescues stale knowledge (0.128 vs 0.494); research intensity
  graduates unscheduled. VOI gate untested here; ~3 false
  invalidations per seed.

- Operational record (doc 72): every cell now reports purpose,
  objective, current action (with selector) and measured
  contribution, in core (`ecology/operational.py`) and the
  observatory. "Intent" is reserved for self-selected objectives;
  forest cells have none yet (scheduler-driven).

- Collective hallucination (docs 78/79): agreeing nodes on one
  corrupted source measured 1.8 effective witnesses of 8; majority
  vote 0.19 where they fail vs 0.76 for per-context Brier-weighted
  pooling; correct minority recovered exactly. Self-training on
  consensus pseudo-labels collapsed 6/8 seeds to chance and
  weighting could not rescue it: gate learning by provenance.

- General developmental loop (docs 80/83/86): from one cell, measured
  pressures + budget-matched trials cut error 26% vs the monolith
  (8/8) and beat random proposals through the same gate (6/8; AMI
  0.33 vs 0.02). Only division was ever kept in Cyber-1a (loop =
  fission); division stalls on 2/8 seeds; gap to oracle remains.

- Critical inheritance (docs 84/85): Rogers' paradox appears when
  inheritance is frozen (worse than fresh 8/8 after a shift); a
  copy-check-reset learner catches broken copies 8/8 but not frozen
  copies that work early and cap out (2.5× fresh error).

## Unresolved Questions

1. Goal-0: G2 beats G1 and random on formation (doc 56), but
   does goal formation improve the task itself? Developmental
   success was not passed (task −0.035).
2. Does composition pay when cells genuinely see different
   things? Masked-view exchange is designed, not built (E3
   follow-up, docs 12/45).
3. Can development become intent-directed? The `V(m|s,g)`
   selector is a named design target with no implementation
   (docs 22/34/45).
4. Can imposed specialization survive equalization (B5-style
   test)? Proposed, not run (doc 45).

## Key Decisions (standing)

- One design, not parallel systems: economics lives in
  `valuation.py` as pure helpers; every effectful operation goes
  through `kernel/governance.governed` (permit, hold, execute,
  charge actual, release remainder, journal).
- Evidence code is frozen byte-for-byte (`goal0_seq` hash,
  `experiments/`, `*_fixture.py`, intent runners); refactors
  route around it via the flat-name alias finder.
- `src/` stays a generalized framework; cyber lives only in
  `demo/`.
- Precision is an input, never the currency (starvation
  paradox, doc 03). Novelty/humanoid-first claims: unverified
  or rejected, doc 03.
- Implemented ≠ certified; uncertified mechanisms sit behind
  experimental flags; frozen protocols and QUAL seals are
  never edited or reused (docs 12/43).
- Three costs kept separate: cognitive (FLOPs), governance,
  physical. Wall-clock gains must not change the scientific
  budget (batching: 16.86s→2.69s, evidence bit-identical).
- Emergence vocabulary is disciplined: primitives, adaptive
  mechanisms, and emergent phenomena are different claim
  categories (doc 43); nothing is called emergent without a
  matched-control demonstration.

## Historical Milestones

| When | Milestone | Doc |
| --- | --- | --- |
| 2026-11-30 | Slice 1A first forest; 1B/1B-R repairs | 04–09 |
| 2026-11-30 | 1B-C complementarity checkpoint (FAIL, preserved) | 11–13 |
| 2026-12-01 | E3 composition (FAIL), E4 teaching (conditional pass) | 16–19 |
| 2026-12-01 | Intent-0 + 0.1 attribution; minimal-origin designs | 20–28 |
| 2026-12-01 | Objective-degeneracy correction; M1 engineering closure | 29–30 |
| 2026-12-01 | Unified synthesis; Goal-0 design + pressure test | 31–36 |
| 2026-12-01 | Observatory live intent env; store reclaim verified | 23, 42 |
| 2026-12-01 | Goal-0 protocol v1 frozen (doc 37) | 37 |
| 2026-12-01 | Docs overhaul (index, guides, catalog) at 91370d8 | 00, 40–45 |
| 2026-12-01 | Goal-0 amendment v1.1 re-frozen | 46 |
| 2026-12-01 | v1.2, doc-48 withdrawal, sequential replacement | 47–50 |
| 2026-12-01 | Unified roadmap; Gate A audit + closure | 52–54 |
| 2026-12-01 | Goal-0 fresh science: formation-only | 55–56 |
| 2026-12-01 | Package reorg into subpackages | 57 |
| 2026-12-01 | Cyber ecosystem + differentiation/separability/coordination fixtures | 51, 58–66 |
| 2026-12-01 | Repo hygiene: app-track docs renumbered 61–66, index complete | 00 |
| 2026-12-01 | Cumulative development: ratchet on cost supported | 68–69 |
| 2026-12-01 | Endogenous fission fixture (supported, bounded) | 67 |
| 2026-12-01 | Research as a service: core `cognition/epistemic` + cyber fixture | 70 |
| 2026-12-01 | Implementation overhaul: governance primitive, shims → alias finder, observatory split | 57 |

## Deprecated / Legacy

- `Z:\brainos-old` 1.x tree: reference only.
- 31 flat shim files in `src/brainos/`: removed; one alias finder
  resolves the historical names (doc 57).
- `BrainOS_Cognitive_Framework.html` v1: archived at
  `docs/archive/2026-12-01-framework-v1/`; current page carries an
  evidence layer.
- Rev3 (docs 81/82): Forest auto-mint + release-all-on-failure are
  deprecated paths (strict mode + explicit `fail_cost` are the contract);
  `contracts.positive_time`, `valuation.scalar_cost` deprecated;
  CATALOGUE `implemented=False` entries must Refuse, never AttributeError.
- Fixed capability vectors, static contracts, task-centric
  execution as primary abstraction: replaced by cells + edges
  + lifecycle.

## Last Updated

2026-12-01
