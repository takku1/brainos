# Hierarchical Motivational Development (working hypothesis)

For current distinctions between purpose, drives, goals, intentions and actions,
use [145](145-purpose-drives-goals-and-intentions.md). This earlier hypothesis
and its evidence limits remain historical; it does not establish a complete
endogenous motivational mechanism.

## Status

Conceptual direction, not validated architecture. Records the
motivation hierarchy, its mapping onto BrainOS machinery, and
the open problems in dependency order. Verdict states follow
the discovery convention.

## 1. The hierarchy

Purpose (enduring, externally authorized) → strategy
(replaceable) → goals → tasks → operations. Everything below
purpose is a hypothesis about how to satisfy the level above,
revisable without abandoning the root. The replaceability
principle is the point: college, like any strategy, can be
pruned while survival stands.

BrainOS mapping (proposed): purpose is the authorized
organizational objective (see §5); G_T holds goals downward;
strategies are implicit in population organization today and
have no explicit representation — named gap.

## 2. Goals as causal hypotheses (with the hard problem stated)

A goal hierarchy asserts P(outcome | means) at every edge. The
Education→Skills→Employment→Income→Security chain is
compelling prose and brutal inference: sparse, delayed,
confounded outcomes. BrainOS must not assert such edges
without an estimation mechanism.

Smallest testable version (proposed, not yet designed): a
two-level hierarchy inside Intent-0 — intent → regime-specific
subgoals → cell selection — testing whether explicit subgoal
credit beats flat allocation. If that fails, deeper
hierarchies are speculation.

## 3. Recursion terminates in the existing economy

Decomposition depth is not predetermined; it responds to the
problem (chess example). Termination does not need a new
theory: decomposition is a priced operation (planning/
investigation spend), sibling subgoals compete for the same
budget, and staged gates apply recursively. Infinite regress
is blocked by cost, not by a depth limit. What is missing is
an explicit decomposition operator with a declared price —
currently decomposition happens implicitly (Forest slots,
manual experiment design) or not at all.

## 4. Purpose, and what it cannot revise

Proposed organizational purpose: maintain and develop the
ability to fulfill authorized intentions within available
resources and operational constraints. Operation remains
conditional on external authorization — that conditional, plus
budget conservation, auditability, and operation-bound permits,
lives in the kernel OUTSIDE the derivable economy. Rationale:
the kernel is what makes purpose-binding possible; a system
that could revise its own authorization checks has no purpose,
only appetites. Hard constraints vs derived objectives is a
safety boundary, not an implementation detail.

## 5. Two cycles and their missing arrows

Short cycle (receive intent → tasks → execute → resolve gaps
→ evaluate): partially implemented (intent loop runs; gap
resolution is scheduled, not diagnosed). Long cycle (purpose →
anticipate → develop reusable capabilities → evaluate future
usefulness → revise strategy): largely aspirational. The
upward arrow needs strategy objects to revise (lineage archive
X2 exists; strategies are implicit). The downward arrow needs
goal generation (absent — largest architectural gap, cf.
doc 31 §4). Slow clock proposal: epoch cuts already emitted
by the authority on topology/manifest change are natural
long-cycle ticks. [Proposal, untested.]

## 6. Homeostatic reading of the current loop (verified)

Keramati & Gutkin (NeurIPS 2011; eLife 2014) prove reward
maximization identical to deviation minimization under
drive-reduction reward r = D(H_t) − D(H_{t+1}). Our intent
loop IS this: the 0.99 availability target is a homeostatic
set point, the deficit is drive, and developmental value is
drive reduction per cost — V_learn already has this form.
What is missing is the allostatic half: anticipation of
future need rather than reaction to present deficit
(predictive allocation, regime anticipation, prospective
skill acquisition). Name the gap: homeostatic loop
implemented; allostatic loop proposed.

## 7. Goal-systems vocabulary, imported precisely

From Kruglanski et al. (2002; 2015 review): goals and means
form interconnected networks with three configurations that
map onto open BrainOS questions and become measurable:

- multifinality (one means, many goals): a cell valuable
  across intents. PROPOSED METRIC: count of intents a
  capability serves, weighted by marginal contribution.
  This operationalizes the N3 lesson.
- equifinality (many means, one goal): substitutable
  means are what make retirement safe. No retirement
  without a demonstrated equifinal alternative.
- counterfinality (one means serves a goal while harming
  another — e.g., growth consuming the shared budget):
  flag as a failure mode of unpriced development, not as
  sophistication.

## 8. Bounded exploration and the hobby question

Optionality is real-options reasoning and belongs in the
economy with a price (E0 allowances) and a test (transfer:
doc 31 E6). SDT autonomy/competence/relatedness and the
hobby functions are descriptive psychology; mapping them to
computational drives (relatedness → multi-agent BrainOS?) is
marked speculative, not adopted.

## 9. Open questions (dependency-ordered)

1. Two-level hierarchy experiment design (smallest test).
2. Decomposition operator with declared price.
3. Goal-generation mechanism (downward arrow).
4. Strategy representation for the upward arrow.
5. Multifinality measurement across intents (needs >1 intent).
6. Allostatic (anticipatory) loop design.
7. Equifinal-substitution rule for safe retirement.
8. Whether recursion depth needs any bound beyond cost.
