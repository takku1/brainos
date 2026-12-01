# Unified developmental intelligence: consolidated synthesis

## Status

Consolidated research direction synthesizing docs 20–33, the
M1 work, the analytical foundations, and the relational track.
Reviewable, not frozen. No mechanisms implemented, no
architecture replaced, no protocol frozen. Every section ends
with a verdict line using the discovery discipline: KNOWN
(established, provenance given), DERIVED-CONDITIONAL (derived
under stated assumptions, falsifiable), OPEN (unresolved).
Anything else is marked as judgment, not result.

## 1. The objective, reconsidered

Working formulation: BrainOS exists to maintain and develop
the ability to fulfill authorized intentions within available
resources and operational constraints, where learning,
reasoning, planning, communication, and reorganization are
responses to pressure — never independent maximands.

Sufficiency check: the formulation covers deficit response
(epistemic + instrumental pressure), prospective preparation
(anticipated requirements, optionality), and restraint
(everything is costed; nothing is maximized). What it omits
by design: open-ended self-modification without authorized
purpose (excluded — the authorization boundary), and any
intrinsic reward for complexity, novelty, or activity as such.

Competing formulations, compared economically rather than
rhetorically:

- prediction-error minimization: fails the degeneracy test
  (doc 29: max-alloc and frozen overestimates score without
  predicting well). Rejected as the objective; retained as an
  instrumental signal.
- reward maximization (unconstrained): indistinguishable
  from resource acquisition without the authorization
  boundary; rejected.
- empowerment maximization alone: unbounded optionality has
  unbounded cost; retained only in the E0-bounded,
  probe-set form (doc 33 §4).
- viability maintenance (homeostatic): the closest
  competitor — §11 derives the exact correspondence and its
  load-bearing assumption.

Verdict: the working formulation stands pending §11; its
riskiest clause is "anticipated requirements", which needs
the prospective machinery of §7 to be more than words.

## 2. Motivation, purpose, endogenous goals

Purpose is authorized, persistent, non-tradable, and
conditional on continued authorization. Goals are revisable
causal hypotheses about satisfying higher requirements, with
estimated (not asserted) edges. Strategies are replaceable
decomposition policies. The replaceability principle is the
testable content: any strategy must be abandonable without
abandoning its parent purpose, and the system must
demonstrate at least one such abandonment (suspension counts).

Endogenous goal formation — the largest architectural gap
(doc 31 §4, unchanged) — is specified here as three required
sub-mechanisms, each independently falsifiable:

1. discrepancy detection against expectations the organism
   itself maintains (not simulator labels);
2. explanation generation that discriminates missing
   knowledge from missing capability from wrong model
   (the §3 taxonomy);
3. goal formulation that writes a goal record with success
   criteria, budget, and expiry — subject to the same
   governance as an operator-declared intent.

No goal may be created without all three logged. A "goal"
that appears without a logged discrepancy and explanation
is experimenter input, however labeled.

Self-preservation is excluded as an objective and included
as maintenance: integrity, conservation, and readiness
compete for budget like any other goal, with kernel
constraints non-biddable (doc 33 §5, retained).

## 3. Recursive task-driven development

The chess cycle is adopted as the canonical loop:
purpose → goal → strategy → task → attempt → outcome →
discrepancy → diagnosis → developmental objective →
capability acquisition → reevaluation, with upward revision
at every level.

Determinations (each a design constraint, not an aspiration):

- Task structures originate from decomposition operators
  with declared prices, applied to diagnosed deficiencies —
  never supplied whole by the environment designer.
  Decomposition itself is gated development spending.
- Prerequisites are discovered by failed attempts plus
  explanation (mechanism 2 above); a missing prerequisite
  without a failing attempt is conjecture, not a finding.
- Deficiency taxonomy (knowledge / capability / planning /
  coordination / representation / resource / feasibility) is
  the diagnosis output format. Misclassification is expected;
  the taxonomy's value is making misclassification visible
  and revisable.
- Decomposition terminates by economy: priced steps plus
  sibling competition plus staged gates. No depth limit is
  needed; a depth limit would be an admission that costing
  failed.
- Reusability is decided at retention time (can this
  solution serve a second, pre-registered probe intent?),
  not at creation time. Solutions are guilty of
  single-use until proven otherwise.
- Alternatives compete before creation: retrieval,
  reasoning, information purchase, composition, and
  replanning are evaluated against creation under the
  same V(m) = E[ΔJ] − λC with unknowns explicit.
  A failed task never defaults to learning.
- Upward propagation is mandatory: every developmental
  episode closes by updating the parent strategy record
  (confirmed / revised / abandoned) — an episode without
  a strategy update is activity, not development.

DERIVED-CONDITIONAL: this loop converges to increasing
competence only if diagnosis beats chance and retention is
honest. Both conjuncts are tested by the roadmap (§12), not
assumed.

