# Goal-0: endogenous goal formation (design + preregistration candidate)

## Status

Candidate for review. Not frozen, nothing implemented. Corrects
and extends doc 34 in the ways §1 lists; everything else in
docs 20–34 stands. M1 is preserved and repositioned, not
rejected: capability economics becomes one menu item inside
a larger decision, and its freeze waits on Goal-0's outcome
where they interact (diagnosis-gated training is a G2
resolution; see §6).

## 1. Corrections to doc 34 (accepted before design)

1. Goal formation is broader than discrepancy detection.
   Reactive (observed deficiency), anticipatory (predicted
   deficiency), and exploratory (potential future value) all
   legitimately generate goals. Goal-0 implements reactive
   only; anticipatory and exploratory entry criteria are
   specified in §9, not built.
2. Provenance does not prove autonomy. A journaled
   discrepancy→explanation→goal chain from a hardcoded rule
   is G1, not G2. The ladder (§2) is the instrument that
   tells them apart; fixed rules and random selection are
   mandatory controls, not strawmen.
3. Diagnosis-above-chance plus honest retention is necessary
   but not sufficient for convergence. Added requirements:
   achievable improvements must exist (deficit within reach
   of the toolkit), exploration must cover the cause space
   (not just the failure space), the environment must be
   stable enough to attribute (regime dwell >> diagnosis
   horizon), credit must reach the explanation (not just
   the action), and total costs stay bounded. Each is a
   protocol check, listed in §8.
4. Recursive decomposition is NOT guaranteed to terminate
   by pricing alone. Pricing makes infinite regress
   expensive, not impossible — a bug that spends slowly
   still spends forever. Goal-0 carries explicit
   computational bounds independent of economic estimates:
   max investigation steps per episode, max sub-goal depth,
   per-phase budget caps with hard stop. Pricing and bounds
   are redundant by design; either alone is insufficient.
5. Uniqueness does not establish option value. A unique
   capability may be useless. Suspension (cheap dormant),
   archival (retrievable, priced), and deletion (irreversible,
   audited) remain economically distinguished per doc 34
   §10 — referenced, not repeated.
6. Doc 34's M1 framing is narrowed, not widened: M1 answers
   whether selective updating beats unconditional updating.
   It does not answer what to become capable of. That
   sentence belongs in the M1 protocol header so the two
   experiments cannot be confused.

## 2. Autonomy ladder (experimental classification, not theory)

- G0 externally supplied goals (operator intents as today).
- G1 predefined discrepancy-to-goal rules (mandatory
  baseline: e.g., sustained probe degradation → "retrain"
  objective; repeated under-service → "raise headroom"
  objective).
- G2 evidence-based selection among competing explanations
  and objectives (the target: score explanations by fit
  to observations plus resolution cost, select max, log
  the shortlist win or lose).
- G3 constructed objectives from observed requirements
  (out of scope for Goal-0; entry criterion: G2 beats G1
  on appropriateness twice running).
- G4 recursive hierarchical formation, revision, pruning
  (out of scope; entry criterion: a G3 success to recurse
  on).

A tested G2 is one selection rule, not adaptivity itself;
falsifying it falsifies the instance. Alternatives stay open.

## 3. Goal-0 design

Purpose (authorized, persistent): maintain service
availability subject to the resource-efficient constrained
intent (doc 30: availability target, waste minimized,
compute cap). Organism (all existing primitives, nothing
new): one EWMA predictor, one allocator with adjustable
headroom h in [1.0, 2.0] (default 1.15), abstain-to-baseline,
investigate (pay metered flops for one extra independent
observation of the current tick), report-infeasible flag.

Environment: Intent-0 service demand with per-episode latent
cause drawn from {observation-noise spike (missing
information), regime shift (stale capability), spike
distribution change (allocator mismatch), sustained
over-capacity demand (infeasible), quiet episode (nothing
wrong — negative control), pure-noise episode (training
cannot help — negative control)}. Similar observed failures
(missed availability) arise from different causes by
construction; different causes require different
resolutions (re-observe / train / raise headroom /
abstain-and-report / do nothing / ride it out).

