# Slice E4 Evidence: Peer Teaching by Distillation

Executes `18-prereg-e4.md`. QUAL 903/904 NOT executed. MEASURE pools
only (501/502). Four replicates. Run through `Runtime.open_forest`
(carved training budgets, operation-bound permits).

## Mechanism

`Forest.teach()`: teacher-selected (best held-probe, or named),
blended targets (1−α)·true + α·teacher(x), matched-control design —
candidate A trains E epochs on blended targets, candidate B trains E
epochs on true targets, same flops. "Taught" requires beating BOTH
the pre-teaching weights and the control. Refusals roll back;
every path is journaled (`taught`, `teach-control-kept`,
`teach-held`, `teach-skipped-budget`, `teach-refused`).

## Results

T1 asymmetric (teacher 30ep full data, students blank, α=0.5, E=4):

| rep | verdicts | mean developmental idx |
| --- | -------- | ---------------------- |
| 21  | 4 taught, 1 control | 0.270 |
| 77  | 0 taught, 5 control | 0.209 |
| 133 | 5 taught | 0.213 |
| 7   | 5 taught | 0.214 |

T2 symmetric (all 20ep): control on all 4 replicates (idx 0.000 —
the student is already at the solo bound; nothing to transfer).

## Verdict: CONDITIONAL PASS

Three of four T1 replicates satisfy the gate (majority taught,
mean index ≥ 0.10, control beaten per-trial by construction of the
verdict). Rep 77 fails every trial: with that initialization the
matched control matches or beats distillation, so no transfer is
claimed there. T2 behaves exactly as the redundancy account
predicts — no transfer where there is nothing to transfer, and the
verdict says control instead of inventing a win.

Teaching is therefore a real, measurable developmental effect under
asymmetric experience, and correctly absent under symmetric
experience. The teacher-selection policy (best held-probe) and the
α schedule are unevaluated choices, not findings; who-teaches-whom
remains E4 follow-up work.

## Stop point

No teaching topologies, no curriculum around teaching, no masked
views. QUAL stays sealed. `Forest.teach()` is integrated behind an
explicit-call convention (never automatic); its certification is
limited to the conditions above.
