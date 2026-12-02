> Historical design note archived 2026-12-02. Read the [current architecture](../../../current/01-architecture.md) first. Original content retained; local links rebased.

# Alternatives: investigated, rejected, or downgraded

Records what we did NOT choose and the actual evidence. A rejected
idea returns only with new evidence against the stated reason.

## Rejected: precision-proportional allocation

Proposal: schedule and fund cells ∝ precision (inverse uncertainty).

Refutation (counterexample, no experiment needed): a low-precision
vision cell facing an unfamiliar obstacle is exactly when extra
compute has the highest expected payoff; precision-proportional
scheduling gives it the least. A new learner with no experience has no
precision and gets no sunlight — the Taxis M-arm deadlock re-embedded
in the architecture. Conversely, pure uncertainty-seeking is captured
by irreducible noise. Neither confidence nor uncertainty alone tells
us where computation is valuable. Precision survives as an *input* to
value estimates, never the currency.

## Rejected: async 2-tier hierarchy as the novelty

DASH (Nov 2026), HiRT, Helix ship slow-VLM/fast-head splits with
latency-charged benchmarks. Adopt as baseline arm, not thesis.

## Rejected: shared discrete codebook as the novelty

ICRA-2026 IB+VQ, AI Mother Tongue, VQEL (TMLR). Crowded; keep as one
edge option.

## Rejected: weight-level homology for heterogeneous cells

Git Re-Basin merging needs same-architecture wide nets on small
tasks. No path to heterogeneous ecology. Kept only as a consolidation
experiment between near-identical siblings (slice 3 at latest).

## Rejected: resonant field carrying semantics

No evidence a low-dimensional oscillatory medium composes answers.
Oscillation stays a slice-5 regulatory candidate. Semantic plane stays
general (predictions, errors, embeddings, tokens, representations).

## Rejected: humanoid-first experiment

Too many confounds: a failure cannot distinguish communication,
scheduling, learning, control, allocation, or economics faults.
Forest ecology first (8–16 micronets, fixed budget, recurring
seasons); embodiment after the developmental mechanism is established.

## Corrections accepted (principal review)

- Precision-proportional allocation is a competing mechanism with a
  predicted weakness, not a control required to fail. Its failure is
  a hypothesis; apparatus validity never depends on it.
- "Joint training wins on stationary tasks" is an empirical question
  even under stationarity. Slice-1a tests it (arm A vs C/F0 in the
  stationary block) instead of assuming it.
- Stationary conditions are included to quantify the overhead of
  development. A good ecology must not waste resources growing when
  stable; stillness is also a developmental decision (H5).

## Downgraded to hypothesis (not canon)

- Precision collapse precedes failure with usable lead time.
  Testable; lead-time length unjustified until measured against
  control dynamics. No "2 s" figure.
- Thompson exploration in the ecology. Infinite-exploration
  guarantees assume stationarity, persistent sampling
  opportunities, and prior support — all violated by a population
  with births, deaths, and shifting rewards. Use discounted /
  sliding-window posteriors plus forced canopy gaps; label heuristic.
- Greedy starvation lemma. Holds under zero-initialization with
  incumbent-favoring tie-breaks and costly switching; depends on
  those conditions, stated with them.
- "Joint training always wins on fixed tasks." Too strong (it can
  catastrophically forget; capacity-matched comparisons are
  regime-dependent). The honest claim is narrower: joint training
  wins on fixed *stationary* tasks, which is why seasons are the
  evaluation core.
- Precision-as-scheduler-currency novelty. Interesting, unverified;
  needs literature check before any novelty claim.

## Adopted: marginal productivity as the common principle

One decision rule across timescales (attention, scheduling, learning,
teaching, growth, reproduction, pruning):

    rho(a|s) = E[dU | s, a] / C(a)

subject to safety, deadlines, availability, uncertainty. Precision
enters the numerator (precision-weighted improvement), never alone.
Greedy-by-density needs submodularity for guarantees (cf. Taxis Thm
4); without it the gap is measured, not assumed. Estimating rho is
itself learning: response curves from marginal audits (1.x
marginal_audit lineage), posteriors discounted for nonstationarity,
protected exploration for the young.
