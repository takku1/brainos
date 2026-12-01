# Analytical foundations for M1 (doc 28 — derivation round)

## Status

Reasoning round output. No implementation, no environment change,
no protocol freeze. Claims carry explicit verdict states borrowed
from mathematical-discovery practice: KNOWN_RESULT (standard
mathematics reproduced with provenance and numeric check),
LEMMA_PROVEN (exact statement proved under stated assumptions;
applicability to Intent-0 not yet tested), EMPIRICALLY_SUPPORTED
(needs the M1 run). Anything else is marked open. A
counterexample to a construction is recorded, never silently
dropped — §8 contains one the author generated against their own
prediction.

## 1. Break-even with honest operation categories

Per-tick costs, measured by op counting on the M0 code path:

- update: `est + α(d − est)` = 1 sub + 1 mul + 1 add = **3 flops**,
  plus 1 store (memory op, tracked separately);
- surprise gate: 1 sub (flop) + abs + compare (**2 integer ops**).

Integer ops, comparisons, branches, and memory traffic are not
floating-point arithmetic and are not booked as FLOPs. The gate
costs 1 flop unconditionally and 2 intops unconditionally; the
update costs 3 flops when taken. Flop-only break-even:

    p < 1 − C_g/C_u = 1 − 1/3 = 0.667

where p is the update fraction. The gate additionally spends a
fixed 2-intop tax per tick regardless — under the stated
assumption that integer ops are negligible beside flops on the
target hardware (flagged for sensitivity; §10). With the
candidate's provisional counts the gate must skip more than a
third of updates to save any flops at all.

Consequence already derivable: a per-tick Thompson bandit with
C_g ≈ 30–50 flops (Beta sampling, posterior maintenance,
context acquisition — each counted, none nominal) against
C_u = 3 can never satisfy p < 1 − C_g/C_u. Per-tick metacognition
cannot pay for itself through update avoidance. It can only pay
through prediction quality — a different benefit, separately
tested. Per-block metacognition (N = 100) amortizes to
C_g/N ≈ 0.4 flops/tick and needs only p < 0.87. [LEMMA_PROVEN
under stated op counts; op counts await code-review confirmation.]

## 2. EWMA error anatomy

For d_t = μ + ε_t stationary, noise variance σ², gain α:

    Var(d̂) = α/(2−α) · σ²            [KNOWN_RESULT, checked:
    simulated 4.070 vs 4.000 at α=0.2, σ²=36]

Convergence: 95% step response in ≈3/α ticks (15 at α=0.2).
Ramp drift of slope δ/tick: steady-state lag −δ(1−α)/α (−4δ at
α=0.2). Step response decays (1−α)^t.

Total error = bias² + variance. The diagnose numbers (doc 22
evidence: per-regime MSE 0.004–0.24 normalized vs noise floors
≈0.0004–0.0036) show Intent-0 error is bias-dominated roughly
20:1 — tiny-net underfit and EWMA lag, not noise-chasing.
Skipping updates can only shrink the variance term. Therefore
M1's availability upside is structurally small (<1pp
predicted); its prize is compute saving, not accuracy. Any M1
arm claiming large availability wins over M0 is suspect until
the bias term is explained. [LEMMA_PROVEN + measured inputs.]

## 3. Adaptive gain, selective updating, Kalman comparison

Scalar random walk μ_t = μ_{t−1} + w_t (var Q), d_t = μ_t + v_t
(var R). Steady-state Kalman gain [KNOWN_RESULT, checked:
iterated Riccati gives K* = 0.2702 for Q=1, R=10]:

    K* = P⁻/(P⁻+R),  P² + PQ − QR = 0.

EWMA(α=0.2) is the steady-state Kalman filter for Q/R = 0.05 —
slow drift, moderate noise. Intent-0 regimes violate any single
Q/R: retarget is an abrupt parameter jump (transient Q huge),
volatile is noise-dominated (R huge). One fixed gain cannot cover
both; the optimal gain varies by regime. That is the analytic
case for regime-conditional estimation — and it doubles as the
M3 entry criterion: if regime-conditional Q,R estimation beats
global estimation on held-out error, conflicting regimes are
demonstrated and specialization has earned a hearing. No new
mechanism is assumed to reach this conclusion.

Myopic-optimal update rule (one-step, stationary μ over the
horizon). Post-update error e′ = (1−α)e + αε gives expected
reduction α(2−α)E[e²] − α²σ². Update iff

    E[e²] > [α²σ² + λC_u] / [α(2−α)].

