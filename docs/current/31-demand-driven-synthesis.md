# Demand-driven cognitive development: research synthesis

## Status

Exploratory academic track, first synthesis. No architecture
changes, no protocol freeze, no implementation. Verdict states
follow the discovery convention: KNOWN (established result with
provenance, independently checkable), DERIVED-CONDITIONAL (our
derivation under stated assumptions, falsifiable), OPEN
(unresolved). The three-space model is our hypothesis, not an
established result. The literature below is an initial survey,
not a systematic review.

## 1. Field summaries (what BrainOS takes, what it leaves)

### 1a. Impasse-driven architectures (Soar)

Core result [KNOWN]: when operator selection fails, Soar
generates a subgoal automatically; resolving it compiles into a
reusable production via chunking (Laird, Newell & Rosenbloom
1987; Laird ongoing, incl. arXiv:2205.03854). Retention is
structural: solved impasses become knowledge by construction.

Borrow: discrepancy-as-trigger (an impasse is a detected
capability gap with a built-in work order); resolution-compiled-
to-capability (our re-validation + retention gates are a
probationary version of this).

Reject/diverge: purely symbolic grounding (BrainOS capabilities
are opaque learned functions with measured, not proven,
contracts); chunking's exact generalization (ours must be
evidence-gated and revocable, because our resolutions are
statistical).

Tension: Soar resolves impasses with knowledge; our extension
allows resolving them with reorganization. Nothing in the
impasse literature licenses that step — it is our hypothesis.

### 1b. Competence-progress intrinsic motivation (IAC)

Core result [KNOWN]: agents that maximize learning progress
(error decrease per region) rather than novelty or mastery
autonomously order their own curriculum and avoid both the
already-mastered and the currently-incomprehensible (Oudeyer &
Kaplan 2004; Oudeyer, Kaplan & Hafner 2007, IEEE TEC).

Borrow: LP_i(t) = E_i(t−Δt) − E_i(t) as the exploration signal;
avoidance of unlearnable zones as a safety property.

Extend (ours, DERIVED-CONDITIONAL): instrumental relevance.
Prioritize LP_i × ∂P(G)/∂p_i — learning progress weighted by
the bottleneck sensitivity of the capability to live intents.
Pure LP explores whatever is learnable; instrumental LP
explores what is learnable *and* load-bearing. The weight
requires the bottleneck machinery (§4); without it, fall back
to unweighted LP and report the gap.

### 1c. Goal reasoning and goal-driven autonomy

Core result [KNOWN]: the GDA loop — discrepancy detection
against expectations, explanation generation, goal formulation,
goal management (Klenk/Mateas/Jhala lineage; Cox INTRO).
Expectations are first-class: a discrepancy is defined against
what the agent predicted, not against raw surprise.

Borrow: expectation-relative discrepancy (our probe readouts
and regime-probe histories are the expectations ledger);
explanation as a distinct step before goal formation
(maps to our deficit-diagnosis stage).

Gap in BrainOS today: intents are operator-declared only.
There is no goal-generation mechanism — noEXPECTATION
violation ever creates a goal. This is the single largest
architectural absence relative to this literature.

### 1d. Resource-rational decomposition (Correa et al.)

Core result [KNOWN]: normative framework plus human evidence
that task decompositions are learned to reduce planning cost at
fixed performance (Correa et al., CogSci 2020; PLoS Comput
Biol 2023). Organization is an adaptive variable with a
normative objective, not a design fixed upfront.

Borrow: the move itself — treat BrainOS's task network the
same way (decompose to reduce the cost of achieving intents),
and the methodology (normative model first, then fit/mismatch
against behavior).

Caution: their cost is planning cost in graph search; ours
spans learning, development, measurement, governance. The
transfer is analogical until re-derived for developmental
costs — flagged, not assumed.

### 1e. Rational metareasoning (Russell & Wefald; Callaway et al.)

Core result [KNOWN]: value of computation = expected decision
improvement minus cost; learned policies for stopping,
allocating, and planning (Russell & Wefald 1991; Callaway et
al., UAI 2018). All BrainOS tick/slot/measure decisions are
instances: E0–E4 stages are VoI gates with increasing evidence
requirements.

Borrow in full; nothing to reject. Our staged gates are this
literature applied to developmental operations, with the
addition of auditability (budgets, provenance, refusal).

### 1f. HRL options and open-world continual learning

Core results [KNOWN]: temporally extended actions as reusable
abstractions participating in higher-level planning (Sutton,
Precup & Singh 1999); self-initiated novelty detection,
interaction-driven training-data acquisition, and engineer-free
retraining as the open-world loop (Bing Liu, AI Magazine 2023).

Borrow: options as the formalism for retained capabilities
(initiation sets, policies, termination — our lifecycle
states are a degenerate version); novelty → interaction →
training as the epistemic-development pipeline.

