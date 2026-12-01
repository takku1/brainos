# Evidence: Cumulative Development (doc 69)

Executes doc 68 (frozen at `8f837f0`) on seed pool 720–727, 8 paired
seeds, one run, no re-runs. Raw: `results/cumulative-fixture/
report.json`. Fixture `demo/cumulative_fixture.py`. QUAL untouched.

## Verdicts

| Gate | Measured | Bar | Verdict |
| --- | --- | --- | --- |
| H1 Ratchet (cost) | W/R median cost 0.20; W wins 24/24 | ≤ 0.70; ≥ 16/24 | **SUPPORTED** |
| C1 Negative control | unrelated W/R 1.05 (per gen 1.00, 0.53, 1.46) | [0.85, 1.15] | **PASS** (H1 not confounded) |
| H2 Rogers' paradox | shifted g3 W/R cost 1.00, nMSE 0.94; R wins 5/8 cost, 1/8 nMSE | ≥ 1.2 or ≥ 1.1 with ≥ 6/8 | **REFUTED** |
| H3a Critical choice | inherit 100% in cumulative; shift half NOT ASSESSED (H2 failed) | ≥ 75% | **SUPPORTED** (cumulative half) |
| H3b V near best | V/min(R,W): cumulative 3.98, shifted 1.44, unrelated 0.95 | ≤ 1.15 in every env | **REFUTED** |
| H3c V beats Rnd | 27 wins / 41 ties / 4 losses (38%) | ≥ 60% | **REFUTED** as written |
| H4 Surpass | cumulative g4 W/R final nMSE 0.98 | ≤ 0.75 | **REFUTED** |

## What this says

**The ratchet is real, and it is about cost, not ceiling.** A
generation that inherits its predecessor's weights reaches competence
on a target one component harder at a fifth of the cost of rediscovery,
on every paired seed-generation. The negative control rules out a
generic "trained init helps" story when pooled: on unrelated
successions inheritance is cost-neutral. At the fixed budget, though,
inheritors and rediscoverers end at the same error (H4). Inheritance
buys time, which is exactly the budget the paste's principle wants
freed for exploration, but it does not by itself make a better final
learner here.

**Rogers' paradox does not bite in this substrate.** When the world
changed at gen 3, inheriting obsolete weights cost nothing extra and
ended slightly *better* (nMSE 0.94× R). A TinyNet unlearns stale
structure as fast as it learns from blank, so stale knowledge is not a
liability. This is a substrate property, not a general one: it would
not hold for an inheritor that adopts without further training, or
for a substrate that loses plasticity.

**The critical learner was mispriced.** V's choice was right: it
inherited every time knowledge was valid, and split 50/50 at the
shift, where neither option was better. In the pairs where V and Rnd
chose differently, V chose better 27 of 31 times (exploratory, not a
gate). But V paid for a parallel trial of both candidates (4 epochs
each) when the inherited path needed about 2 epochs to reach
competence. Checking cost four times what it protects against. The
check only earns its keep in the unrelated environment (0.95×).

**Teaching by imitation lost** (exploratory): T cost 6.5× W and 1.3×
R in cumulative. Imitating the predecessor's outputs before learning
the real target spends teacher inference and imitation epochs for a
prior that weight copy delivers for one pass over the parameters.
Consistent with doc 19: distillation pays when weights cannot be
shared, not when they can.

## Implication for BrainOS (design, not yet evidence)

1. Default newborns to inheriting from the closest competent
   predecessor. Blank identity, inherited knowledge (doc 68 principle)
   is supported on cost.
2. Price the check proportionally. Enquist's critical learner is
   *sequential* (copy first, fall back to own learning only on
   failure). The parallel probe tested here is the expensive variant.
   The cheap version, "inherit, monitor progress, reset on stall",
   is the next hypothesis. It needs fresh seeds and a new prereg.
3. Negative transfer needs a substrate where it can happen before the
   checking machinery can show its value: non-plastic inheritance
   (frozen primitives, adopted rules, delegated cells) is where
   Rogers' paradox should be tested next.

## Stop point

No re-runs on 720–727. The communication-compression, meta-teaching
and full valuation items in doc 68 remain out of scope.
