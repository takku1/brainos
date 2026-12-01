# Goal-0 pressure test: representation, scoring, identifiability

## Status

Focused review round per the brief. No implementation, no
freeze. Resolves the two flagged decisions (explanation
representation, competing-explanation scoring) far enough to
freeze on, and records what remains reviewer judgment.
Supersedes nothing; corrects doc 35 where stated.

## 1. Explanation representation (minimal hypothesis format)

Fixed cause→resolution lookup tables are rejected as the
representation: they cannot express predictions, so they
cannot be surprised. Each candidate explanation carries:

- explains: which observations it accounts for;
- predicts: what additional evidence follows if true;
- contradicts: what observation would rule it out;
- distinguishes: which investigation separates it from
  named competitors, at what metered cost;
- resolves: candidate resolutions if true (plural —
  explanations do not own resolutions).

Minimal vocabulary (identical across arms; G2 selects from
it, G3 would extend it — out of scope): {observation-noise,
stale-capability, allocator-mismatch, infeasible-demand,
wrong-model, no-deficiency, unknown}. UNKNOWN / insufficient
evidence is a first-class entry, not an error state; several
episodes below legitimately resolve to it.

Supplied vs constructed is a protocol fact, not a hope: the
vocabulary above is supplied (disclosed, identical for all
arms). G2 success under it establishes evidence-based
selection, explicitly not construction.

## 2. Epistemic vs instrumental scoring, separated

Belief and value are different books:

    P(H_i | E) ∝ P(E | H_i) P(H_i)        (belief)
    V(a) = Σ_i P(H_i | E) ΔU(a,H_i) − λC(a)  (action)

The most probable explanation does not determine the action:
a cheap investigation routinely beats immediately resolving
the likeliest cause. Likelihoods come from disclosed
calibration episodes with known injected causes (run
pre-registration, sealed from runtime), never from runtime
labels — and the calibration set, its size, and its
disjointness from test episodes are part of the frozen
protocol, audited by input-diffing.

Reference ladder (cheapest adequate wins; all three run as
scoring variants, not separate arms): fixed rules (G1
baseline) → evidence tallies without probabilities →
calibrated Bayesian update. Priors start uniform over the
vocabulary; anyone proposing informed priors files where
they came from or withdraws them.

Worked pattern (recorded streams, seed 7/11): a sustained
surprise run raises stale-capability and allocator-mismatch
together; the distinguishing investigation is a probe block
(trainability test) for the former vs a headroom-adequacy
computation (free, from tracked quantities) for the latter.
Learnability failing while headroom math holds isolates
wrong-model/noise; both passing isolates transient noise.

## 3. Identifiability (measured, with named overlaps)

Signature analysis on cause-injected recorded streams:

- over-capacity: capacity-exceedance rate separates it
  cleanly (0.11 vs 0.00 sustained) — the one clean signature.
- oscillate/wrong-model: separated by error magnitude
  (mean surprise ~32 vs ≤15), but magnitude alone cannot
  separate it from extreme noise.
- quiet / noise-spike / level-shift: OVERLAPPING on mean
  surprise (9–11), persistence, and residual variance.
  Single-tick signatures cannot separate them; sequential
  plus interventional evidence is required (post-window
  re-observation distinguishes transient spikes; probe
  training distinguishes stale capability).
- allocator mismatch: requires the dissociation signature
  (shortfall high AND probe error low). With EWMA-only
  prediction both are bad, so the dissociation is
  confounded — flagged: this signature needs a competent
  reference predictor, otherwise it misattributes.

Challenge conditions ship in the protocol: ambiguous
episodes (overlapping signatures), mixed-cause episodes
(noise spike riding a level shift), and unidentifiable
episodes where abstention/uncertainty is scored correct.
The environment must NOT be calibrated so G2 always
succeeds; challenge-episode performance is reported
separately from clean-episode performance.

## 4. Stronger controls

- Goal, investigation, and resolution selection are scored
  separately: an arm may win diagnosis while losing on
  investigation economy, and that split verdict is
  recorded, not averaged.
- Direct action-selection baseline (no explicit records):
  fixed surprise→action map with no explanation or goal
  objects. If it matches the deliberative arm, explicit
  records contributed auditability only — stated, not
  hidden, since auditability is a requirement either way.
