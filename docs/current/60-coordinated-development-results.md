# Coordinated Development Results (doc 60)

Fixture: demo/coordinated_fixture.py; raw:
results/coordinated-fixture/report.json (8 paired seeds, intent
traces included). Arms A learning-progress, B raw usefulness,
C residual-demand usefulness, D C+credible commitments,
E progress+residual, F local ring-only D, G centralized marginal
reference; controls I identical, R random, S assigned.

## Separable (combined MSE / D / redundant cycles of 24)

| Arm | MSE | D | redundant |
|---|---|---|---|
| S assigned | 0.039±0.005 | 0.044 | 0 |
| F local peer-mediated | 0.042±0.005 | 0.042 | 0 |
| D coverage+commitments | 0.044±0.005 | 0.038 | 0 |
| G centralized marginal | 0.044±0.005 | 0.038 | 0 |
| C residual only | 0.076±0.063 | 0.023 | 9 |
| A learning progress | 0.108±0.118 | 0.036 | 5 |
| E progress+residual | 0.105±0.056 | 0.023 | 11 |
| R random | 0.179 | 0.006 | 2 |
| B raw usefulness | 0.213 | 0.001 | 22 |
| I identical | 0.230 | 0.002 | 24 |

## Verdicts

- **Coordination hypothesis: SUPPORTED.** Coverage-aware
  allocation with credible intent commitments (D) matches the
  assigned reference (S) and the centralized marginal oracle
  (G) within noise — without any central assignment. Herding
  (redundant all-same-regime cycles) falls from 22/24 (raw
  usefulness) to 0.
- **Commitments add value beyond existing coverage:** C
  (residual on existing competence only) reaches 0.076 with 9
  redundant cycles; adding prospective commitments (D) reaches
  0.044 with 0. Simultaneous redundant development is prevented
  by credible declared intent, not by competence snapshots.
- **Locality is free here:** F, seeing only ring neighbours'
  competence+commitments, equals global-information D and G.
  Bounded local worldviews did not cost organizational
  performance in this fixture (pop 4, ring covers 2 of 3 peers;
  larger populations are the open scaling question).
- **Learning progress is not sufficient alone** (A: high
  variance, herding 5) and dilutes residual allocation (E).
  Progress is a per-cell signal; coordination is a population
  signal. They are not interchangeable.
- Controls stay honest: homogeneous — coordination neither
  helps nor hurts (identical marginally best); entangled — all
  arms ~0.24, coordination cannot manufacture separability.

## Gradient-interference instrumentation

Finite-difference gradient cosine between regime A/B batches at
matched states (separable): +0.078 at init (near-orthogonal),
−0.096 after A-training (weak antagonism develops). Claims
adjusted accordingly: the specialist advantage is NOT explained
by severe gradient warfare at this scale; dedicated training
allocation (no alternating dilution) remains the parsimonious
mechanism, with mild emergent gradient conflict as a secondary
effect. Sequential forgetting was already ~0 (doc 58).

## Intent as coordination signal

Commitments in traces carry objective, confidence (from the
cell's own measured progress), and expiry; peers deduct
confidence-weighted expected coverage from residual demand.
Declared intent was never treated as acquired competence —
coverage types remain distinct in the mechanism, and stale
commitments expire. This is the first demonstrated case in
BrainOS of intent functioning as organizational signal, not
just observatory display.