## 4. Learning and developmental economics (M1–M4 repositioned)

M1's selective-update question is retained as the economics
of one decision class — whether and when to pay for a
knowledge change — not as the organizing principle of the
architecture. The full menu the organism chooses among:

execute · retrieve · reason · investigate · experiment ·
train · expand · compose · create · consult/teach · replan ·
suspend/abandon · (no-op, always available, always priced
at zero).

Each alternative carries acquisition cost, operating cost,
uncertainty, opportunity cost (λ from the best measured
alternative — doc 28, retained), persistence, and option
value. Deployment economics and discovery economics stay
separate ledgers (doc 25/29, retained); sunk costs never
vote. Sufficient competence, not maximum: development stops
when marginal E[ΔU_future] falls below the best alternative
use, where U is intent-derived (bottleneck-weighted), never
local error alone.

Unknown benefits stay explicitly unknown (representation:
estimate + samples + context; zero samples renders UNKNOWN).
No expected value is manufactured to close an equation.

## 5. Reasoning as a developmental capability

Reasoning eliminates, bounds, and prioritizes; it does not
replace evidence. Admitted reasoning operations, each priced:

- eliminate provably unsuitable or dominated alternatives
  (break-even lemmas, coverage bounds, degeneracy proofs);
- derive feasibility bounds and allocator limits
  (newsvendor quantiles, headroom analysis);
- generate competing explanations with discriminating tests
  attached (a hypothesis without its falsifier is a wish);
- predict modification consequences under declared
  assumptions, with error bars where inputs are measured;
- decide when additional evidence is worth its cost (VoI
  gates E0–E4, retained).

The reasoning-capability contract (doc 28, extended here):
premises, provenance, derivation, conclusion, applicability
conditions, evidence status, invalidation conditions, AND
computational cost of the reasoning itself. Worked entries
so far: the break-even lemma (doc 28) and the homeostatic
correspondence (next section). General-purpose reasoning
engines are explicitly out of scope until these entries
demonstrate value — the contract is the containment vessel.

## 6. Relational intelligence and distributed development

The population is an adaptive economy of information and
capabilities. Standing requirements, unchanged from the
brief and sharpened where evidence exists:

- Recipient-evaluated usefulness is the only counted
  contribution; sender claims are inadmissible as evidence.
- Counterfactual contribution (matched replay or
  removal delta) beats correlation; E3's negative result
  is the standing caution.
- Feedback mints nothing: no resources, reputation, or
  entitlement follow automatically from positive signals.
  Allocation changes require the economic gate, always.
- Known adversarial dynamics must be guarded before they
  are observed, not after: reward inflation, reciprocal
  favoritism, collusion, communication flooding,
  monopolization, preferential attachment. Each guard is a
  stated rule with a tripwire metric, not a patch applied
  post-incident.
- Sender learning (what/when/to whom/silence) is a
  decision problem under the same V(m) form, with
  silence as the zero-cost default to beat.
- Cellular organization is compared against monolithic
  and compositional alternatives at matched budgets,
  per decision, not per era. The Intent-0.1 frontier
  (monolith wins at ~1/47th the compute) is the standing
  null: distributed organization must earn its complexity
  against it, every time.

Multifinality (one capability serving many intents) is the
relational fact the hierarchy needs most: it is simultaneously
a cooperation metric and a motivational fact. Measurement
proposal retained from doc 33: per-capability × per-intent
contribution matrix, requiring a multi-intent setting.

## 7. Long-term development, curiosity, optionality

Seven framings compared on one axis — what each predicts
that the others deny:

- competence progress: predicts continued investment
  where error falls fastest; denies value in mastered or
  impossible zones;
- epistemic value: predicts information-seeking proportional
  to reducible uncertainty; denies curiosity about noise;
- expected future instrumental utility: predicts preparation
  for probable intents; denies preparation without a demand
  forecast;
- empowerment: predicts option-expanding actions; denies
  options that serve no reachable intent (bounded form);
- transfer potential: predicts cross-task reuse; testable
  only via E6-style transfer trials;
- robustness: predicts insurance-like capabilities; hardest
  to falsify — flagged as the weakest formulation;
- optionality: subsumed by empowerment + transfer with a
  budget; standalone "optionality" explains nothing.

Pressure-test on fixed probes (from the brief): rotating
probe sets from a held-out distribution, hard assay/eval
split, curiosity budget that shrinks on null transfer.
Adopted with one addition — the assay itself must be
cheap relative to the development it guides, or the
measurement eats the phenomenon (same pathology as
per-tick metareasoning, doc 28).

Curiosity earns its budget per regime, per epoch. A null
transfer result constrains the next epoch's allowance
downward by rule, not by discretion.

## 8. Multi-level selection under pressure

