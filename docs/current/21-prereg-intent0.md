# Intent-0 preregistration (frozen)

## Question

Can a BrainOS population discover and develop the capabilities needed
to satisfy a declared outcome, beyond what fixed organization plus
learning achieves? This is an experiment in autonomous capability
development, not task execution: the intent names an outcome, never a
procedure.

## Intent (illustrative values, frozen for this round)

- objective: maintain service availability under changing demand
- targets: availability >= 0.99, p95_latency_ms <= 100
- constraints: per-tick allocation <= 100 units, total compute <=
  8,000,000 flops per arm (all spend categories combined)
- horizon: 600 ticks per phase (train schedule + held-out phase)

## Environment (demo/intent0_env.py)

Deterministic simulated service. Each tick yields 4 features;
demand = level * (0.5 + w . x) + noise, seeded per (regime, seed)
by sha256 derivation (stable across interpreters, as in seasons).

| Regime | Driver weights | Level | Noise | Role |
| --- | --- | --- | --- | --- |
| steady | (0.6,0.3,0.1,0.0) | 50 | 1.0 | baseline capability |
| surge | same | 90 | 1.0 | old allocation insufficient |
| retarget | (0.1,0.1,0.5,0.6) | 55 | 1.0 | old predictor stale |
| volatile | (0.6,0.3,0.1,0.0) | 60 | 6.0 | old precision misleads |
| flash-crowd (held-out only) | (0.0,0.5,0.0,0.5) | 100 | 2.0 | unseen generalization |

Train schedule: steady, surge, steady, retarget, volatile, surge.
Held-out phase: retarget, flash-crowd on sealed seeds (never used
for training, measurement, or development).

Latency model: 20ms + 80ms * utilization^3, utilization =
demand / max(allocation, eps). Availability = served / demand.
Demand values are normalized by /100 for cell training; allocation
uses real units.

## Arms (identical conditions, matched total compute)

- A: no intervention (fixed allocation 40).
- B: fixed controller (allocate 1.2x last observed demand, clamped).
- C: adaptive monolithic learner (single EWMA predictor, same
  allocator; online updates with counted flops).
- D: BrainOS fixed organization (Forest, edge_mode none, no growth,
  no teaching; training only).
- E: BrainOS developmental (Forest, edge_mode dynamic, growth on,
  periodic teach trials; structural spend from the same budget).

Primary comparison: D vs E (isolates developmental organization).
Secondary: E vs B/C (development vs conventional control), all vs A.

## Spend accounting (all from the arm's 8M budget)

Action, learning, measurement, and developmental expenditure are
charged separately and reported separately. Measurement runs on a
fixed schedule (every 10th tick probes all cells), never free, never
visible to the organism beyond its own probe readouts. External
instrumentation (full demand traces, per-arm ledgers) is recorded
outside the store the organism can read.

## Governance (existing primitives only)

Intent persists as a store record. Every allocation executes under
an operation-bound effect permit against the arm budget, journaled
as an effect and acknowledged after application. No new authority
or resource architecture. Budget exhaustion and permit revocation
must block action (engineering gates, tested).

## Acceptance gates

Engineering (must all pass): intent persists coherently across
restart; actions pass authority/resource controls; effects journaled
and reconciled; exhaustion and revocation block action.
Scientific (evidence, negative results accepted): intent
satisfaction improves over A; generalizes to held-out regimes;
D-vs-E difference under matched compute.

## Out of this round

Journal segmentation, restart-budget lifecycle changes, adaptive
measurement policies, new src/ mechanisms. Nothing in src/ changes
for Intent-0; all experiment code lives in demo/ and tests/.
