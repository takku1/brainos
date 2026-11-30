# Slice 1B-C Preregistration: Conditions for Complementarity

Status: PREREGISTERED. Frozen before execution. Accepts and preserves
the 1B-R checkpoint at `f8b425f`. Do not begin 1C, peer teaching,
population growth, or new composition mechanisms.

Research question: under what conditions do independently learning
micronets develop complementary capabilities that make cooperation
economically useful? Engineered complementarity validates the
apparatus; emergent complementarity tests the developmental
hypothesis. This protocol establishes the former first.

## A. Positive and negative controls

Five `Seasons`-compatible environments, same API (train/probe split,
sealed QUAL, MEASURE-only analysis). View split where applicable:
solo-A sees (x0,x1), solo-B sees (x2,x3), joint sees all four.

- (a) Redundant: x0=x2, x1=x3, y from shared inputs. Solo = joint =
  noise floor. Predicts signed-corr ≈ +1, complementarity ≈ 0.
- (b) Product: y = x1·x2 + noise, independent zero-mean inputs.
  E[y|x1] = 0, so solos predict 0 (MSE = Var(y)); joint reaches the
  noise floor. Both solos output constant: corr ≈ +1, routing-only
  complementarity ≈ 0, since the gain needs joint training.
- (c) Overlap: y = g1 + g2 + noise with correlated views.
  Predicts corr ≈ +0.4–0.7, complementarity ≈ 0.2–0.4 (uncalibrated
  expectation, not a threshold).
- (d) Complementary nonlinear: y = sin(π·x0·x2) + 0.5·x1·x3 + noise.
  Solo ≈ Var(y); joint ≈ noise floor.
- (e) Irrelevant: y ~ N(0,1) independent of x. Solo = joint = 1,
  gap ≈ 0, complementarity 0 by construction.

Metric apparatus must separate the one-hot synthetic positive
control (signed-corr ≈ −1) from the identical-errors negative
control (corr = 1, complementarity 0) before any forest claim is
trusted. Correlation must never substitute for the complementarity
index: controls (a), (b), and (e) all show corr ≈ +1 with
complementarity ≈ 0.

## B. Developmental asymmetry (no permanent specialist identities)

Groups are exposure schedules only; `deploy_choice` stays label-blind.

- B1 identical histories: every net trains on the same block each
  cycle. Profiles equal up to init noise; any complementarity is
  discovered, and serves as the baseline for B2.
- B2 stochastic histories: per-net block seeds with a seed ledger.
  Imposed effects must scale with history distance vs B1.
- B3 partial observability: masked-input regime pair with shared
  overlap. Imposed gap = mask-predictable error on full-input
  measurement; the residual is discovered.
- B4 changing exposure: rotate group-to-mask assignment mid-run.
  Persistence after equalized exposure counts as discovered.
- B5 temporal patterns: blocked vs interleaved regime orders with a
  common final block. Order-predictable retention gaps are imposed.
- B6 capacity limits: per-net hidden size / epochs, normalized by
  the per-cost gains ledger. Surviving specialization is discovered.

## C. Measurement

Per arm per replicate: deploy_global, deploy_contextual,
oracle_bound (diagnostic only), complementarity index, signed and
squared-error correlations, Herfindahl, active/dormant counts,
spent_train, spent_measure, removal deltas, stale deltas, paired
differences vs F0. Pooled and per-regime over SCHEDULE × MEASURE.
No rewards for diversity; solo definitions (full-view vs masked)
kept labeled and separate.

## D. Communication economics

Cost taxonomy: operational inference (training-budget consult,
unpaid messages undelivered); training (reserved up front, charged
even when rejected); communication (sender inference per active
edge); governance/journal; measurement (separate declared budget,
never silent). Learned communication is justified only if ALL hold
on the replicates: complementarity ≥ 0.10; deploy beats the matched
no-edge arm by ≥ 0.01 absolute MSE with negative paired mean; total
ledger cost ratio vs no-edge ≤ 1.5×; every retained edge keeps
removal delta > 0 and stale delta > 0 under the 1%/1e-9 gate.
1B-R verdict on current regimes: FAIL on all four (index ≈ 0,
deploy in the 0.20–0.24 band, ratio ≈ 3.7–4.3×).

## E. Resource conservation

Fixed training budget plus separate measurement budget. Every
flop-generating op maps to a source: cell training and train-time
consult to training; all eval consult (including probe scoring,
deploy, removals) to measurement; phase-1 and revalidation
reservations to training (mostly counterless); oracle inference to
measurement best-effort; pure predict/message traffic is free.
Invariant (fixed-budget runs with no charge-refused skips):
sum(net.flops) + sum(edge.flops) − measurement-attributed edge
inference equals training-budget spent; any excess equals exactly
the conserved refused flops. Threshold costs use fixed-budget
ledger spent only, never observatory lifetime counters (which span
sunlight rotations). Demonstrations with renewable budgets stay
separate from fixed-budget experiments.

## F. Qualification

Four init replicates (increased from two). TRAIN and MEASURE seeds
only; QUAL 903/904 stays sealed and runs once, only after gates A–E
pass on MEASURE. Stop rule: STOP and report FAIL if any gate fails
on MEASURE, or deploy stays in the noise band with mixed-sign paired
differences. Do not unseal QUAL to hunt significance. Preserve all
negative results.

## Gaps carried into execution

Exact analytic variances for (c)/(d) uncomputed — bounds stay
symbolic until calibration runs. Per-net block loops, masking
helpers, and per-net capacity hooks are unwritten. Label-blindness
of `deploy_choice` (no target arguments) is verified in
`tests/test_1br.py`, but joint-feature synthesis limits rest on the
product-control outcome, not on inspection alone.