The nested-bandit proposal (doc 33) is challenged on all
five counts from the brief, with resolutions:

- Timescale separation does not establish stability — but
  two-timescale stochastic approximation (Borkar 1997)
  states checkable conditions: bounded iterates (requires
  projection/clipping, which we do not have — gap),
  Lipschitz updates, martingale-difference noise, and
  timescale ratio → 0. Adopt Borkar as the mathematical
  home: each condition becomes an explicit assumption to
  verify, not a hope.
- Goal/strategy decisions alter lower-level evidence
  distributions: nonstationarity BY CONSTRUCTION, not by
  accident. Mitigation is structural: slower levels move
  only on aggregated evidence AND publish their changes
  (a strategy revision invalidates dependent lower-level
  estimates by rule — recorded staleness, not silent
  drift).
- Lower-level changes invalidate higher estimates
  symmetrically: any reorganization bumps the
  lineage version its selectors condition on.
- Delayed rewards and nonstationarity violate ordinary
  bandit assumptions: admitted — which is why selection
  at goal/strategy level is NOT proposed as bandits yet.
  Bandits stay at the fast level (existing Thompson
  sunlight); slower levels use staged gates with
  aggregation thresholds until a validated uncertainty
  model exists. Mechanism follows evidence, not symmetry.
- Epoch cuts as the slow clock are insufficient alone
  (topology can sit unchanged while goals rot): hybrid
  revision — epochs as the slow clock, event interrupts
  (impasse, deficit-threshold crossing, intent arrival)
  as triggers. Both primitives exist.

Comparison verdict: hierarchical control and causal
decision models remain competitors for the slow levels;
their selection criterion is predictive accuracy per
unit of revision cost on the strategy record — same
economy, no special mathematics required to justify
trying them.

## 9. Representation and architectural minimality

Doc 33's typed-relation ruling stands as a candidate
implementation direction, explicitly not a settled
requirement. Decisions recorded here:

- Necessary distinctions: intent vs goal (authorized
  purpose vs revisable hypothesis), prediction vs
  observation, estimate vs evidence, terminal vs
  instrumental value, live vs archived, permitted vs
  performed. Everything else starts implicit.
- Explicit provenance + uncertainty is required for:
  goal records, developmental trials, retention
  decisions, contribution claims. All else may stay
  implicit until used.
- Graph structure is not assumed necessary for any
  function yet; the journal plus indexes is the null
  implementation. A graph earns its existence by query
  patterns, measured (doc 33 criterion retained).
- Journal (append-only, integrity-chained), operational
  state (mutable, current), and learned knowledge
  (versioned, revisable) keep different storage semantics
  regardless of conceptual unification. Conceptual unity
  and physical unity are independent decisions — recorded
  here because conflating them is the most likely
  architectural error in this area.
- Stale conclusions die by invalidation propagation:
  every derived record names its premises; premise
  revision marks dependents suspect until revalidated.
  The reasoning contract (doc 28) is the per-record
  enforcement; this is the store-level equivalent.
- Minimal initial organism: kernel + one intent record +
  one adaptive capability (EWMA) + journal + budgets +
  permits. Nothing else ships. Every addition files the
  same justification: what deficiency it resolves, at
  what measured cost, against which alternative.

## 10. Retention, pruning, reversibility

Economics extended to goals, strategies, tasks, knowledge,
relationships: V_retain (forward-looking only) everywhere;
V_discovery kept separately for strategy evaluation.
Equifinal-substitution rule, pressure-tested per the brief:

- substituted → retire on substitute validation;
- unsubstituted but unused → suspend to cheap dormancy
  with reactivation cost on the books; delete only after
  N silent epochs AND a clean dependency audit;
- negatively contributing → retire on demonstration
  (no substitute required — harm needs no replacement);
- unique but unused → suspend, never delete on
  schedule; uniqueness is itself evidence of option
  value, priced by E0 rules, not by hope.

This resolves the ratchet-vs-accumulation dilemma
structurally rather than by judgment call. Suspension
before deletion is mandatory; deletion is the only
irreversible act in the system and is treated accordingly
(multi-party-style confirmation: dependency audit +
epoch wait + journaled justification).

## 11. Mathematical foundations and competing theories

Solve-this discipline applies throughout: established
results, conditional derivations, hypotheses,
counterexamples, unresolved questions — no forced
unification into a single objective function.

Homeostatic correspondence, derived (not analogized):
define drive D(H_t) as intent deficit and reward as
drive reduction r = D(H_t) − D(H_{t+1}) (Keramati &
Gutkin form). Cumulative reward telescopes:
Σr = D(H_0) − D(H_T) — maximizing it equals minimizing
terminal drive. Greedy selection on r recovers our
V_learn ordering IFF: (a) utility is linear in
availability shortfall, (b) all costs convert to
drive-equivalents (flop spend → future availability
impact — NOT established; this is where λ lives and
where the correspondence is currently weakest),
(c) deficit fully observed, (d) no discounting
subtleties. The mapping is therefore DERIVED-CONDITIONAL
with (b) as the load-bearing open assumption — which
locates the exact point where the math runs out and
measurement must take over. This supersedes doc 32's
stronger wording.

