# Integration and Research Plan: Next Developmental Phase (doc 71)

Status: PLAN (living). Reference architecture:
`BrainOS_Cognitive_Framework.html` (target state, with evidence
stamps). Supersedes nothing; doc 52 (Gate A–H roadmap) remains
the engineering gate sequence and this plan maps onto it.

## Why now

BrainOS has accumulated individually demonstrated developmental
mechanisms (allocation, coordination, fission, inheritance,
research retention; docs 05/09, 60, 67, 69, 70) but no evidence
that they function together as one organism, and no cognitive
mechanisms beyond single-pass prediction. The integrated organism
has not yet beaten a competent fixed baseline (docs 22, 51, 65).
The risk is building an ever more sophisticated organization of
simple predictors. This plan orders the work by dependency and
states, for each item, what would count as failure.

## Verified current state (source-checked, 65b3c1e)

| Area | What exists | What does not |
|---|---|---|
| Substrate | Journal, permits, budgets, `kernel/governance.governed` used by structure, epistemic, observatory | Goal-0 and Forest still hand-roll (Goal-0 frozen by hash) |
| Runtime | `app/Runtime` composes store, authority, budgets, Scheduler, Lifecycle, Medium | Forest (sync), Scheduler/Lifecycle (async), Goal-0, ResearchService and the observatory are separate execution paths |
| Valuation | `ecology/valuation.candidate` contract: benefit with uncertainty, UNKNOWN distinct from negative, costs and risk separate, named estimator | No selector comparing candidates across mechanism classes; demo `devops.py` chooses by fixed priority (prune → create → divide) |
| Research | `cognition/epistemic`: KnowledgeBase (epochs, provenance), ResearchService (retrieval, coalescing, VOI, intensity, change detection) | Researchers are capacity slots sharing one investigation callback, not independent research cells (see Track C corrections) |
| Memory | Semantic substrate (KnowledgeBase); population retention (doc 05) | Working, episodic, procedural, prospective, transactive memory |
| Cognition | Single forward pass per cell; learned input gains | Recurrence, persistent working state, attention as routing, multi-step reasoning |
| Representation | TinyNet (one hidden layer) | Reusable composable primitives; factorization beyond weight sharing |

## Dependency order

```
A0 runtime convergence ──┐
                         ├─> A1 developmental selector V(m|s,g) ──> I0 integration
K  substrate (done) ─────┘                ^
B0 recurrence ──> B1 working memory ──> B2 episodic retrieval ──┘
C0 epistemic corrections ──> C1 independent research ──> C2 transactive memory
D0 compositional representation ──> D1 factorization / concepts
```

A and B are the critical path and proceed in parallel. C and D
proceed in parallel and feed I0. Nothing in B–D waits for A0.

## Track A — Runtime and developmental integration

**A0 Runtime convergence.** One live runtime in which cell
activity, learning, research, structural operations and
application effects are scheduled events with lifecycle state,
bounded communication and governed spend. Experimental harnesses
(fixtures, `experiments/`, Goal-0) stay separate for
reproducibility and are never ported.
- First deliverable: an adapter that runs a Forest cycle as
  Scheduler work and the ResearchService as a scheduled cell,
  inside `Runtime`, behind a flag; parity test against the current
  synchronous path on one demo seed (same spend, same competence
  within tolerance).
- Failure: parity cannot be reached without changing Forest
  numerics → keep paths separate and document why.

**A1 Developmental selector (P0).** One mechanism through which
retrieve, research, train, consult, delegate, divide, consolidate,
teach and abstain compete as responses to a diagnosed deficiency,
built on the existing `candidate` contract. Each mechanism class
contributes an estimator (benefit ± uncertainty, cost, risk);
the selector chooses by net value where estimable, runs a bounded
trial where value is UNKNOWN, abstains when nothing clears cost,
and learns estimator calibration from realized outcomes (as the
research service already does per domain).
- First deliverable: `cognition/development.py` (name provisional)
  selector + estimators for three existing classes (train,
  research, fission), replacing nothing yet.
- Progress: `cognition/regulation.py` (doc 77) implements the
  selection core with disagreement diagnosis as the first pressure
  source; estimators and live wiring remain.
- Experiment Development-0: deficiencies of known type (knowledge
  gap, competence gap, interference, none) in a fixture; arms:
  selector, fixed-priority rules (current devops), random choice,
  oracle. Pass: selector beats fixed and random on outcome per
  flop and abstains correctly on "none". Failure is informative:
  fixed priority may be adequate at this scale.

