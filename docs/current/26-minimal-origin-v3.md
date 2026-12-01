# Minimal-origin design v3 (pressure-test response — not frozen)

## Status

Third design review, responding to the nine review issues on docs
24 and 25. Consolidates rather than appends: where v3 supersedes
v1/v2 text it says so. Protocol remains unfrozen; the final
section states what is resolved, what is an experimental policy
choice, and what blocks freezing.

## 1. Admissibility first, merit never invented

Adopted as the cold-start doctrine. For a trial family with no
lineage, BrainOS estimates nothing about benefit. It checks
admissibility — known minimum cost within the exploration budget,
risk within bound, scope within authorized effects:

    m in A_0(s,g)  iff  C_min(m) <= B_explore
                       and R(m) <= R_max
                       and L(m) subset of L_authorized

C_min is usually known (holds are priced before spending);
R and L are declared per trial family from structural facts
(state touched, rollback path, blast radius). Selection among
admissible unknown families is by a reproducible randomized
policy (see §2), with draws and outcomes journaled. No merit
score is manufactured at any stage: the ledger records cost
immediately and benefit only when observed.

Structural similarity classes (cost, reversibility, locality)
predict experimentation *risk*, never *benefit*. Doc 25's R4
suggestion that they inform priors is withdrawn to exactly this
boundary: they set the risk bound R(m), nothing more.

## 2. E0 allowance is an experimental variable

Three policies run as arms, not as derived optima — there is no
neutral allocation, only different fairness definitions:

- equal trials: one probe per family; expensive families consume
  more;
- equal resources: fixed allowance each; expensive families may
  never afford a trial;
- randomized feasible trials (hypothesis): uniform draw among
  affordable families per exploration round, with per-family
  opportunity counters and anti-starvation (any family unfunded
  for K rounds jumps the queue).

The sensitivity run establishes whether the policy choice
materially affects the resulting organization. If it does, the
policy is part of the reported result, not a hidden default.

## 3. Dimensional correction and evidence-quality stages

Doc 25's E1 rule compared flops against availability gain
directly. Corrected decision rule:

    EVSI(m) > λ · C_probe(m),   with [λ] = intent-utility / FLOP

