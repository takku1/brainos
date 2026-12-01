# Cold-start pressure test (design review v2 — not frozen)

## Status

Response to the eight review refinements on doc 24. This document
pressure-tests the v1 design, records resolutions, and revises the
open-question list. The protocol remains unfrozen.

## R1. Two gates, not one number

Adopted with one addition. Deployment and investigation are
separate economic decisions with separate gates:

- probe gate: bounded cost, staged evidence (see R3);
- deploy gate: matched-control win plus re-validation horizon.

Accounting rule (new): a deployed modification's cost basis
includes its own probe spend. Exploration is never free, even when
it succeeds — C(m) in V_deploy contains C_probe(m). This prevents
the economy from subsidizing curiosity off-budget.

## R2. Unknown is a representable state, not a missing number

Adopted. Developmental value is stored and displayed as
(estimate, samples, context), never as a naked point estimate.
Zero samples renders as UNKNOWN — the same rule the observatory
already applies to intent contribution. The existing gain ledger
already tracks samples per net; the lineage archive must carry
samples per (family, context) pair. Any UI or gate that consumes
an estimate with samples below threshold must branch on
"unknown", not interpolate.

## R3. E0 is a budget policy, not an expected value

This dissolves rather than solves the recursion. At E0 there is
no outcome model, so V_probe cannot be computed — and does not
need to be. What E0 needs is an allowance policy with three
inputs, all known before any trial:

- minimum viable trial cost (already computable: teach and growth
  price their holds before spending);
- reversibility (rollback restores weights, never flops);
- locality of effect (one cell vs whole population).

The open sub-question is the allowance shape: equal trial counts
per family per epoch (favors expensive families in flops) vs
cost-proportioned allowances (favors cheap reversible tweaks and
risks status-quo bias toward trivial changes). Flagged for the
protocol; do not resolve by fiat here.

E1+ uses empirical outcome models; EVSI machinery (R4) applies
from E1 onward, never at E0.

## R4. EVSI under unknown distributions

EVSI needs a prior predictive distribution. Resolution, in order:

1. At E0, no EVSI is computed (see R3).
2. At E1 (one observation), use the cheapest robust bound: the
   probe is worth running if its bounded cost is below the
   current best alternative's expected gain over the same spend
   (opportunity-cost comparison, both sides known).
3. At E2+, fit the outcome distribution from lineage samples and
   compute EVSI normally.
4. Reference classes are structural, never aspirational: a new
   family is classed by (cost, reversibility, locality), and the
   class prior is the pooled lineage of structurally similar
   families — never an inventoried merit score.

What is explicitly rejected: manufacturing a precise expected
gain for an untested mechanism to make the equations close.

## R5. One economy for everything

Adopted without change to doc 24 §6, plus: failed trials,
validation spend, retention re-validation, and rollback-adjacent
recovery all draw from the same capped budget and are attributed
to the trial family in its lineage entry. Rollback restores
weights, never flops — sunk spend stays visible so the economy
cannot hide exploration cost in reversals.

## R6. Diagnosis must be learnable — reuse, don't invent

Conflict with doc 24 §3 identified and resolved. The "heuristic
posteriors with update rule TBD" is replaced: deficit diagnosis
is a contextual bandit over (deficiency signature → diagnostic
intervention → realized intent delta) triples, stored in the
lineage archive, selected with the same Thompson-sampling
primitive already used for sunlight allocation. No separate
diagnosis scorer is built. The signatures (probe slope,
per-regime divergence, headroom adequacy, calibration error) are
the context features; the reward is realized intent delta, never
local probe delta alone (see R7).

This respects the thin-controller constraint: the selector is
accounting rules plus one reused sampling primitive. What grows
with experience is the lineage archive — storage, not
intelligence.

## R7. Keep local gains and intent value in separate columns

Adopted; the record format already exists. Intent-0.1's linked
ops join local verdicts (taught/control/held, before/after) with
next-block intent deltas in one row. The lineage entry schema is
that row plus cost and samples: (family, context, local delta,
intent delta, cost, samples). Any consumer that ranks by local
delta alone is a known defect, listed here so review can check
for it: local wins do not imply intent wins (E3 established this
for consultation; the ablation established it for edges).

## R8. Bias tests are part of the protocol, not commentary

The following ship with the frozen protocol:

- null-organization control: run the M-ladder where the monolith
  is optimal by construction; any growth is recorded as
  architectural bias, and the allowance policy that permitted it
  is revised;
- prior-sensitivity: vary E0 allowances and require the selected
  organization to be invariant, or report the dependency;
- collapse symmetry: the menu must contain "distill back to the
  monolith" alongside every complexifying op. Development that
  cannot be undone toward simplicity is not permitted. This was
  missing from doc 24's menu and is added here;
- spend audit: exploration, validation, and retention spend must
  reconcile against the authoritative budget with zero
  unattributed flops (the intent01 attribution test is the
  template).

## Conflicts with doc 24's seven questions

- Q2 (cold-start priors) is reframed, not answered: replace
  "priors" with "allowance policy + structural reference class".
- Q3 (diagnosis update rule) is superseded by R6; the scoreboard
  becomes a contextual bandit, not a routing table.
- Q1 (second-cell threshold) becomes an M3 probe-gate outcome,
  not a fixed threshold; still open.
- Q4 (spawn semantics) stays open, plus the new symmetric
  requirement: define collapse before defining spawn.
- Q5 (investigation pricing) is half-resolved: MVTC is computable
  for engine ops; genuinely new information purchase stays open.
- Q6 (re-validation horizon) stays open.
- Q7 (infeasibility trigger) stays open.
- Removed as unnecessary: a separate diagnosis scorer, a
  separate exploration currency, and any precision-valued prior
  for untested mechanisms.

## Revised open list (protocol stays unfrozen)

1. Allowance shape at E0 (equal trials vs cost-proportioned).
2. True cold start: a family with no lineage and no structural
   neighbors.
3. Spawn semantics plus symmetric collapse semantics.
4. Investigation pricing for genuinely new information.
5. Re-validation horizon (slow developer vs failed modification).
6. Infeasibility trigger and report recipient.
7. Context features for the diagnosis bandit (minimal sufficient
   signature set).
