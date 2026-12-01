# Goal-0 frozen protocol v1

## Status

FROZEN for implementation and scientific evaluation. Do not
amend without a versioned protocol amendment and re-freeze.
Docs 20–36, M1, and all evidence stand unchanged. Review
decisions that fixed each parameter are recorded; nothing
below was tuned against held-out results (held-out seeds
are minted here for the first time).

## 1. Corrections applied (from the authorization)

- UNKNOWN is an epistemic state, not a hypothesis: no prior,
  no likelihood. It resolves to defer-and-monitor or
  investigate-by-schedule, never to a random objective.
- Identifiability claims are narrowed to the tested
  signatures (see §4); failure of a signature proves
  insufficiency of that signature.
- Headroom sweep bounds the tested policy family only.
  Infeasibility is reported per §6, distinguishing
  environmental, model-family, allocator, and resource
  causes.
- Capacity-exceedance uses Wilson lower bounds matched to
  the availability metric (§6).
- All computations are accounted, including tally updates,
  headroom arithmetic, and reference-policy evaluation
  (§5).

## 2. Environment and causes

Base: Intent-0 service demand, steady regime, 100-tick
episodes. Cause injection per episode (disclosed here,
sealed at runtime):

| Cause | Severity bands |
| --- | --- |
| none (quiet) | — |
| observation noise | mild σ=6, substantial σ=15 (ticks 30–49) |
| level shift | mild +10, substantial +25 (tick 30 onward) |
| spiky demand (allocator stress) | +40 with p=0.15 |
| over-capacity | ×2.5 scaling |
| wrong-model (oscillation) | period-6 alternation 20/80 |
| mixed (noise-mild + shift-substantial) | ambiguous challenge |
| mild noise (σ=3) | unidentifiable challenge vs quiet |

Calibration (seed 21, disclosed): ordinary EWMA adaptation
recovers to trailing availability 0.93–0.98 on
quiet/mild/shift/mixed episodes, 0.74–0.87 on
spiky/over-capacity/oscillate. Interventions owe their
justification to the second group plus waste reduction in
the first — never to activity alone.

## 3. Organism and actions

One EWMA predictor (α=0.2, frozen M0 form), allocator
1.15×default with adjustable headroom h in [1.0, 2.0],
abstain-to-baseline (fixed allocation 40), investigate
actions: probe training block (metered), extra observation
(metered as one measurement tick), headroom-adequacy
computation (counted flops). Report-infeasible action.
Hard bounds, identical across arms: max 3 investigation
actions per episode, per-episode investigation spend cap
5% of episode compute budget, 100-tick episode cap, ONE
developmental objective per episode (no recursion;
recursion is G4).

## 4. Activation (predeclared procedure, calibrated result)

Procedure (fixed before calibration): minimize total
investigation triggers subject to detecting all
substantial shifts within 15 ticks; ties broken toward
fewer parameters. Result on calibration episodes:
threshold-gated accumulator (τ_lo=8, bound 5, decay 1)
detects all substantial causes within 13 ticks with 1
false fire per 100 quiet ticks; fixed threshold fires
23–44× (rejected on cost). Accumulator misses fast-
adapting shifts (delay couples to learning rate —
recorded limitation, not a tuning problem).

## 5. Accounting (all paths metered or labeled nominal)

Per-tick: predict, gate, tally updates, allocator
arithmetic, permit+hold+charge+journal+ack. Probes:
engine-metered where the engine meters (train/infer/
measure), nominal-fixed where it does not (actuation 100,
predict 200, EWMA update 6 — carried over, sensitivity
required per doc 30). Reference policies (max-alloc,
best-fixed, quantile, oracle, M0 rerun) are computed
offline from recorded streams; their cost is experimental,
never charged to arms, and never visible to the organism
(input-diffed at every step).

## 6. Infeasibility and abstention

Report infeasible iff over trailing-30 ticks with
allocation at cap: Wilson lower bound of P(demand > cap)
exceeds 1 − target + 0.02 margin. Abstain = allocate
baseline 40, counted normally in availability (it acts,
conservatively). Blocked (permit/budget refusal) = zero
allocation, counted as unserved — distinct books.

## 7. Arms and controls

G0-none (frozen weights, never trains — pure no-
development baseline); G0-scheduled (trains every block,
M0 analog); G1 fixed rules (published mapping);
G2 scored selection (likelihoods from disclosed
calibration episodes §8, uniform priors unless
calibration justifies otherwise); random admissible
selection (uniform over affordable objectives);
oracle-as-judge (sealed correct cause + best known
resolution; never organism-visible; input-diff audited).

## 8. Calibration provenance (C0 set, disclosed)

Seeds 21 (development). Likelihoods fitted on C0
episodes only. Likelihood family: per-cause surprise-
magnitude histograms (10 bins) + persistence-rate
Bernoulli + headroom-adequacy rate; independence assumed
between features and flagged. Test episodes use fresh
seeds 31–78 (48 episodes, balanced across bands) and
fresh held-out seals 9021/9022 (refused by training
paths; runner asserts disjointness from 9001/9002,
9011/9012). G1 mapping and G2 likelihoods frozen here;
no refit after first held-out access.

## 9. Statistics and stopping

Primary endpoint: objective appropriateness rate
(correct-cause objective / episodes), G2 vs random at
matched spend, one-sided α=0.05, power 0.8 for 0.75 vs
0.50 → n=48 episodes per arm, balanced bands. Secondary:
availability_full (blocked=unserved), waste, spend split,
negative-control pass rate (must be 1.0 on do-nothing/
no-train/report-or-retire cases or the arm fails
regardless of availability). Paired episodes, uncertainty
intervals on all rates, pre-registered Δ=0.15
appropriateness / Δ=0.03 availability. Interim variance
check (blinded) permits sample-size re-estimation upward
only. Stop on budget exhaustion or futility (G2 below
random at interim with predictive probability < 0.1 of
success).

## 10. Verdict criteria

- Engineering gate (all required): deterministic replay,
  conservation, authority enforcement, complete
  provenance, information-boundary audit pass, explicit
  termination, negative controls, no modification of
  existing capabilities or experiments.
- Scientific pass requires: G2 > random on
  appropriateness at matched spend; negative controls
  clean; no tuning evidence (held-out seals intact,
  calibration/test disjointness verified).
- Split verdicts mandatory: formation success and
  resolution success reported separately; a correct
  objective with failed resolution is not a pass.
- Null and negative results are findings. A G2 loss to
  G1, to random, or to no-development is publishable
  evidence about explicit diagnosis at this scale —
  not a failed experiment.

## 11. Unresolved by design (not blockers)

τ/bound/decay values are frozen as calibrated; their
re-tuning belongs to a future adaptive-diagnostics
protocol (G2-beats-G1-twice entry). Mixed/ambiguous
episode weights, re-validation horizon, and the
multifinality extension await the multi-intent setting.
