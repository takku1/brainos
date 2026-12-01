# Correctness and objective-adequacy pass (doc 29)

## Status

Pressure-test of doc 28 prior to any M1 freeze. Each section
either verifies, downgrades, or corrects a doc-28 claim, with
numbers from executed checks on recorded Intent-0 streams (no
learning involved — arithmetic on observed demand). Verdict
changes are listed in §9; nothing here implements a mechanism.

## 1. The availability-only objective is degenerate

Replay the simplest controller — allocate maximum capacity every
tick, no prediction, no learning — on the Intent-0 demand
streams (seed 7):

| Regime   | Availability | Waste per unit requested |
| -------- | ------------ | ------------------------ |
| steady   | 1.0000       | 2.82                     |
| surge    | 0.9969       | 1.07                     |
| retarget | 1.0000       | 3.85                     |
| volatile | 1.0000       | 2.08                     |

A zero-intelligence policy scores 0.997–1.000 on the primary
objective. Served demand is monotone in allocation and
allocation is unpriced, so maximum allocation is optimal for
this isolated objective. The frozen M0 reference (EWMA, 0.87)
does not establish that intelligence is required — only that
EWMA beats fixed baselines under the same free-allocation rule.

Required correction: every future comparison includes the
max-allocation controller as an analytical sanity control. If
no adaptive arm beats it on availability, the experiment is
testing efficiency and waste discipline, not capability — and
must say so. This does not redesign the environment; it
correctly labels what the existing one rewards.

## 2. External reporting is not internal economics

Doc 28's Pareto triple (availability ↑, compute ↓, waste ↓) is
retained for evaluation. But a reported axis the organism
cannot see does not change its decisions. Two separate objects:

- original intent (preserved, frozen history intact):
  availability target under a compute cap, allocation unpriced;
- resource-efficient service intent (new, separate experimental
  condition — never a silent amendment to the original):

      min_π E[W_π]  s.t.  A_π ≥ A_target ,  C_π ≤ B

  with W allocated-but-unserved units, A availability, C flop
  spend. Constrained form, no scalar exchange rate invented.

P4-style predictions (updates concentrate post-boundary when
waste is priced) are testable only under the second intent.
Under the first, staleness remains rationally invisible — the
replay in §6 of doc 28 already showed why.

## 3. Newsvendor reference and the 1.15 multiplier

For underage cost c_u and overage cost c_o per unit, the
single-period optimum is the critical fractile
a* = F_D^{-1}(c_u/(c_u+c_o)) [standard result, verified against
references]. At 9:1 the optimum is the 90th demand percentile.

Measured on Intent-0 streams: 1.15× the regime mean covers only
0.55–0.60 of ticks. The fixed multiplier is roughly a median
rule, not a tail rule — availability comes almost entirely
from tracking, not margin. Under spike regimes no unbiased
tracker at this headroom suffices; the allocator, not the
learner, is the binding constraint there. Allocator redesign
stays out of M1 scope, but M1 results must be reported with
this ceiling acknowledged, and the quantile form is the
analytical reference for any future allocator work.

## 4. Verdict revisions (doc 28 corrections)

- "Skipping reduces variance only" → downgraded to conditional.
  Measured on drift + noise: selective updating worsens lag
  bias (−1.975 → −2.248 per tick at drift 0.5, α=0.2) while
  slightly shifting stationary bias (+0.036 → −0.042).
  Selection changes bias; direction is regime-dependent. The
  variance-reduction claim holds only under stationarity.
- "Availability gains below 1pp" → withdrawn as a bound,
  restated as a heuristic prediction. An MSE decomposition
  cannot prove an availability bound (availability is
  thresholded, asymmetric, and allocator-mediated). P5 remains
  a prediction with acceptance criteria, not a lemma.
- "Self-regulation cannot diverge" → conditional on
  stationarity and the myopic horizon. Under drift the rule
  chases with lag (above); under shifting regimes the
  threshold estimator itself lags. No general stability claim.
- Probabilistic coverage → stated two ways from now on:
  Gaussian assumption gives P(violation) ≈ 0.10 at z=1.64;
  distribution-free Chebyshev gives ≤ 0.372. The rule must
  declare which it uses; "1.64σ covers 95%" without a
  distributional assumption is withdrawn.
- "Counterfactual abstention is free" → withdrawn. Scoring
  needs compares plus running tallies (~2 flops + 2–3 intops
  per tick on top of the gate). Full gate cost ≈ 2–3 flops +
  ~5 intops against C_u = 3 flops: the flop break-even
  tightens to roughly p < 1/3, possibly worse. The replay skip
  fractions (p_update 0.26–0.46) sit on the knife-edge — the
  gate's compute case is marginal-to-negative once scoring is
  counted, and must rest on amortization (§6), quality, or the
  waste axis instead.
- "Regime-conditional estimation justifies specialization" →
  weakened to "motivates a specialization *candidate*". A
  single adaptive model with regime-conditioned gain (or a
  per-regime estimator pair plus a detector, detector cost
  counted) is a required competing explanation. Behavior
  specialization and organizational specialization are
  different claims; only the second authorizes cells.

## 5. Bandit break-even with all costs included

Per-tick metacognition is impossible on compute (unchanged).
Per-block metacognition must now clear three cost layers:

    p < 1 − (C_decide + C_replay/R) / (N · C_u)

where C_decide is the per-block posterior/sampling cost,
C_replay the counterfactual evaluation cost, R the replay
period in blocks, N ticks per block. Deterministic full replay
of a 100-tick block costs on the order of the block itself
(~2–3k flops vs ~300 flops of update savings at 50% skip) —
exact replay as a routine reward is uneconomical and is
withdrawn as the default. Cheaper causal controls, in order
of preference: (a) the matched M0 branch already running in
the comparison (zero marginal cost — the experiment pays for
the control anyway); (b) analytic model-based bounds; (c)
sparse replay with the inequality above satisfied. The
protocol must name which it uses per decision type.

## 6. Reasoning-capability contract (proposal)

Analytical knowledge entries carry, at minimum:

    claim / premises (measured inputs with provenance) /
    derivation / conclusion / applicability conditions /
    evidence status / invalidated_if / computational cost

First entry (instantiating the form): the break-even lemma —
premises: counted op costs; conclusion: p < 1 − C_g/C_u;
applicability: same learner implementation, same cost model;
invalidated_if: update/gate implementation changes, or a new
cost category appears; cost: one replay analysis, ~0 marginal
flops to the experiment. A conclusion whose premises change
(e.g., TinyNet replaces EWMA) is automatically stale — the
contract, not vigilance, enforces this.

## 7. Red-pen disposition (doc 27 → required changes)

Max-alloc sanity control: added to every comparison (§1).
Waste pricing: separate constrained intent, not a chart axis
alone (§2). Newsvendor: analytical reference recorded; no
allocator change in M1 (§3). All six verdict downgrades above
(§4). Counterfactual abstention: scored on intent outcome
(availability with waste axis), costed fully (§4–§5). Noisy
regime handling: conditional models compete before cells (§4).
Bandit costs: full accounting with replay term (§5).
Reasoning contract: proposed form with worked first entry
(§6).

## 8. What remains open (blockers unchanged in kind)

E0 allowance arms and anti-starvation constants; true cold
start with no structural neighbors; spawn plus symmetric
collapse semantics; investigation operation and pricing;
revalidation horizon; infeasibility thresholds; minimal bandit
context set. Plus two new ones from this pass: the waste-axis
Pareto rule (needs the constrained-intent condition frozen
alongside it), and M0 bit-identity rerun under the re-tagged
books. Protocol freeze still withheld.
