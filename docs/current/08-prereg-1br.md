# Slice 1B-R Preregistration: Evaluation & Governance Repair

Status: PREREGISTERED. Frozen before execution. This supersedes the
measurement sections of `06-prereg-1b.md`; the 1B developmental
conclusions are held as UNVERIFIED until this protocol executes.

QUAL SEALED: fresh seeds 903, 904. No 1B-R QUAL execution. Analysis on
MEASURE seeds (501, 502) only. TRAIN seeds (21, 22, 23) only.
Init replicates use forest seeds 21 and 77 (independent draws).

## R0. What changed and why (mechanical repairs, no new mechanisms)

1. Allocation sign: `_train_slot` returns delta = before − after, so
   positive means improvement; `_pick` ranks rho descending. Skipped
   (refused) slots return ran=False and touch no allocation state
   (last_trained, slot_counts, rho, probe).
2. Conservation: `TinyNet.restore` / `EdgeAdapter.restore` roll back
   model state only; flops/experience counters are max-kept.
3. Freshness: `train_block(regime, seed, salt)` with stable
   sha256-derived streams; `run_cycle` salts by regime occurrence, so
   recurrences present fresh observations of the same concept.
4. Mask objective: penalty is L1 on sigmoid gains (logit gradient
   l1·g·(1−g), sparsity toward 0), not L1 on absolute logits.
5. Seeding: edge init via stable `edge_seed()` (no salted builtin hash).
6. Authority: `check()` enforces kind + target + operation.
7. Budgets: `release()` returns unspent holds; `_spend` and training
   paths are charge-or-release atomic. Phase 1 reserves the full
   candidate cost BEFORE training; refused funding rolls back.
8. Scheduler: contention losers and budget-skipped cells keep original
   due times; overruns journal lateness. Binary Thompson documented as
   a limited baseline; `GainPerCost` tracks expected gain per flop.

## R1. Datasets (four distinct roles)

- Developmental: TRAIN blocks (70% split), seeds 21–23.
- Validation: held-back probe split (30%) of each TRAIN block; gate
  and promotion decisions only.
- Measurement: MEASURE seeds 501–502, `qual_set` streams.
- Qualification: 903–904, sealed; the implementation (`Seasons`)
  and the runner both refuse training use.

## R2. Arms (same six, paired init replicates 21/77)

C, F0, C-E, F-E, F-R (fixed random + learned w), F-P (hidden 7).
Same CAP 12,000,000 training flops, same TRAIN seeds, same slots.

## R3. Deployable routing (label-blind) vs oracle bound

- deploy_global: single best held-probe net for all MEASURE data.
- deploy_contextual: per-regime best held-probe net (regime is
  observable context, not the answer).
- oracle_bound: per-sample min over nets using the target. Reported
  separately as an achievable-utility upper bound, NEVER as
  performance. Previous "routed" numbers are re-labeled as oracle.

## R4. Resource accounting (complete, matched)

Training consultation → training budget. ALL evaluation/analysis
consultation (probe scoring, removal deltas, oracle bound) → declared
measurement budget, always reported. Edge counters accumulate sender
inference flops in every mode. Comparisons report spent_train +
spent_measure + rejected-inclusive totals (counters conserve rejected
work, so totals include it by construction).

## R5. Promotion gate (evidence + price)

Learned edges promote iff, on the held probe, the candidate beats the
no-edge baseline AND the shuffled control by ≥1% relative and >1e-9
absolute MSE, with the stale-message control reported (and binding
when present), plus an operation-bound permit. F-R keeps
fixed-control auto-promotion as the "any connection" control.

## R6. Controls (measurement, MEASURE seeds)

Per-edge removal delta, shuffled-message, stale-message (1-block
cache), capacity control (F-P), no-edge baseline. Signed residual
correlations, squared-error correlations, and the complementarity
index are reported separately. Complementarity apparatus validated by
positive/negative synthetic controls in `tests/test_1br.py`.

## R7. Reporting

Per arm per replicate: deploy_global, deploy_contextual,
oracle_bound, best_solo, complementarity index, mean signed/sq corr,
active edges, promotion/dormancy counts, Herfindahl, training +
measurement spend, edge flops. Paired differences vs F0 (and F-E vs
F-P) per replicate, with mean and range over the two replicates --
no pooled point estimates alone.

## R8. Stop rule

Run all arms, analyze on MEASURE, write evidence, STOP. No QUAL, no
teaching, no joint adaptation, no topology discovery, no population
growth. Conclusions that change under repair explicitly SUPERSEDE
the corresponding 1B claims; original reports are preserved.
