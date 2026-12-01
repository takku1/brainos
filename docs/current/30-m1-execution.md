# M1 engineering closure: measurements, bounds, boundary (doc 30)

## Status

Execution round output for review. No mechanisms built, no
environment changed, M1 not frozen. Numbers below are measured
on recorded Intent-0 streams or counted from the implementation;
replay scripts live in TEMP (m1measure.py, m1micro.py,
m0identity.py, doc28/29 checks) and are cited, not embedded.

## 1. Operation-count audit (static counts + directional check)

Counted from the implementation (EWMA update, surprise gate,
counterfactual tallies, Thompson sampling via stdlib
betavariate, permit/hold/charge/journal path):

| Operation | FLOPs | IntOps | MemOps | RNG | Governance |
| --- | --- | --- | --- | --- | --- |
| EWMA update | 3 | 0 | 3 | 0 | 0 |
| Surprise gate (sub+abs+cmp) | 1 | 2 | 1 | 0 | 0 |
| Counterfactual tallies (2× mean + compare) | 6 | 1 | 4 | 0 | 0 |
| Err-EWMA tracker | 3 | 0 | 2 | 0 | 0 |
| Thompson decision (2 Beta samples + posterior + argmax) | ~20 | ~6 | ~4 | 2 | 0 |
| Permit issue + check + hold + charge + journal + ack | 0 | 0 | ~6 records | 0 | 1 permit + 1 hold + 2 events |
| Cell-predict (nominal today) | 200 (nominal) | 0 | 0 | 0 | 0 |
| Actuation (nominal today) | 100 (nominal) | 0 | 0 | 0 | 0 |
| EWMA update in current books (nominal) | 10 (nominal) | 0 | 0 | 0 | 0 |

Directional microbenchmarks (min-of-3, shared loop overhead,
absolute values environment-noisy — ratios only): gate ≈
update; gate+scoring ≈ 2× gate; amortized Beta pair ≈ 50× a
single update per tick, ≈0.5× amortized over 100 ticks.
Consistent with the static counts in ordering; no conclusion
rests on absolute timings.

Nominal inventory and per-arm nominal share of total spend
(Intent-0 seed 7, from journaled attribution, all reconciled):
C 66,000/66,000 (100% nominal — the reference arm has zero
metered compute); D ≈16% nominal; E ≈6% nominal. The monolith
is the least-measured arm in the experiment. M1 must meter
EWMA ops (3-flop update per the table) or its central
comparison is nominal-vs-nominal with invented numbers.

## 2. Corrected break-even (gate + scoring + amortized terms)

    p < 1 − C_g/C_u − (C_decide + C_replay/R)/(N·C_u)

with C_g the recurring per-tick gate cost *including scoring
tallies*, not just the branch. With full scoring (6 flops +
compare on top of the 1-flop gate) against C_u = 3, the flop
case for informed abstention is marginal-to-negative
(p ≲ 1/3 at best, and the replay skip fractions sit on that
edge). Consequence, stated plainly: abstention as specified is
a QUALITY mechanism (avoid bad updates, fall back to baseline),
not a compute-saving mechanism. Compute saving belongs to the
bare gate (no scoring, p < 0.67) or to amortized per-block
decisions. Doc 28's framing is corrected accordingly; the
protocol must test quality and compute claims separately.

## 3. One-sided bounds corrected

Gaussian one-sided P(Z > 1.64σ) ≈ 5.05% (doc 28/29 ambiguously
cited the two-sided 10%). Distribution-free one-sided:
Cantelli ≤ 1/(1+1.64²) ≈ 27.1% (vs Chebyshev two-sided
37.2%). Coverage rules must declare Gaussian-0.05,
Cantelli-0.27, or Chebyshev-0.37; "1.64σ covers 95%" without
a distributional assumption remains withdrawn.

## 4. Information boundary (rule set)

- Free to the researcher, priced to the organism: the matched
  M0 branch may be used for evaluation at zero marginal
  experimental cost. If any M0 quantity enters a BrainOS
  decision (prediction blending, threshold copying, update
  gating), its full recomputation cost is charged to the
  assisted arm's budget under "investigate", and the arm is
  labeled assisted in every report. Unlabeled assistance
  invalidates the comparison.
- Organism-accessible without charge: its own observations,
  its own lineage archive, declared budgets and permits,
  regime labels it inferred itself.
- Never organism-accessible: other arms' states, simulator
  ground truth (including the regime schedule identity beyond
  what its own inference recovers), held-out seeds and data,
  oracle diagnostics.
- Deploy-time vs experiment-time: replay counterfactuals are
  legitimate experiment infrastructure (like-kind comparison
  of recorded trajectories). They are not an online decision
  procedure unless their compute is budgeted per decision.

## 5. Reference policies and the feasibility verdict (seed 7,
   full 600-tick schedule)

| Policy | Availability | Waste / request | Spend |
| --- | --- | --- | --- |
| Oracle (external bound) | 0.9985 (cap) | 0.00 | 0 (unavailable) |
| Max allocation | 0.9985 | 1.97 | actuation only |
| Best fixed (a=86) | 0.9907 | 1.56 | actuation only |
| Historical quantile 0.9 | 0.9489 | 0.91 | actuation only |
| Frozen EWMA (M0) | 0.8793 | 0.28 | 66k (all nominal) |

Readings: the (0.99, B) constrained intent is feasible
(best-fixed hits target); the oracle bounds waste at 0 for
full service under the cap; the largest *adaptation-shaped*
gap is waste 1.56 → 0 at fixed availability, not availability
itself — no adaptive arm in evidence reaches 0.99 yet. A
fixed allocation remains the organization to beat on the
constrained intent, and any claim that adaptation is required
must survive best-fixed as the null, not just EWMA.

## 6. M0 bit-identity record

Reran Intent-0 seed 7 post-integration: A .8433 B .8213
C .8793 D .8002 E .8499, spends 60k/60k/66k/1348992/4169904,
zero blocked ticks — bit-identical to the frozen evidence.
Attribution reconciles on all arms. Re-tagged books (measured
vs nominal per §1) change records, not behavior.

## 7. Constrained intent (separate condition, frozen wording
   candidate)

min_π E[W_π] s.t. A_π ≥ 0.99, C_π ≤ B, where W is
allocated-but-unserved units, A availability, C flop spend
under the §1 measurement model, B the published cap. Waste is
metered from outcome logs (allocation minus served), never
self-reported by the policy. Original intent preserved
unchanged for continuity; results under each intent are
reported side by side, never merged.

## 8. Remaining blockers for M1 freeze (updated)

Closed this round: op-count audit, M0 identity, break-even
form, bounds, boundary rules, reference frontier, intent spec.
Still open: τ grid / k set / ε level; fresh seals; H replaced
by counterfactual tracking (needs the tally-cost line in the
protocol); nominal-charge sensitivity procedure (0×/10×);
bandit context feature minimal set; the waste-axis Pareto rule
wording; per-block vs per-tick decision accounting format.
No M3+ mechanism may enter the M1 protocol; amendments are
append-only and versioned.