E[e²] is estimated from the surprise EWMA minus the noise floor
σ̂² (both measured). Self-regulation property: at steady state
the left side equals the λC_u→0 threshold exactly, so the rule
is indifferent there — skipping lets error grow past threshold
and triggers updating. It cannot diverge by construction.
[LEMMA_PROVEN under stationarity, known σ², myopia; σ̂²
estimation error is the stated fragility.]

Worked volatile example (σ²=0.0036 normalized, α=0.2):
threshold ≈ 0.0004 = steady-state variance. The rule updates
roughly to hold the estimate at its fixed point — a thermostat,
not a predictor.

## 4. The allocator, not the learner, binds in spike regimes

Coverage requires 1.15·d̂ ≥ d, i.e. d̂/d ≥ 0.8696: underestimates
beyond ≈13.04% of actual demand go unserved [exact arithmetic].
Overprediction wastes allocation, which the availability
objective does not penalize — allocation units are free in
Intent-0. Consequences:

- A symmetric |d−d̂|>τ gate is the wrong shape. Underprediction
  risks unserved demand (primary objective); overprediction
  risks only waste (currently unpriced). The gate should be
  downside-sensitive by derivation, not by tuning.
- Coverage-bound skip rule: with trailing per-tick change
  distribution of scale σ̂_Δ, skip iff margin 1.15·est − d_t ≥
  z·σ̂_Δ (probabilistic; a max-based bound is vetoed by noise
  spikes — measured: trailing-max skips only 4–17%, while z=1.0
  skips 54–74%). The residual ε risk is declared, not hidden.
- The same rule answers two M1 questions at once: within a
  stable regime margins cover typical moves (knowledge
  sufficient → skip); after a shift the margin fails and every
  tick updates (knowledge obsolete → learn).
- Spike regimes (retarget: demand spikes ≫15% above any
  unbiased mean) cannot be served by any unbiased tracker at
  1.15 headroom — the binding constraint is allocator headroom,
  not learning. Allocator redesign is out of M1 scope and is
  recorded as the identified bottleneck for those regimes.

## 5. Staleness without H, via free counterfactuals

The organism observes demand every tick regardless of acting,
so it can score the abstention policy counterfactually at ~2
intops per tick: served_base = min(40, d). Abstain iff
E[err²_est] > E[err²_base], both from running tallies (est error
via surprise-minus-noise-floor). No H parameter is needed; H=50
is withdrawn and replaced. The staleness question becomes "is
the baseline currently beating me?" — answerable exactly and
continuously. [LEMMA_PROVEN under the stated estimators.]

## 6. What the replays actually showed (supporting analysis,
   not experiments — no learning occurred)

Counterfactual replay of the coverage rule on recorded streams
(seed 7):

- z=1.0 skips 54–74% of updates; availability 0.964–0.990
  single-regime, 0.994 multi-regime.
- z=1.64 skips 1–17%; availability at or below the z=1.0 level.

The z=1.0 "improvement" over updating is partly degenerate:
a frozen high estimate over-serves, and availability does not
penalize waste. This was caught by analysis before any
experiment ran — the advertised value of this round. Required
protocol correction: the M1 comparison is Pareto over
(availability ↑, flop spend ↓, allocation waste ↓), with waste
a first-class axis; a frozen-overestimate policy must show up
as wasteful, not as victorious. Frozen Intent-0 evidence is
unaffected (identical allocator, no abstention there).

Boundary-concentration check (prediction P4 as originally
stated): updates do NOT cluster post-boundary (17/73 within 15
ticks) — refuted as stated, counterexample retained. The
revised claim is conditional: boundary concentration is
predicted only when over-allocation is penalized, i.e. when
staleness actually costs. Without waste pressure,
obsolescence is invisible to availability. This strengthens,
not weakens, the case for pricing waste.

## 7. Bandit action spaces, disambiguated

- Per-block τ selection: action space = threshold grid, reward =
  next-block intent delta versus a deterministically replayed M0
  counterfactual branch (exact causal control, replay flops
  counted). Amortized cost admits break-even (§1). This is the
  M1-bandit.
- Per-tick update/skip bandit: runs as a negative control with
  the falsifiable prediction that it loses on total spend
  (§1 arithmetic). Its failure would be evidence, not a bug.

Regime observability ruling: the simulator's regime label is
declared context (privileged); organism-computable features
(surprise, ticks-since-update, error EWMA, baseline tallies)
are inferred context. M1 decision paths admit inferred context
only. intent01's deploy_choice(regime) is flagged as privileged
information: Intent-0 evidence stands as a matched-privilege
comparison, and M1 must use global deploy choice or inferred
context. Sensitivity note required.

## 8. No family ceilings from single configurations

Doc 27 §7's "capability-limited (EWMA family ceiling)" is
withdrawn as worded. Missing the target while updating every
tick establishes an M0-configuration ceiling only. Family
claims require the (α, allocator, abstention) grid. Same rule
binds future claims about TinyNet.