## Track B — Foundations of cognition (P1, parallel)

Minimal falsifiable experiments before any organizational
complexity. Communication, prediction accuracy or population size
do not count as cognition.

- **B0 Cognition-0, recurrence.** Tasks needing state across steps:
  delayed cue, ambiguous observation resolved by later evidence,
  two-step composition. Arms at matched compute: feedforward cell,
  feedforward with external memory buffer, recurrent cell,
  recurrent population exchanging state. Pass: recurrence beats
  feedforward and buffer at equal flops on held-out sequences.
  Requires a recurrent cell type in `ecology/nets` (stdlib, BPTT
  truncated).
- **B1 working memory.** Bounded active state with explicit
  release; measure capacity, interference, and cost.
- **B2 Memory-0, episodic retrieval.** Retrieve past episodes
  (including failures) to improve current decisions; arms:
  retrieval, replay-only, no memory; measure false recall.
- **B3 Attention-0.** Relevance-allocated activity (gating which
  cells run, not only input gains) vs uniform at equal compute.

## Track C — Epistemic and cumulative development (parallel)

**C0 Corrections to the research service** (this round; see
§ Corrections applied). Make the current primitive honest before
building on it.

**C1 Research-1, independent research capability.** Researchers
as cells with their own investigation methods and competence,
so specialization can be measured; test sustained overload then
saturation (division and retirement both observed).

**C2 Transactive memory.** A cell discovers that another cell
already knows how to solve its problem (who-knows-what index
built from demonstrated competence, priced lookup). Compare
against research-from-scratch and broadcast query.

**C3 Selective belief revision.** Replace whole-domain
invalidation with per-entry contradiction tracking; calibrate a
sequential change detector (CUSUM/SPRT) on independent seeds.

**C4 Cumulative-1.** Does inherited competence free resources for
novel discoveries (not only cheaper acquisition, doc 69)?

## Track D — Representation and abstraction (parallel, longer)

TinyNet cannot extract shared computational primitives, which caps
factorization, concept formation, communication efficiency and
cumulative conceptual (not weight) inheritance.
- **D0** a compositional representation: a library of small learned
  operations composed per task (modular networks / program-like
  composition), stdlib-first.
- **D1 Abstraction-0**: tasks sharing a sub-computation; pass if a
  primitive learned once is reused at lower cost on new tasks and
  survives distribution shift. Weight averaging, correlated outputs
  or shared labels do not count.

## I0 Integration-0 (after A1 + B0 + C1)

Persistent environment with changing authorized objectives;
compare the integrated organism against competent fixed, modular
and adaptive baselines; ablate each mechanism; measure external
outcomes per flop.

## What stays experimental

Fission, consolidation, research population sizing, teaching and
inheritance controllers remain fixture-level until A1 can call
them as estimator-backed candidates. No new standalone controller
is added to the live demo.

## Discipline (unchanged)

Frozen evidence is byte-unchanged (`goal0_seq` hash, `experiments/`,
`*_fixture.py`, intent runners, spent seeds 31–110, 200–279, seals
9021/9022). Every new experiment gets a prereg doc before its
evaluation seeds run, matched controls, priced measurement, and an
explicit failure condition. No wholesale rewrite.

## Corrections applied to the research service (C0, this round)

Review findings (external review of 65b3c1e), each verified in
source before changing it:

| Finding | Change |
|---|---|
| Knowledge attributed to the first researcher | Source is the capacity slot that served it; docs state slots are not independent researchers |
| Verification defaults to acceptance | Unverified results are stored with `verified: false`; an optional `require_verified` stops them answering |
| Duplicate keys counted as corroboration | Corroboration requires an identical payload digest from a different source; a same-source repeat is not corroboration; a disagreeing payload marks the entry contested and it stops answering until re-established |
| Expected benefit multiplied across consumers | Aggregated as max + (1 − overlap) × rest; `overlap` default 0.5 (benefits partly shared) |
| Low-value requests declined before they can accumulate | Declined questions keep a latent demand ledger; later askers add to it, and the accumulated value can queue the question |

Not changed this round (tracked in C1–C3): independent research
cells, endogenous research direction, selective revision,
calibrated change detection, demonstrated retirement.