Information boundaries: the organism sees features,
predictions, outcomes, budgets, permits, and its own
journal. Sealed: cause labels, correct explanations,
objectives, optimal resolutions, held-out episodes/seeds.
The G1 baseline sees the same observations — privilege
parity is audited, not assumed.

The 9-step loop per episode: attempt with existing
capability → maintain outcome expectation → detect
discrepancy (availability shortfall vs target) → generate
competing explanations (fixed shortlist for G1; scored
shortlist for G2; random draw for the random control) →
acquire discriminating evidence where the rule budgets it
(extra observation, probe block, headroom adequacy calc) →
formulate the objective with success criteria → select an
authorized resolution → reattempt → evaluate improvement
and revise the explanation record either way.

## 4. Controls and comparison

- No endogenous generation (G0): fixed policy, trains on
  schedule regardless of cause.
- Fixed rules (G1): the discrepancy→objective mapping,
  published in the protocol.
- Random admissible selection: uniform over affordable
  objectives (anti-sycophancy control: selection must beat
  chance, not just activity).
- Evidence-based selection (G2 candidate): scored
  shortlist, full logging of losers.
- External oracle: the true cause family, used only for
  scoring explanation accuracy and as a diagnostic upper
  reference. Never organism-accessible; any leak
  invalidates the run (audited by input-diffing
  organism-visible records against sealed records).

Matched resource ceilings, matched observations,
independent held-out episodes with fresh seals, full
accounting of diagnosis + investigation + selection +
resolution spend (metered where measurable per doc 30,
nominal tags with sensitivity where not).

## 5. Metrics and falsification (formation separated from
   acquisition)

- Explanation accuracy (selected cause family vs sealed
  cause), reported separately from downstream success.
- Objective appropriateness (does the formulated
  objective match the cause's required resolution?),
  judged against a pre-registered mapping, blind-scored.
- Original-task improvement on reattempt.
- Unnecessary development spend (resolution cost when
  cause = none/noise/infeasible).
- Persistence (retained vs reverted across a regime
  change) and generalization (held-out causes).
- Primary falsifier: G2 must beat G1 and random on
  appropriateness + task improvement at matched spend
  across ≥2 seeds. Secondary: if G1 wins, fixed rules
  suffice and adaptive diagnosis is not supported *by
  this evidence* (scope-limited, per §2).
- A correct objective with a failed resolution counts
  for formation and against acquisition — reported as
  a split verdict, never averaged away.
- Negative controls must show: do-nothing on quiet
  episodes, no-training on pure-noise episodes,
  report (not endless training) on infeasible ones.
  An arm that trains through all three fails
  regardless of its availability score.

## 6. Roadmap update (supersedes doc 34 §12 ordering)

1. Goal-0 freeze decision (this document, review first).
2. Goal-0 experiment (reactive goal formation).
3. M1 freeze decision (economics of selective updating;
   preserved, repositioned as one menu item; interacts
   where diagnosis gates training).
4. Anticipatory goal formation (entry: G2 beats G1 twice).
5. Exploratory goal formation + E0 policy experiments.
6. M2–M4 as previously staged (each gated on the
   previous stage's evidence, not on calendar).
7. Task-graph discovery, prospective acquisition,
   multifinality measurement (multi-intent setting).

Unchanged: kernel guarantees, frozen Intent-0 evidence,
negative results (E3 full-view, monolith frontier),
no-implementation rule for anything unfrozen.

## 7. Open items blocking Goal-0 freeze

1. Cause-injection calibration: episode lengths, noise
   magnitudes, shift sizes — severe enough to require
   diagnosis, mild enough to be diagnosable.
2. Explanation shortlist: fixed candidate set for G1/G2
   (same list; G1 maps by rule, G2 scores by evidence).
3. Scoring rule for explanations (fit metric + cost term),
   with worked examples on recorded streams.
4. Investigation pricing: per-observation and per-probe
   costs, metered where possible per doc 30.
5. Headroom adjustment bounds and abstain baseline
   definition (frozen before the freeze).
6. Sealed episodes/seeds; privilege-parity audit
   procedure (input diffing, §4).
7. Review of this candidate against docs 31–34 for
   contradictions before any freeze vote.