- G0 splits into scheduled-learning (trains on schedule,
  the M0 analog) and no-development (frozen weights).
  "Do nothing" and "do the default" are different claims.
- Statistics: paired episodes across arms (same seeds),
  uncertainty intervals on all rates, pre-registered
  meaningful effect sizes, and replication beyond two
  seeds — N fixed at freeze from the variance observed
  in calibration, not from convention.

## 5. Activation, variability, selection (measured)

Three mechanisms tested on recorded episodes (seed 11):

- fixed threshold: fast (delay 0–3 ticks) but chatty —
  21–28 fires/100 ticks, 7 pre-onset false fires on
  quiet episodes. Investigation budget would explode.
- accumulator with decay: 1 pre-onset false fire, but
  delay of 41 ticks on a fast-adapting shift — detection
  races adaptation, and the learner can absorb the change
  before the alarm trips. Detection and learning rates
  are coupled; they cannot be tuned independently.
- bounded epsilon-greedy: adds uniform waste (3–7 random
  investigations per 100 ticks) with no targeting gain.

Recommendation: threshold-gated accumulator with hysteresis
(fire fast on large surprise, confirm via persistence,
decay on quiet), with false-trigger and delay rates logged
as calibration metrics — plus the coupling finding above
as a standing caution. No neural activations, no
metaplasticity, no randomness beyond a justified epsilon
floor (currently unjustified: remove unless calibration
shows unmodeled-cause coverage). These are enabling
mechanisms under test, never emergent behavior.

## 6. Objective and negative-control correctness

Headroom sweep on the full schedule (EWMA always-update):
1.00→0.817/0.19, 1.15→0.879/0.28, 1.30→0.922/0.38,
1.50→0.951/0.52, 2.00→0.977/0.85 (availability/waste).
Findings: (a) even h=2.0 misses 0.99 — the target is not
trivially satisfiable by cranking headroom, answering the
trivialization worry with numbers; (b) diminishing returns
are steep past 1.5 (+63% waste for +2.6pp); (c) max-alloc
sanity control stands (0.9985/1.97). The constrained intent
is non-degenerate: no tested policy reaches (0.99, low
waste), and the gap is allocator-shaped, not learner-shaped.

Infeasibility inference rule (legitimate form): report
infeasible iff, over a trailing window, allocation sat at
cap while shortfall persisted AND probe error stayed small
relative to shortfall (tracking adequate → not a learning
problem) AND P(d > cap) estimated above 1 − target with
margin. Prediction failure with adequate tracking is
evidence about the world, not an excuse for more training.

Negative controls penalize unjustified or persistently
wasteful training without requiring perfect causal
knowledge: train-through-quiet, train-through-pure-noise,
and train-past-infeasibility-report each fail the arm
regardless of availability score. A justified-but-
unsuccessful investigation (right evidence sought, cause
genuinely ambiguous) is scored separately from
unnecessary development — the ledger distinguishes
well-chosen bets that lost from unchosen spending.

## 7. G2 vs G3, adaptive vs fixed diagnostics

Preserved: G2 = selection from supplied vocabulary;
a G2 win is evidence-based instrumental selection, not
construction, not hierarchy. Adaptive diagnostics (rules
that update across episodes) vs fixed-model inference is
a separate achievement axis with its own entry criterion:
adaptive wins only if it beats the frozen scoring rule on
held-out episodes after the freeze — no moving the
diagnostician mid-experiment. G3/G4 entry criteria from
doc 35 stand (G2-beats-G1 twice; a G3 success to recurse
on).

## 8. Freeze readiness and verdict

Resolved: minimal vocabulary (§1); belief/action split
with reference ladder (§2); identifiability map with named
overlaps and challenge conditions (§3); separated control
scoring (§4); activation recommendation with measured
trade-offs (§5); objective non-triviality with numbers
(§6: target not headroom-trivial, max-alloc bounded by
waste); infeasibility rule (§6); G2/G3 boundary (§7);
termination bounds carried over from doc 35 (explicit
caps, independent of pricing).
Remaining reviewer decisions (not analysis): cause-
injection severities; N (replication count) from
calibration variance; τ/bound/epsilon values;
headroom-adjustment bounds; abstain baseline definition;
challenge-episode mix. With those set, the protocol is
freezable. Verdict: CONDITIONALLY READY — no further
research round required before the freeze vote, only
the parameter decisions above, which are judgments,
not discoveries.