Theory relationship table (position per theory):

- impasse-driven cognition: adopted trigger +
  subgoal structure; chunking replaced by
  evidence-gated retention (statistical setting).
- goal systems theory: adopted vocabulary
  (multifinality/equifinality/counterfinality) as
  measurement; no new claims.
- homeostatic/allostatic regulation: correspondence
  derived with open assumption (b); allostasis
  (anticipation) unimplemented.
- rational metareasoning: adopted (VoI gates);
  our addition is auditability + refusal.
- resource-rational cognition: adopted normative
  stance for organization-as-variable; transfer
  of their planning-cost results flagged analogical.
- HRL options: adopted formalism for retained
  capabilities; no options implemented yet.
- planning: adopted task/decomposition language;
  no planner integrated.
- open-world continual learning: adopted problem
  statement (novelty → interaction → self-initiated
  update); our E0–E4 gates are one institutional
  answer to it.
- organizational/multi-agent learning: adopted
  adversarial dynamics list as pre-registered guards;
  credit assignment remains the open core.
- developmental robotics: adopted LP + intrinsic
  motivation with the instrumental-relevance
  amendment (doc 31).

Nothing is crowned. Each row states what would
falsify the adoption.

## 12. Convergence, audit, and the endogenous-cycle milestone

Where the tracks genuinely converge: multifinal measurement
(relational fact = motivational fact), staged economic gates
as the shared selection machinery, and retention economics
applied at every level. Where they stay independent:
representation choices, the bandit-vs-gate question at slow
timescales, and whether anticipation needs its own
mechanisms. Convergence is reported where demonstrated,
not assumed.

BrainOS audit against the resulting theory:

| Status | Mechanisms |
| --- | --- |
| Implemented + validated | kernel (journal, authority, budgets), conservation audit, Intent-0 loop, M1 analytical bounds |
| Implemented, unvalidated | Forest training/selection, dynamic edges, teach, growth, observatory intent loop |
| Needs integration | lifecycle wiring, re-validation loops, lineage-backed priors, counterfactual attribution |
| Missing primitives | goal generation, task graph, decomposition operators, investigation op, spawn semantics, suspension states |
| Conceptual only | three spaces, unified store, hierarchical selection, allostasis |
| Argued against by evidence | consultative composition (E3, full-view), unconditional metacognition (doc 28) |

Dependency-ordered roadmap (each step states its falsifier):

1. M1 freeze (doc 27 + doc 28 corrections): tests whether
   selective updating beats unconditional at matched spend.
2. Endogenous goal formation: discrepancy → explanation →
   goal record, on live intents; falsified if generated
   goals underperform operator-supplied baselines.
3. Task graph from decomposition operators: discovered
   structure vs fixed schedule on transfer tasks.
4. Scheduled vs deficiency-driven development: gate the
   existing mechanisms on diagnosed need; falsified if
   scheduled matching performs equally.
5. Reasoning-assisted vs trial-and-error: same modification
   budget, reasoning allowed or not; measures the value
   of the reasoning contract entries.
6. Prospective acquisition: acquire-then-test vs
   reactive-only under matched lifetime budgets.
7. Local-gain vs dependency-aware allocation: the N3
   rematch — multifinal retention vs marginal gain.
8. Monolith vs distributed, per decision: standing null
   from Intent-0.1; every cellular claim faces it.

The smallest endogenous developmental cycle (milestone
spec — the convergence test for the whole program):

1. Receive an authorized purpose (operator-declared).
2. Generate an instrumental goal — logged with its
   triggering discrepancy and explanation (endogeneity =
   provenance; step 5 of §3 in the brief is an audit
   rule, not a hope).
3. Attempt a task with existing capabilities.
4. Discover a deficiency (logged, classified per §3
   taxonomy — misclassification allowed, invisibility
   is not).
5. Generate its own learning objective (must satisfy
   the milestone validity criteria: capability-not-data,
   persistence across a regime change, counterfactual
   control).
6. Reason, learn, or acquire the capability (menu §4;
   reasoning first where a worked entry applies).
7. Return to the original task; demonstrate improvement.
8. Retain or revise per V_retain; update the parent
   strategy record regardless.

A run counts only with the full journal trail from step 1
to step 8. Partial runs are findings, not milestones.

Preserved unchanged: all of docs 20–33, Intent-0/M1
evidence and negative results, frozen protocols, the
kernel and its guarantees. Nothing here authorizes
implementation or freezes any protocol.
