# Minimal-origin experimental specification (DESIGN — not frozen)

## Status

Design round output for review. No protocol freeze, no
implementation, no environment redesign. Unresolved questions are
listed explicitly at the end; the protocol must not be frozen until
they are answered.

## 1. Minimum viable initial organization

The initial system is the smallest governed loop that can receive
an intent and act on it:

- one intent record (objective, targets, constraints, budget,
  horizon) persisted in the store;
- one adaptive capability (the Intent-0 EWMA monolith, arm C:
  ~88k flops for ~0.87 held-out availability);
- observation, fixed-shape allocator, outcome books, and an
  abstain path (baseline allocation when the predictor reports
  insufficient confidence);
- every action under an operation-bound effect permit against a
  capped budget, journaled and reconciled.

The monolith is the first capability, not the architecture. The
question each round answers is whether a specific additional
freedom earns its keep.

## 2. Developmental arms (freedom ladder)

All arms share the Intent-0 environment, seeds, allocator shape,
and per-arm compute caps. M0 is frozen as the reference.

| Arm | Added freedom vs previous | Mechanism status |
| --- | --- | --- |
| M0 | none (EWMA + fixed allocator) | implemented (intent0.py) |
| M1 | adaptive training allocation: train only when expected gain exceeds cost, otherwise act on current weights | new gate; slot picker exists, gain threshold does not |
| M2 | capacity expansion when training saturates | implemented (consider_growth with train-only control) |
| M3 | specialization: spawn a second cell when regimes conflict | new architecture (no cell-birth primitive; Lifecycle has dorm/wake/retire but no spawn) |
| M4 | full menu: edges, teaching, investigation, retirement, abstention | edges/teaching/retire implemented-but-unwired; investigation is new |

Each arm must justify its freedom against the arm below it under
matched caps. If M0 wins, the system remains small and no
environment is constructed to manufacture a reason to grow.

## 3. Capability-deficit diagnosis

An intent deficit (availability below target, rising p95, blocked
ticks) admits competing explanations. The design maintains scored
hypotheses updated by observable evidence:

| Cause | Observable signature | Response candidate |
| --- | --- | --- |
| insufficient training | improving probe slope, high rho sample count low | train (M1) |
| insufficient capacity | probe plateau above target, growth control wins | expand (M2) |
| missing information | high error on specific feature slices | investigate (M4) |
| conflicting regimes | per-regime probe divergence (B3-style) | specialize (M3) |
| complementary knowledge | consultation lift > 0 on held probe | connect (M4) |
| unreliable predictions | miscalibrated confidence, abstain never fires | calibrate/abstain (M4) |
| unachievable objective | all causes exhausted within budget | report infeasibility |

Scores are heuristic posteriors, not principled probabilities;
the design must state their update rule before freezing. The
failure mode to avoid is diagnosis-by-construction (a regime the
experimenter designed to require specialization).

## 4. Cold-start estimation of developmental value

A never-tried modification has no local sample. The design borrows
two existing substrates instead of inventing priors from nothing:

- lineage archives (X2, implemented): outcomes of past structural
  trials, indexed by regime signature, as the prior for the same
  trial family elsewhere;
- evaluation cascades (X1, implemented): cheap stage-0 probes
  before full trials, so a candidate earns its evaluation budget
  incrementally.

Exploration draws from a bounded exploration budget, separate from
but accountable against the same cap, with Thompson-style sampling
over op families. Exploration may fail; its product is reduced
uncertainty, recorded in the lineage archive either way.

## 5. Competition and retention

Every developmental operation competes against doing nothing and
against cheaper alternatives using the candidate form
V(m|s,g) = E[ΔJ_g|s,m] − λC(m), where λ is the opportunity cost
estimated from the current best alternative use (GainPerCost
ledger, implemented). Retention rules follow the existing gate
pattern, extended where missing:

- train/grow/teach keep their matched controls (implemented);
- edges keep revalidation (implemented);
- growth and teaching need re-validation loops (new integration:
  a grown net or taught student must re-earn its keep or roll back);
- spawned specialists need an eviction rule symmetric with the
  spawn rule (new, with Lifecycle.retire as the mechanism);
- every grant carries an expiry: unrevalidated structure is
  dormant structure.

## 6. Resource accounting

One capped flop budget per arm covers cognitive spend (train,
infer, consult, measure), developmental spend (growth, teach,
spawn, investigate), and governance spend (permits, journaling,
accounting). Wall time and memory are measured and reported, never
conflated with the flop budget (three-costs principle, STATUS).
Matched-compute comparisons use actual expenditure, never forced
waste; early stopping counts unserved demand as failure.

## 7. Falsification and controls

- Primary: M(k) beats M(k−1) on held-out availability at matched
  actual spend, across ≥2 seeds with fresh seals.
- If no arm beats M0, the finding is "small remains optimal" and
  the environment is NOT redesigned to favor growth in this round;
  specialization pressure is a separately preregistered question.
- Negative results are evidence; unsupported emergence claims are
  rejected in review.

## 8. Mechanism reuse audit

Implemented and reusable as-is: TinyNet cells, run_custom_cycle,
dynamic edge discovery with gates, teach with matched control,
consider_growth with train-only control, Lifecycle dorm/wake/
retire, valuation (marginal gain, GainPerCost, Thompson sunlight),
Budgets/Authority/Store/effects, ledger + attribution (intent01),
EWMA reference pattern.
Needs integration (existing primitives, new wiring): training
gate (M1), re-validation loops for growth/teach, Lifecycle wiring
into a live loop, lineage-archive priors for cold start, abstain
calibration.
Genuinely new architecture: cell-birth/spawn primitive, eviction
rule symmetric with spawn, investigation (information purchase)
operation, deficit-diagnosis scoring.

## 9. Explicit unresolved questions (protocol stays open)

1. What evidence threshold justifies a second cell (M3 entry)?
2. How are cold-start priors set for a trial family with no
   lineage (the true cold start)?
3. What update rule turns probe/error signals into deficit-cause
   scores without hardcoding the answer?
4. What is the spawn semantic: weight inheritance, fresh init, or
   distilled copy — and which budget pays?
5. How is investigation priced when the value of information is
   itself unknown?
6. What re-validation horizon separates a slow developer from a
   failed one?
7. At what point does "report infeasibility" trigger, and who
   receives the report?