λ is estimated from the best alternative use of the same spend
(the gain ledger's current margin), never assumed. One or two
observations do not license an outcome distribution; the stages
are evidence-quality states, adopted as specified in review:

- E0: budgeted exploration, no merit estimates;
- E1: preliminary evidence, bounded replication;
- E2: empirical uncertainty bounds where supported;
- E3: contextual outcome estimation;
- E4: calibrated economic selection, including EVSI.

A stage is earned by evidence quality, never by sample count.

## 4. Two ledgers: discovery vs retention

Adopted. Both are maintained and both are reported, and they
answer different questions:

    V_discovery = ΔJ − λ(C_probe + C_deploy + C_maintain)
    V_retain    = E[ΔJ_future] − λC_future

The first judges whether the developmental strategy was
worthwhile. The second — forward-looking only, history excluded
— decides whether a capability continues to exist. Using
discovery cost to retire a cheap-to-keep useful capability is
the N3 problem in reverse (retiring on sunk cost instead of
retaining on it) and is listed as a known defect to check for in
review. Retention re-validation spends from current budget and
is itself evidence for the next retention decision.

## 5. Collapse as a governed operation

The symmetry requirement is refined: not guaranteed lossless
distillation (often impossible — a specialist population may
express what the base model cannot compress), but a governed
simplification path with its own evidence and cost. Collapse is
a developmental op like any other: it can succeed, fail, or
produce a different compact architecture, and its trials run the
same probe/deploy gates.

The null-organization control is correspondingly refined to
distinguish temporary exploratory growth (desirable even where
the monolith is optimal — explore-and-reject is the mechanism
working) from unjustified retained growth (bias). The control
reports both counts.

## 6. Causal reward for the diagnosis bandit

Raw next-block intent delta is confounded by regime change and
is retired as the bandit reward. Where feasible — deterministic
replay with matched branches, as in Intent-0 — the reward is
matched-control marginal improvement:

    r_m = J_intervention − J_control − λC_m

For live settings where matched branches are unavailable, the
design requires, at minimum: delayed-reward attribution windows
declared in advance, confounder logging (regime identity rides
along with every reward), context generalization stated as
explicit feature sets with ablations, and a nonstationarity
policy (lineage entries decay or are regime-conditioned; stale
evidence cannot permanently capture the selector). Reusing the
Thompson primitive is necessary but explicitly insufficient:
sampling is not representation, and none of the above is
implemented by the sunlight code.

## 7. M-ladder v2: no silent substrate change

The review's discontinuity finding stands: EWMA has no layers,
so "capacity expansion" cannot follow it. Restructured ladder —
each rung adds exactly one freedom, learner-family change is
its own rung:

- M0: EWMA monolith, frozen reference (unchanged).
- M1: EWMA plus adaptive update allocation and abstention
  calibration. Same substrate; isolates adaptivity of learning
  effort.
- M2: introduces the TinyNet neural learner as an explicit priced
  candidate, with capacity expansion (growth with train-only
  control) permitted. Isolates learner family plus capacity.
- M3: adds spawning/specialization on regime-conflict evidence.
  Isolates multiplicity.
- M4: adds relationships, teaching, investigation, retirement,
  and collapse. Isolates organization.

Growth moves from M2's definition to the neural learner it
actually applies to. Introducing TinyNet anywhere is a priced,
attributable developmental decision — the architecture stays
substrate-independent by construction rather than by slogan.

## 8. Failure taxonomy and honest reporting

Four distinct states, reported with different words:

- resource-limited: budget exhausted with hypotheses untested
  ("cannot currently satisfy this intent within the authorized
  resources");
- capability-limited: budget remains but no candidate passes its
  probe gate;
- uncertain: evidence insufficient to distinguish the above;
- demonstrated infeasibility: reserved for cases with a proof or
  exhaustive bound, almost never claimed.

Running out of ideas or resources never licenses the strong
claim. The weak claim is a complete, honorable experimental
outcome.

## 9. Governance accounting under the three-costs principle

Review of doc 24 §6 against the principle finds one live
violation risk: nominal flop charges (e.g. fixed per-tick
actuation costs) mixed with metered counters (n_params-based
train/infer/consult/measure) in a single ledger. Resolution:

- the flop budget admits only metered compute with a defined
  measurement model;
- governance spend is recorded in native units (journal bytes,
  permit counts, transaction counts) under physical cost;
- any nominal flop estimate carried for decision convenience is
  tagged nominal, and the protocol requires a sensitivity run
  varying it — conclusions that do not survive are not
  conclusions;
- opportunity cost λ converts at decision time from measured
  margins, never from nominal charges.

Wall time and memory stay measured and reported, never folded
into flop totals.

## Resolution map

Resolved: admissibility doctrine (no benefit priors); two-gate
structure with probe cost in the cost basis; dimensional fix
with λ in utility/FLOP; discovery/retention ledger split;
collapse as governed op; M-ladder v2; failure taxonomy;
measured-vs-nominal accounting rule; raw-delta reward retired.
Experimental policy choices (run as arms, not derived): E0
allowance shape; reference-class use at E2+; re-validation
horizon form.
Blockers to protocol freeze: minimal bandit context feature set;
the nominal-charge list plus its sensitivity method; E0 policy
arm specification; spawn semantics plus symmetric collapse
semantics; investigation operation definition and pricing;
infeasibility trigger thresholds.

## Open list (v3)

1. E0 allowance arms and anti-starvation constants.
2. True cold start with no structural neighbors.
3. Spawn and symmetric collapse semantics.
4. Investigation operation and pricing.
5. Re-validation horizon form.
6. Infeasibility trigger thresholds.
7. Minimal bandit context feature set.
8. Nominal-charge list and sensitivity method.