## 2. Competing conceptual models (genuine alternatives)

- Model A (impasse-symbolic): discrepancy → subgoal →
  chunk. Wins if explicit, inspectable knowledge with
  automatic retention outperforms statistical capabilities
  on adaptation speed per flop. Fails where grounding is
  unavailable or chunks over-generalize.
- Model B (competence-progress): LP-driven region/task
  selection + instrumental weighting. Wins if autonomous
  curricula beat scheduled exposure under matched budgets.
  Fails if LP signals are too noisy to steer by, or if
  instrumental weights dominate and reduce it to
  bottleneck-following.
- Model C (resource-rational organization): task network as
  the adaptive variable, normative cost model first. Wins if
  reorganization beats re-training on cost at fixed
  performance. Fails if decomposition search costs exceed
  its savings (the framework's own prediction, honestly
  applied).
- Model D (three-space gaps + staged economic gates — ours):
  least validated, most integrative. Wins only if gap
  detection, deficit diagnosis, and economic selection
  jointly outperform A–C's mechanisms on held-out intents
  per flop. Its distinctive bet: auditability and refusal
  semantics are load-bearing, not administrative.

No model is crowned. §5 designs the distinguishing tests.

## 3. Mathematical foundations (BrainOS units)

- Learning progress with instrumental relevance (DERIVED-
  CONDITIONAL): priority_i = LP_i × ∂P(G)/∂p_i, with the
  product rule valid only under subtask independence. General
  form: E[U|do(p_i+δ)] − E[U] on the task graph; matched
  replay where feasible, independence assumed-and-flagged
  otherwise.
- Gap closure: D_τ = R_τ ∖ Closure(C_t), probabilistic form
  D_τ(t) = max(0, ρ_τ − P_t(success|τ)) (DERIVED-CONDITIONAL).
  Closure includes composition — E3's full-view failure is
  evidence about consultative composition specifically, not
  about closure in general.
- Bottleneck sensitivity: ∂P(G)/∂p_i = Π_{j≠i} p_j under
  independence; the general dependent case is OPEN and is
  where relational credit assignment lives.
- VoI/VoC staged gates E0–E4: established in docs 25/26/28;
  unchanged here except terminology alignment with §1e.
- Retention economics (V_discovery vs V_retain): unchanged;
  restated as the ledger both Model B and Model D must keep.

## 4. Audit: BrainOS mechanisms vs the theory's demands

| Demand | Status |
| --- | --- |
| Governed execution, budgets, journal, effects | implemented |
| Persistent operator-declared intent | implemented |
| Goal generation from discrepancy | ABSENT (largest gap; cf. §1c) |
| Task graph G_T | ABSENT (no representation at all) |
| Knowledge space G_K | implicit only (weights + probes) |
| Capability space G_C | partial (cells, edges, valuation) |
| LP signals | partial (probe trajectories exist; LP not computed) |
| Bottleneck sensitivity | partial (intent01 linkage is retrospective) |
| Composition / options | weak (E3 negative; no option abstraction) |
| Novelty detection | partial (divergence detectors) |
| Prospective development | absent |
| Reasoning contract | proposed (doc 28), not implemented |

## 5. Candidate distinguishing experiments

- E1 bottleneck targeting: allocate training by instrumental
  LP vs uniformly, matched flops. Distinguishes pressure
  propagation (B/D) from flat allocation. Falsifies if uniform
  wins.
- E2 composition vs new cell on a dual-solvable task:
  compositional consult vs spawned specialist, matched
  budgets. Distinguishes closure-by-composition from
  closure-by-creation. Either outcome is informative.
- E3 LP-driven vs random region selection in a multi-regime
  env: tests whether intrinsic motivation beats scheduled
  exposure (B vs status quo).
- E4 metareasoning skip vs always-compute under the waste-
  priced intent: tests VoC where it matters (doc 30 setup).
- E5 dependency-aware credit vs local-gain allocation:
  relational feedback vs marginal productivity. Direct test
  of the N3 lesson at allocation time.
- E6 prospective acquisition: acquire a skill before any
  intent demands it, then measure time-to-satisfactory on a
  later intent vs a reactive control. Long-range; staged
  last. A null result constrains curiosity budgets
  downward — still a finding.

## 6. Limitations (explicit)

- Single-task simulated environment; no embodiment; attribution
  hardness grows with realism — lab results may not transfer.
- Survey is initial, not systematic; three-space model is ours,
  unevidenced as a joint claim.
- Product-rule sensitivity assumes independence it cannot
  verify in vivo; dependence handling is the open core.
- No new mechanisms are proposed here; several cited
  capabilities (G_T, goal generation, options) do not exist
  in BrainOS in any form.
