# Goal-0 Protocol Amendment v1.2 (narrow, re-frozen)

## Status

AMENDMENT to docs 37 (v1) + 46 (v1.1), both preserved unchanged.
Adopted before any held-out access (seals 9021/9022 untouched,
no test episode run under v1.1). Supersedes doc 46 only where
stated. Corrects four review findings; no architecture change.

## 1. Power recalculated on the primary denominator (corrects doc 46 §5)

Doc 46 counted all 64 episodes, but mixed/unidentifiable cells
are excluded from the primary endpoint, leaving 48 primary
episodes (6 clean cells × 8) — simulated McNemar power ≈0.76 at
the doc-46 effect (0.75 vs 0.50, conditional independence),
below the 0.80 target. (Counting mild bands as also excluded
would give 40; this implementation has no mild primary cells,
so 48 is the operative count — either way, underpowered.)

Correction: **80 paired episodes per arm, seeds 31–110**
(10 per cell × 8 cells; **60 primary**). Simulated McNemar
power at n=60 primary: ≈0.84 under independence-discordance,
≥0.80 under weaker discordance at the same marginals. Interim
blinded re-estimation (upward only, multiples of 8) stands.

## 2. Matched spend: opportunity vs expenditure (clarifies doc 46 §4)

Identical ceilings establish **matched resource opportunity**,
not identical expenditure. Reports must state both: the ceiling
(50,000/episode, all arms) and each arm's actual charged spend
(mean, distribution, spend split). Appropriateness-per-10k
spent (doc 46 §4) is a co-primary reporting column, so an arm
cannot win the appropriateness comparison merely by spending
more of an identical allowance.

## 3. Valuation scaling (specifies doc 46 Table B)

`V(a) = W · Σ_i P(H_i|E) · B(a, H_i) − λC(a)` with **λ = 1
after conversion**: B is expected appropriateness (0–1,
dimensionless) and **W = 2,500 flop-equivalents per unit of
expected appropriateness** — the investigation sub-ceiling, so
an action is worth taking only if its expected appropriateness
gain, priced at the full investigation allowance, covers its
charged cost C(a) in flop-equivalents. Utility and cost are
thereby in the same unit (flop-equivalents) before λ applies.
Sensitivity to W ∈ {1,250, 2,500, 5,000} is reported; a verdict
that flips within that range is "W-sensitive", not a pass.
Low-confidence rule: if max posterior < 0.45, G2 selects
unknown/defer regardless of V (doc 37: UNKNOWN is a state).

## 4. What beating D1 does and does not show (corrects doc 46 §1.3)

D1 is a simpler fixed action map, not a Bayesian decision-maker
minus goal records. Therefore: **beating D1 is removed as a
pass condition.** The G2–D1 comparison is reported descriptively
and interpreted only as "the deliberative pipeline (diagnosis +
scored selection + records) vs a fixed surprise→action map on
this task". Isolating the value of explicit goal representation
itself would require a control with identical belief machinery
and no records; that control is not in this protocol, and no
claim about representation alone may be made from Goal-0.

## 5. Full success requires task improvement (restores doc 35 §5)

Objective appropriateness alone no longer carries the verdict.
Scientific outcomes are three-valued:

- **Formation pass**: doc 46 §1.1–1.2 (G2 > random and G2 > G1
  on appropriateness, paired CIs excluding 0) with negative
  controls clean;
- **Developmental success** (the full claim): formation pass
  AND paired second-half availability improvement of G2 over
  G0-scheduled ≥ Δ=0.03 (pre-registered, doc 37 §9) with CI
  excluding 0, at matched opportunity (spend reported per §2);
- **Formation-only**: formation pass without the task
  improvement — reported as such, never upgraded in prose.

Resolution success rate (chosen resolution produced its
intended effect, per cause) continues to be reported separately
from both (docs 37/46, unchanged).

## 6. Re-freeze

Frozen on adoption. Implementation and test execution may
proceed under v1.1+v1.2; held-out seals remain sealed until the
calibration artifact (doc 46 Table B) is hash-recorded. Any
further substantive change requires v1.3, written before
held-out access.
