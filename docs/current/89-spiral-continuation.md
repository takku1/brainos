# Spiral Phase 3 continuation: split exhaustion and learnability

2026-12-01. Diagnostic evidence, not a preregistration or usefulness claim.

Recovered Claude session: `a3818f38-98e9-42e2-9c72-04a292bc15b5`
under the local Claude `projects/Z--brainos/` history. The quoted handoff
is its final assistant response. The framework/application split is present.
Existing Claude processes and original experiment files were left untouched.

## Verified findings

- `phase3_probeC2` used five-node single cycles with 64 evaluation examples
  per hop. There are only `(5-1)! = 24` distinct tables. Recreating the
  exclusion union with seeds 7003 and 9003 excludes all 24. The original
  rejection loop cannot terminate; empty logs do not establish model failure.
- The completed `results/spiral/phase3_probeC2/gru_static_n10_long/metrics.json`
  records 12,000 updates and validation accuracies 0.140625, 0.103515625,
  0.091796875 for hops 1–8, 9–16, 17–32 respectively. Chance is 0.10.
- The new run at `results/spiral/phase3_resume/gru_n8_seed3/` records its
  config, checkpoint, curve, metrics and per-example validation predictions.
  It uses seed 3, GRU hidden size 62, 1,500 updates, batch 256, maximum LR
  0.003, eager execution and eight nodes. Of 5,040 tables, 2,772 are excluded,
  leaving 2,268 for training. Validation accuracies are 0.125, 0.109375,
  0.12109375. One-hop validation is 9/64 = 0.140625; chance is 0.125.
  This short mixed-hop run does not prove a dedicated one-hop task unlearnable.
  Final seeds 500–504 were not used and no final test accuracy was evaluated.

## Implementation and checks

`demo/spiral_bench/data.py` now validates the node count, enumerates and
caches admissible tables for spaces up to 5,040 cycles, and raises a clear
error on an exhausted space. Larger spaces retain rejection sampling with
a finite attempt limit. This changes small-table training streams; original
result files are preserved and should not be silently pooled with new runs.

`tests/test_spiral_pointer.py` covers the actual exhausted split, exact
sampling from a single remaining cycle, brute-force labels through 32 hops,
and invalid sizes. Together with `tests.test_spiral_cell`, 16 tests passed:
`.venv/Scripts/python -m unittest tests.test_spiral_pointer tests.test_spiral_cell -q`.
The pointer tests skip when the optional torch dependency is absent.

## Next gate

The dedicated one-hop gate is now implemented in `demo/spiral_bench/probe.py`
and executed. Instructions are in `demo/spiral_bench/README.md`. A separate,
deterministic hash split leaves 4,001 training tables and 1,039 held-out
tables at N=8. Seed 4, 2,000 AdamW updates, LR 0.003, batch 256, GRU hidden
size 62, input encoder width 32. The fixed diagnostic threshold is 90%
accuracy with a perfect raw-input lookup oracle. No tuning or model ranking
was performed against this split.

| Setting | Held-out accuracy | Oracle | Chance |
| --- | --- | --- | --- |
| One computation step | 8,312/8,312 (100%) | 100% | 12.5% |
| One hop + 31 hold steps | 8,304/8,312 (99.904%) | 100% | 12.5% |

Both gates pass. Artifacts are under
`results/spiral/one_hop_gate_v1/gru_steps1/` and `gru_steps32/`, including
configs, curves, metrics, predictions and checkpoints. The runner refuses
existing directories. Four focused pointer tests pass, including split
disjointness and hold encoding. The earlier 13 primitive tests also passed
before this diagnostic-only addition; they were not rerun for this addition.

This corrects the handoff's proposed explanation: table binding is learnable
at eight nodes, and single-hop retention works for 32 steps under this
diagnostic. Mixed-hop training remains unresolved; the split differs from
the earlier probe, so this does not identify its sole cause. Next isolate
multi-hop composition with fixed-hop training before a comparative sweep.

Single cycles also satisfy `f^(k+N) = f^k`: deep hop bands alias shallow
answers. Thus every individual hop changes the node, but the current task
does not rule out modulo-depth shortcuts. Before claiming depth
generalization, measure those controls or specify a replacement benchmark
whose depth cannot be reduced this way. No replacement is accepted here.

## Fixed-hop composition gate

The runner now accepts `--hops`. Fresh GRUs trained separately for k=2,3,4,
with the same seed 4, 2,000 updates, table split, architecture and optimizer
as the one-hop diagnostic. Each sees 32 steps: k hop flags then holds.
All 8,312 held-out table/start combinations are evaluated. Artifacts live
under `results/spiral/fixed_hop_gate_v1/gru_steps32_hops{k}/`.

| Fixed hops | Validation accuracy | Lookup oracle | Gate >=90% |
| --- | --- | --- | --- |
| 2 | 74.013% | 100% | FAIL |
| 3 | 25.866% | 100% | FAIL |
| 4 | 60.912% | 100% | FAIL |

Uniform chance is 12.5%; start-only and one-hop controls score zero in all
three runs. A control that merely excludes those two impossible answers
would score 1/6 = 16.7%, so uniform chance is not the strongest null.
The raw-input oracle independently executes every flagged lookup and
validates the labels. Five focused pointer tests pass, including exact
multi-hop labels and flag boundaries; `git diff --check` passes.

The fixed-hop gate fails under this budget. This is one seed per depth,
with no uncertainty or general-usefulness claim. Lookup and one-hop retention
are solved in the preceding diagnostic; composition remains a plausible
bottleneck. Accuracy is not monotonic in depth, and four hops on an
eight-cycle has special half-cycle symmetry, so these results do not measure
a general depth scaling law. No extra tuning was triggered by validation.

Before model comparisons, the next discriminating experiment is to compare
exactly k steps against 32 steps at fixed k, separating composition from
retention after multiple hops. If that also fails, test intermediate-state
supervision as an explicitly separate diagnostic rather than claiming the
current benchmark ready. Deep cycle aliases still need a task redesign.
