# Slice-1a Preregistration: the first forest

Status: PREREGISTERED. No execution against this protocol yet.
Frozen: 2026-11-30. Any execution must cite this file and use only
the seeds listed below; QUAL seeds are sealed until qualification.

## Objective

Demonstrate that 8 independently trainable full-view micronets under
a fixed compute budget, running asynchronously, can discover division
of labor across recurring regimes — or record the honest negative.

Mechanisms in scope: (1) independent learning, (2) async execution +
communication. Explicitly OUT: learned edges, peer teaching,
composition, growth/spawning (mechanisms 3–8 are later ablations).

## Arms (matched budgets, matched starting capacity)

- A: monolithic continual net (params ≈ sum of population).
- C: 8 independent nets, fixed round-robin training.
- F0: 8 independent nets, async, training scheduled by marginal
  productivity (recent Δloss per flop) with protected floor slots.

## Environment

Regimes rotate factor weights of y = a·g1(x0,x1) + b·g2(x2,x3) +
interaction, plus input-distribution shifts: stationary block, then
shift, then recurring return. TRAIN seeds {11,12,13}. QUAL seeds
{901,902} sealed — no training, no tuning, no peeking.

## Hypotheses and gates

- H1 (learns): every net cuts train MSE ≥30% from init on regime 1.
- H2 (async holds): all cells tick every cycle; queues bounded; no
  deadlock; journal verifies after restart.
- H3 (allocation matters): F0 QUAL MSE ≤ C QUAL MSE at matched flops.
- H4 (retention): F0 regime-1 QUAL after full cycle ≤ 1.2× its best.
- H5 (overhead honesty): stationary-block flops-to-threshold for
  F0 ≤ 1.5× arm A. Exceeding it records the cost of development when
  stable — "knowing when not to grow" starts as measurement.

Refutation of H3–H5 is a preserved result, not a failure. INCONCLUSIVE
is allowed where thresholds are not met in either direction.

## Emergence metrics (measured, never rewarded)

Specialization (mask concentration + per-regime competence profiles),
complementarity (validation-routed ensemble vs best solo on QUAL),
retention curves, total flops, promotion/demotion ledger. No reward
term references any of these.

## Stop rule

Stop at first checkpoint with a reproducible evidence report:
trajectories, resource consumption, masks, ledger. Then review before
mechanism 3.
