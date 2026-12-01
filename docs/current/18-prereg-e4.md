# Slice E4 Preregistration: Peer Teaching by Distillation

Status: PREREGISTERED. Frozen before execution. Does not alter 1B-C,
1B-R, or E3 verdicts.

## Hypothesis

A student trained on teacher-blended targets improves beyond an
equal-flop self-training control when the teacher knows something
the student's own targets do not convey (e.g., denoised supervision
vs noisy labels). The transfer is measured, not assumed: the
developmental index (baseline→taught vs baseline→oracle gap) must
clearly exceed zero, and the taught weights must beat the matched
control, or the verdict is control/held.

## Conditions (base Seasons, full views, MEASURE only)

- T1 asymmetric experience: teacher 30 epochs on full data,
  students blank. Teacher selected = best held-probe net.
  All non-teacher nets taught (5 trials per run).
- T2 symmetric experience: all nets 20 epochs. Teacher = best
  held-probe net, one student taught. Expected: control/held
  (redundancy predicts no transfer).

n=6, hidden=6, lr=0.05 default, teach epochs=4, alpha=0.5.
QUAL 903/904 sealed. 4 replicates (21/77/133/7).

## Metrics

Per trial: baseline/taught/control probe MSE, verdict,
developmental_index(baseline, taught, best-solo-oracle),
teacher identity and its probe MSE, training spend (teach trials
charged to the training budget with teacher inference included).

## Decision rule

Teaching is a useful developmental mechanism iff, on ≥2 replicates
of T1, a majority of taught students land "taught" with mean
developmental_index ≥ 0.10 AND the control does not match. T2 is
expected to show control/held (a consistency check on the
redundancy account, not a failure).

## Stop rule

Run both conditions, analyze on MEASURE, write evidence, STOP. No
teaching topologies (who-teaches-whom policies), no curriculum
around teaching, no masked views. A negative result keeps
Forest.teach() as implemented-but-uncertified infrastructure.
