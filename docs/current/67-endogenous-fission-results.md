# Endogenous Functional Fission Results (doc 67)

Fixture: `demo/fission_fixture.py`; tests: `tests/test_fission.py`;
raw: `results/fission-fixture/report.json`. Environment: the
separability families from doc 57 (positive control already
established). Calibration seeds 600–601 (froze THRESH); evaluation
seeds 610–613, never used for tuning.

## Question

Can one cell detect from its own learning geometry that two of its
responsibilities interfere, and divide along that boundary only
when division pays? This is the internal reason for division
(functional conflict inside a cell), distinct from the external
one in `demo/division.py` (unmet demand). Background: task
grouping (Standley et al., ICML 2020) and lookahead inter-task
affinity (Fifty et al., NeurIPS 2021). "Endogenous functional
fission" is a BrainOS working term.

## Layering

- Core measurement (general, not cyber):
  `TinyNet.loss_gradient` (flattened mean-loss gradient, charged
  as one pass), `complement.task_affinity` (pairwise gradient
  cosine), `complement.lookahead_affinity` (one real step per
  responsibility, relative loss change on every other, restore;
  probe compute kept by conservation).
- Demo policy: `FissionController` (pressure = EWMA of 1 − min
  transfer; trigger at > 1.0 sustained 2 checks), `partition`
  (split along weakest transfer), budget-matched trial (children
  vs continued parent, accept if ≥ 5% better on validation,
  else roll back to the continued parent; trial cost charged).

## Results (combined probe MSE, 4 seeds; divisions kept / 4)

| Family / resource | G generalist | F fission | T trial-always | X forced split | S specialists |
|---|---|---|---|---|---|
| homogeneous scarce | 0.089 | 0.089 (0) | 0.089 (0) | 0.257 | 0.275 |
| homogeneous ample | 0.056 | 0.056 (0) | 0.056 (0) | 0.056 | 0.056 |
| partial scarce | 0.125 | 0.122 (1) | 0.123 (1) | 0.191 | 0.198 |
| partial ample | 0.086 | **0.035 (4)** | 0.034 (4) | 0.034 | 0.035 |
| separable scarce | 0.271 | **0.195 (4)** | 0.197 (4) | 0.188 | 0.184 |
| separable ample | 0.225 | **0.032 (4)** | 0.031 (4) | 0.031 | 0.032 |
| entangled scarce | 0.227 | 0.227 (0) | 0.227 (0) | 0.245 | 0.246 |
| entangled ample | 0.222 | 0.222 (0) | 0.222 (0) | 0.222 | 0.222 |

## Verdicts against pre-registered predictions

- F divides and beats G in separable: **SUPPORTED** (4/4 both
  resources; reaches the prescribed-specialist reference).
- F never keeps a division in homogeneous/entangled:
  **SUPPORTED** (0/16). Pressure fired 10 false-alarm trials
  there; the trial gate rejected all 10. Pressure alone is not
  sufficient; the gate is load-bearing.
- T matches F's accuracy at higher cost: **SUPPORTED**. T ran 16
  trials per cell where F ran 0–5; compute vs G 1.68–1.74×
  (T) vs 1.19–1.29× (F) in non-separable families.
- X worse than G in homogeneous+scarce: **SUPPORTED** (0.257 vs
  0.089). Ungated division is harmful exactly where predicted.
- Partial+ample: F divides 4/4 with a large gain, consistent with
  doc 57 (specialists pay there too). Not separately predicted.

## Notes and limits

- Raw gradient cosine discriminated well here (separable −0.4 to
  −0.98 vs homogeneous/entangled +0.4 to +0.99), unlike doc 60's
  matched-state probe (+0.08 → −0.10). The decision signal is
  lookahead transfer; cosine is logged alongside.
- Transfer ratios spike near convergence (tiny self-improvement
  denominators); K_SUSTAIN=2 plus the gate absorbs this. A
  denominator floor would be a cleaner fix.
- Measurement overhead is ~19–29% of G's compute at a 3-cycle
  check cadence. Not optimized.
- Two responsibilities only; `partition` is k-general and
  unit-tested on three labels, but has no environment run yet.
- Not yet wired through `structure.spawn_cell` governance (Gate C
  follow-up); the fixture is isolated like doc 57's.
