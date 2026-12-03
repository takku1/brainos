# 131 — Evidence-qualified raw fallback for competence routing

Status: engineering implementation/protocol, 2026-12-03; off by default.
Resumes doc 128 item 2.2 after Claude's usage limit. Frozen doc 126 and
results/dc126 are unchanged.

## Protocol fixed before the new experiment

The new optional adapt-fallback arm uses the same CONFIG, source world,
warm start, finite budget and deployment assessment as doc 126. Compare it
with adapt and raw-key in structured, conjunctive and null worlds using
the reused engineering seeds 12690-12692. These are engineering replications,
not new qualification. Primary diagnostic: conjunctive / seen MSE, for which
doc 126 found a large conceptual-collapse loss. Also report unseen performance,
structured generalization, null outcomes, charges and conservation.

The hypothesis is that a bounded exact-key path reduces known-key damage
when marginal discovery is uninformative. No positive result is required.
It is not expected to discover conjunctive concepts or generalize exact keys
to unseen combinations. No default promotion is authorized by this protocol.

## Mechanism

raw_fallback=True is permitted only for concept keying. At each refinement
interval it compares prediction of per-cell loss profiles on repeated
signatures from earlier observations only: exact-signature historical means
versus pooled historical means. It requires at least twelve validation pairs,
at least a ten-percent error reduction and nontrivial absolute improvement.
Fallback is active only while there are no informative marginal scopes.
Homogeneous profiles and unique-only signatures do not qualify.

Validation runs through the existing governed boundary, priced at remembered
contexts times live cells. It is included in cycle_bound. All training,
measurement, refinement and routing costs remain charged by the original
path. An exact-key fallback changes both training curriculum and deployment;
deploy-only fallback cannot repair a collapsed training diet.

This prequential loss-profile test is an engineering proxy. It is not an
independent end-to-end comparison of two simultaneously trained populations,
and it can miss nonstationary or under-sampled failure modes. It does not
guarantee raw fallback will improve operational outcomes. Snapshots retain
configuration/evidence; historical snapshots restore with fallback disabled.

## Results

Executed all three engineering seeds at frozen CONFIG digest
`14db1ef14cf7c0d6`. Reports are new artifacts in
`results/dc128-competence/{conjunctive,structured-null,analysis}.json`.
The source comments and report metadata were improved after the numerical
runs; no numerical policy/configuration changed after those runs. The analysis
report records current source hashes with that qualification.

| World / split | Original adapt | Opt-in fallback | Raw exact-key | Strong shared SGD |
| --- | --- | --- | --- | --- |
| Structured / unseen | 0.029739 | 0.029758 | 0.343914 | 0.034471 |
| Structured / seen | 0.027803 | 0.027846 | 0.029852 | 0.030571 |
| Conjunctive / seen | 0.356692 | 0.047970 | 0.030591 | not rerun |
| Conjunctive / unseen | 0.407491 | 0.521820 | 0.353076 | not rerun |
| Null / unseen | 0.346218 | 0.346218 | 0.352682 | 0.467409 |

The fallback qualified on all three conjunctive worlds, and was inactive at
the end of every structured/null run. Known conjunctive error fell by about
86.6% versus the collapsed concept path on these engineering seeds, while
raw-key remained better. **Material negative:** unseen conjunctive error
rose by about 28.1%, worse on every seed. Exact-key specialization does not
solve unseen interactions; the global fallback chooses among differently
trained cells. This is not a general no-harm repair or an abstraction win.
Do not enable it by default or wire it into live deployment on this evidence.

Validation consumed 4,224 declared flops per opt-in run. Against original
adapt's 182 continuation cycles, fallback received 181 cycles in all null/
conjunctive runs and two structured runs; the third structured run still
received 182. This cost is paid, not omitted. Every continuation stayed below
its declared budget and all audits balanced. Total comparison time was about
155 seconds over nine worlds; no full suite was run by this worker.

Focused verification: **19 tests pass** with
`PYTHONPATH=src;demo .venv/Scripts/python.exe -m unittest discover -s tests -p test_competence_adapter.py -q`.
The tests cover prequential XOR evidence, novelty/homogeneous refusal,
validation metering/bounds, budget-refusal state preservation, snapshot round
trip, original stage/key contracts and the tiny original-protocol comparison.
Defaults remain off; original arms/config remain selectable unchanged.

Next work should compare a protected generalist or learned interaction
representation against raw-only specialization and the original marginal
adapter. A no-harm criterion on unseen cases must be a separate admission
gate. Fresh seeds and independent qualification remain required before any
live or default promotion.
