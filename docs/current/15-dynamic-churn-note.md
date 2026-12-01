# Dynamic Churn Note: verdict reasons, not just verdict counts

Question: are 12/12 product retirements premature selection, a harsh
gate, or genuinely valueless relationships? New instrumentation
(`gate_verdict`, per-verdict age in cycles, cumulative training
spend) records the diagnostic triad on every dormant/demoted event.

## Method

Dynamic discovery (all ordered pairs, 4 proposals/cycle, retire at
3 consecutive dormant verdicts), n=6, 12 cycles on Overlap
(known-solvable: 1B-C retained 11-12 fixed edges), 8 cycles on
Product, 4 and 2 replicates respectively. MEASURE-style qual pools.
No threshold was changed.

## Findings

- Overlap: 25–30/30 pairs end active; 0–5 retired. Dormant verdicts
  are rare.
- Product: 3 active, 8–9 dormant, 18–19 retired per replicate.
  Dormant verdicts: ~80% `below-margin`, ~20% `no-beat-baseline`.
- `results/forest-dynamic/churn.json`, `churn-product.json`.

## Reading

The gate is not uniformly harsh: the same rule retains nearly
everything where consultation demonstrably helps (overlap) and
retires nearly everything where it cannot compose (product). The
`below-margin` dominance on product is ambiguous in isolation —
small gains fit both immaturity and a low ceiling. The ceiling
reading is favored only by the conjunction with the analytic
product bound (routing cannot synthesize x1*x2) and the overlap
positive control, not by the verdict counts alone.

The decisive discriminator remains compositional (E3): if joint
training captures the product gap that routing cannot, the churn
was correct selection against an uncomposable channel. Do not raise
margins or lengthen incubation on this evidence alone.

## Lifecycle implication

Verdict + age + cumulative spend per candidate is now journaled
(`edge-dormant`, `edge-demoted`, `edge-retired`), which is the
measurement substrate the proposed incubating/candidate/
established/dormant/archived lifecycle needs. Lifecycle states
beyond active/dormant/retired remain specified, not implemented.
