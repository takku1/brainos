# Structural Plasticity & Computational Morphogenesis — Proposal

Status: PROPOSAL ONLY. No mechanism implemented. 1B-C runs uninterrupted;
nothing here executes until 1B-C establishes complementary competence.

## 1. Claim

A conventional network learns weights. BrainOS should eventually learn
what to compute, how, with whom, when, and how to organize itself to
compute better. The brain state is:

B_t = (V_t, E_t, Theta_t, Phi_t, X_t)

population, active connections, internal parameters, adapter
parameters, geometric positions. All five evolve. Objective stays
grounded in external utility:

J = E[sum_t gamma^t (U_t - lambda^T K_t)]

where K_t covers learning, inference, communication, connection
discovery, structural changes, and relocation. Geometry is never
rewarded for changing; it earns its role through performance or
efficiency gains.

## 2. Where BrainOS stands today (grounded)

- Synaptic: implemented (`TinyNet` weights, residual training).
- Inter-network structure: half-implemented. Edges promote, go
  dormant, and are demoted under evidence (`forest.py`), but the
  topology itself (`FIXED_GRAPH`) is imposed, and edges cannot be
  proposed, redirected, or have bandwidth/frequency adapted.
- Internal structure: absent. Masks adapt, but no pathway is pruned,
  regrown, or rewired.
- Architecture: absent. Capacity varies only across manual arms.
- Topology/geometry: absent as mechanism. The observatory force
  layout is visualization, not computation.
- Temporal: partial. Scheduler periods exist but are fixed per cell.

## 3. Geometry doctrine

Three distinct geometries: semantic (knowledge similarity),
functional (cooperation usefulness), physical (placement cost).
A locomotion net and a balance net may be semantically distant but
functionally adjacent. No geometric penalty without measured system
cost or demonstrated inductive value. Euclidean, learned-metric, and
non-geometric discovery compete experimentally; hyperbolic stays
deferred until hierarchy needs it.

## 4. Candidate mechanisms (applicability, not endorsement)

- Dynamic sparse training (RigL/structured RigL, SET, DeepR):
  prune/regrow internal pathways by magnitude and gradient signal.
  Transfers to the intra-cell level; hardware-efficiency claims need
  remeasuring in our stdlib stack.
- NEAT / HyperNEAT / evolvable substrate: mutable architecture and
  positions. Useful as a design reference for growth; direct
  adoption would bypass our governance invariants.
- Spatially embedded RNNs: task optimization plus structural cost
  can yield modularity and sparse organization. Closest precedent
  for functional geometry; still single-network, not a population
  of mutually developing micronets.
- Wiring economics: price discovery and maintenance explicitly.
  Compatible with our budget kernel; the open question is which
  price schedule produces useful topology.
- Adaptive multi-agent communication: joint topology/frequency/
  content learning. Relevant at the edge layer once complementarity
  exists to exploit.

Biological resemblance is not evidence of computational value. Each
candidate needs a matched-budget comparison against fixed topology.

## 5. Experimental program (gated on 1B-C)

Begins only after 1B-C reports meaningful complementary competence.
Then compare, with matched connection counts, budgets, and learning
opportunities: fixed topology; random bounded rewiring; marginal-
utility-driven rewiring; learned geometric neighborhood proposals;
geometry with protected long-distance exploration. Measure task
utility, adaptation, retention, discovery cost, edge utility,
communication cost, topology stability, scalability. Required
ablations: geometry-shuffling (does organization cause performance?)
and frozen-geometry (does movement matter?). At scale, local
neighborhoods cut candidate edges from N(N-1) toward ~8N, but the
maintenance and discovery overhead must be measured, not assumed.

## 6. Governance

Every structural change is bounded, metered, reversible where
practical, and validated through existing authority: operation-bound
permits per structural op (propose, redirect, prune, grow, move),
reserve-before-compute, snapshot rollback, no rewards for wiring
complexity or graph growth, full journal evidence, QUAL boundaries
preserved.

## 7. Observatory

Expose creation, rewiring, pruning, expansion, and geometric movement
as journaled engine events. Provide separate display modes for
aesthetic layout and actual computational geometry. Decorative
movement is never presented as development.

## 8. Phased order

0. This proposal (now). 1. Edge discovery/redirect/retire under a
discovery budget. 2. Context-dependent activation and adaptive
frequency. 3. Internal sparse rewiring. 4. Learned functional
geometry. 5. Growth and contraction. Deferred: physical migration,
hyperbolic organization.

## 9. Non-claims

The cited work supports individual mechanisms, not their combination
in BrainOS. Priority ratings are judgment, not measurement. Novelty
requires exhaustive review. Scaling benefits are arithmetic until
measured end to end.