## 9. M0 preservation and measurement model v2

M0 is bit-identical Intent-0 C (always update, never abstain,
no H): policy frozen, books re-tagged. Ledger entries carry
(flops|intops|memops|rng, measured|nominal); nominal charges
require a sensitivity run (0×/10×) with invariance required for
any verdict. Governance spend (permits, journaling, accounting)
is recorded in native units under physical cost, never folded
into flop budgets without a defined conversion — which is not
provided here and must not be improvised per-experiment.

## 10. Reasoning as a priced capability (architectural)

Elimination-grade derivations (break-even, coverage bound)
need only soundness: they forbid regions of design space
cheaply. Selection-grade derivations need calibrated inputs
(σ̂², Δ̂, λ) with assumption lists; their assumptions are
measured quantities with error bars. Every analytic result
ships with its falsifier and the experiment that would falsify
it. Offline reasoning costs the experiment nothing, but a
derivation depending on an unmeasured quantity is a hypothesis,
not a result. The falsifiable predictions below are the
handoff to the protocol.

## 11. Derived predictions for the protocol (acceptance-bound)

- P1 (compute): achievable update fraction < 0.67 while holding
  availability within 1pp of M0. Replay supports: z=1.0 gives
  p ∈ [0.26, 0.46]. Accept iff M1-surprise reproduces p<0.67
  with availability_full within 1pp of M0 rerun.
- P2 (asymmetry): downside-sensitive gate ≥ symmetric gate on
  availability at ≤ spend. Accept on Pareto dominance.
- P3 (bandit overhead): per-tick bandit loses on total spend;
  per-block τ-bandit matches M0 availability at lower update
  spend. Acceptiff both halves hold — a win on only one half
  is inconclusive.
- P4 revised (obsolescence): post-boundary update concentration
  holds only with waste priced; without it, staleness is
  invisible. Accept iff the Pareto comparison with the waste
  axis shows concentration tracking waste pressure.
- P5 (bias dominance): M1 availability gains over M0 < 1pp
  (errors are bias-dominated; skipping trims variance only).
  An availability win larger than this rejects the error
  analysis, not just the protocol.
- P6 (specialization criterion): regime-conditional Q,R
  estimation beating global estimation on held-out error
  constitutes evidence of conflicting regimes (M3 entry).
  Accept iff the gap exceeds the noise floor with replication.

## 12. Red-pen disposition (doc 27 corrections)

| Issue | Disposition |
| --- | --- |
| Bookkeeping counted as FLOPs | measurement model v2 (§9); op categories separated |
| Thompson sampling cost | counted exactly: sampling + posterior + context + control eval; per-tick variant predicted to fail (§1, §7) |
| M0 frozen reference | bit-identical policy; re-tagged books only |
| Bandit definition | disambiguated into per-block τ selection vs per-tick negative control (§7) |
| H=50 | withdrawn; counterfactual baseline tracking (§5) |
| Matched expenditure | Pareto over (availability, spend, waste); actuation-timing note: identical charges exhaust budgets at different times — report exhaustion ticks; availability_full is robust to it |
| Regime label | declared vs inferred context; deploy_choice privilege flagged (§7) |
| Family ceiling | single-configuration language only (§8) |
| Nominal actuation | matched by construction; 0×/10× sensitivity required |

## 13. Verdict states for this document

KNOWN_RESULT: EWMA variance law, Kalman steady-state gain,
break-even arithmetic, headroom fraction (all reproduced with
provenance and numeric checks: 4.070 vs 4.000; K*=0.2702;
p<0.667; 13.04%).
LEMMA_PROVEN: myopic update rule with self-regulation,
probabilistic coverage-bound skip, counterfactual abstention,
amortized-overhead viability, staleness-invisibility without
waste pricing. Each under its stated assumptions.
EMPIRICALLY_SUPPORTED: nothing here yet — that is the
protocol's job.
Explicitly not claimed: any applicability result, any
superiority result, any family-wide ceiling.

## 14. Open empirical questions remaining

1. Measured op counts for gating/posterior code (confirm §1
   inputs by inspection).
2. τ grid, k set, ε level, and the 0×/10× actuation
   sensitivity (protocol parameters, not derivations).
3. Fresh seals and M0 bit-identity rerun.
4. Whether per-block τ-bandit beats fixed τ on availability
   (P3 second half).
5. Whether regime-conditional estimation beats global (P6).
6. The waste-axis Pareto frontier shape (does anything occupy
   the high-availability/high-waste corner legitimately?).
7. Allocation-unit economics, if waste pricing proves
   insufficient to separate policies.
