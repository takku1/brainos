# Goal-0 Source-Audit Correction (doc 49)

## Status

CORRECTION, not an amendment. Docs 37/46/47 unchanged. This
record responds to a source-level audit of commit 94bec57.

## Withdrawn

- Doc 48's **engineering pass** and **scientific verdict**
  (formation / developmental success) are **withdrawn as
  protocol-compliant claims**. The implementation in
  `src/brainos/experiments/goal0.py` classified a fully generated episode
  retrospectively (`features_of` consumed ticks 50–99 before
  deciding), resolutions branched on the hidden `cell` label,
  investigations were priced but never executed, and spending
  was local arithmetic with no kernel permits, holds, charges,
  or journal. It therefore did not test sequential diagnosis.

## Preserved

- Doc 48's numbers stand as **exploratory observations of a
  retrospective classifier** (G2 0.53, G1 0.50, D1 0.17,
  Random 0.10 on seeds 31–110), kept verbatim, not overwritten.
- `src/brainos/experiments/goal0.py` and `exp_goal0.py` are preserved as
  that exploratory checkpoint, now marked deprecated in their
  module docstrings by reference to this doc. Seeds 31–110
  remain spent; seals 9021/9022 remain untouched.
- Accepted independently (audit §4): pearson length validation
  + `math.fsum` in `complement.py`, epoch gain caching in
  `nets.py`, queued-set in `scheduler.py` — regression-tested
  separately (tests/test_regressions.py), bit-identity not
  claimed for fsum.

## Required replacement

A faithful Goal-0 must be causal and governed:
tick-by-tick organism-visible information only; the frozen
threshold-gated accumulator; investigations executed (reserve
→ execute → acquire → update → re-decide) before their results
exist; cause-independent action semantics; kernel authority/
budgets/journal with blocked ticks unserved; 10-bin calibration
with UNKNOWN as a rejection state, generator hash recorded,
no silent regeneration. Implemented in
`src/brainos/cognition/goal0_seq.py` + `exp_goal0_seq.py`, validated on
synthetic engineering streams only. Scientific evaluation
awaits a fresh-seed protocol decision after this correction.

## Engineering validation (2026-12-01, synthetic seeds 500–519)

100 episodes (20 seeds × 5 arms) completed through the kernel;
budget audit balanced; raw rows in `results/goal0-seq/report.json`.
Activation fired in 30/100 episodes — the doc-37 recorded
limitation (accumulator races EWMA adaptation on fast shifts)
is reproduced faithfully, not tuned away. Boundary tests
(tests/test_goal0_seq.py) cover future-prefix invariance,
cause-label invariance, probe-evidence ordering, exact-ceiling
refusal with blocked ticks, frozen G0-none, deterministic
replay, and calibration non-regeneration.
