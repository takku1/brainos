# 151 Endogenous objective graph development

Status: architectural design with a partial implemented record/commitment slice,
2026-12-05. Full integration and scientific qualification remain pending.
Decision: [ADR 0028](../adr/0028-objectives-evolve-through-existing-owners.md).
Extends [145](145-purpose-drives-goals-and-intentions.md),
[149](149-minimal-origin-application.md) and
[150](150-live-domain-learning-integration.md) in both core and live demo.

## Decision and current evidence

Implementation checkpoint (2026-12-05): `Activities` now mixes in
`ObjectiveRecords`, with scoped durable revisions, typed relations, exact
intention references, bounded records and execution-time revalidation.
`DomainLearning` has a record bridge and the Observatory has graph projections.
These narrower implementation facts supersede the missing-code observations
below; they do not establish independent local deliberation or O1-O4 acceptance.
The helper is classified active-core because Activities imports it directly;
this classification does not qualify autonomous objective development.

Prerequisites fail closed across revisions: changing either endpoint makes
the relation stale and blocks pursuit until the same dependency is revalidated
against both current revisions. Historical `requires` edges remain obligations
and participate in cycle rejection. Revising wording or priority does not
withdraw a prerequisite. Explicit dependency withdrawal is not implemented;
use a distinct successor objective when changing the dependency structure.

Use a persistent, versioned objective graph, revised through the existing
evidence-to-action feedback loop. A graph is the representation; feedback is
how it develops. Neither requires another controller. This is the objective
development part of Endogenous Motivational Dynamics, not a competing framework.
Objective and goal retain the same meaning from doc 145.

Inspection of the current working tree establishes these narrower facts:

- `src/brainos/kernel/purposes.py:Purposes` already governs authorized purpose
  versions. Endogenous interpretation must remain subordinate to that authority.
- `src/brainos/cognition/activities.py:Activities.intention` records purpose,
  resolution and status, but has no explicit versioned objective reference.
- `src/brainos/cognition/epistemic.py` already owns retained knowledge,
  invalidation, research admission and feedback. It does not expose a durable
  typed objective graph and revision lifecycle.
- `demo/origin_development.py` retains generated research goals with receipts
  and a parent question. `demo/observatory/domain_learning.py:request` likewise
  forms observation-backed questions, but selects the requester with the fewest
  prior requests. This permits descendant participation without establishing
  independent cell deliberation or competence-sensitive responsibility.
- `demo/operational.py:block` projects a functional role when available;
  otherwise it projects a stream/operator objective. Its action selector remains
  the scheduler. A measured role description is not evidence of goal adoption.
- `demo/observatory/readouts.py` constructs `hierarchy` from purpose, current
  stream/operator objective and per-cell counts. Those are not committed graph
  relationships. Neither screenshots nor this inspection establish autonomous
  objective development in the running process.

Preserve existing acquisition, provenance and competence mechanisms. The missing
contract is persistent desired outcomes and their changing relationships, with
explicit links to commitments and organizational evidence.

## Ownership and execution

| Responsibility | Existing owner to extend |
| --- | --- |
| Authorized mission, scope and constraints | Purposes; operator-only revision |
| Candidate formation and reconsideration | Local cognitive policies, consuming KnowledgeBase/ConceptRefiner evidence and ResearchService outcomes |
| Durable goal identity, revisions, relations, participation and intention links | Activities, using its existing Store and transactions |
| Evidence validity and changing understanding | KnowledgeBase and typed knowledge/competence owners; referenced by identity/version |
| Research admission and value feedback | ResearchService; unknown gain stays unknown |
| Job admission, dispatch and resource settlement | Existing Scheduler and governed execution |
| Responsibility pressure and structural comparison | DevelopmentLoop/ForestDevelopment and DevelopmentalMemory |
| Display and navigation | Existing Observatory readouts and UI; read-only projections |

Activities is the persistence boundary for goals and commitments, not a global
goal proposer or optimizer. Small record helpers may be factored beneath it;
they do not acquire independent dispatch, authority, budgets or population state.
Local policies may propose different goals from different evidence and
competencies. Shared goals can have several participants. Shared competence
references avoid duplicating knowledge merely because several goals need it.

## Record and relationship contract

A goal has stable identity and immutable revisions. A revision records:

- principal/budget scope and authorized purpose ID/version;
- desired state and operational scope; optional strategic, functional or
  developmental description, never a required role taxonomy;
- originator, proposing participant, evidence references and knowledge epochs;
- resolution criteria, evaluator/version, applicability and reconsideration
  conditions; unevaluable proposals remain candidates;
- lifecycle state, priority rationale, uncertainty, expected value when known,
  estimated effort and separately recorded actual expenditure;
- responsible participants, capability requirements, predecessor revision,
  revision reason and supporting receipt references.

Relations have their own identity, endpoint revisions, scope, provenance and
status. Candidate relations are distinguishable from committed relations.

| Relation | Direction and meaning |
| --- | --- |
| supports | A contributes to B; this alone proves neither necessity nor sufficiency |
| requires | A cannot be pursued or resolved as specified until B's stated criterion holds |
| refines | A gives a more specific interpretation of B |
| enables | A opens an opportunity to pursue B; not a mandatory prerequisite |
| conflicts | A interferes with B under recorded conditions; symmetric |
| substitutes | A is an alternative to B for a stated outcome/context; symmetric within that scope |
| invalidates | A's verified result undermines B; retain the actual contradictory evidence |

Allow multiple parents. Do not require the whole graph to be acyclic: conflicts
and alternatives naturally form cycles. Detect cycles in active hard
prerequisites and retain an explicit blocked/reconsideration result rather than
dispatching deadlocked work. Reject self-relations. Symmetric relations have
canonical endpoint ordering. Every committed goal must retain a traceable
purpose connection; a connection asserts relevance, not authorization or truth.

No automatic transitive achievement, utility summation or authority propagation.
Resolving a prerequisite does not resolve its dependents. Conflicts require
explicit arbitration with the existing authority/value gates; substitutes do
not silently cancel one another. Shared benefits must not be counted once per
parent when comparing organizational value.

## Lifecycle and causal loop

Candidate, active, suspended, resolved, invalidated and superseded are goal
states. Active means accepted as a relevant desired outcome; an explicit
intention is still required to commit resources to pursuit. Generate, refine,
decompose, merge, reprioritize, delegate, suspend, resolve, invalidate and
reactivate are revision operations, not new scheduler commands.

Refinement preserves identity when the same outcome is clarified. Materially
different outcomes create successor identities. Decomposition creates related
goals without implying that all children suffice for the parent. Merge retains
old identities as superseded, preserves all provenance and explicitly migrates
affected links. Delegation changes participation without claiming competence.
Reactivation requires fresh validity checks and a reason; recurrent maintenance
can reopen under a new revision while preserving earlier satisfaction evidence.

The loop is:

1. Observe or retain a research result, concept, contradiction, competence
   assessment or operational outcome under existing governed execution.
2. Local policy proposes a goal/revision and typed relations, with evidence,
   purpose relevance and testable criteria. An incident is not required.
3. Validate scope, references, dependencies and bounded value/exploration
   conditions; commit the accepted revision transactionally. Record rejection
   or deferral reasons. Proposal is not adoption.
4. Adopt an Activities intention referring to the exact goal revision. Select
   participants using applicability, measured competence, cost and availability;
   missing competence can motivate a developmental goal. Preserve uncertainty
   and bounded exploration rather than inventing a competence score.
5. Execute existing activities/jobs. Learning and outcome evaluation produce
   evidence, not automatic goal satisfaction. Completion of a research job
   establishes only the result its independently checked criterion supports.
6. Reconsider affected goals and intentions when evidence, purpose versions,
   competence or dependencies change. Suspend stale pursuits before further
   effects; historical receipts remain valid records of their original scope.
7. Aggregate recurring workload, maintenance, dependency, learning interference
   and knowledge requirements into developmental comparisons. Compare keeping
   the generalist, learning, capacity change, delegation, cooperation, spawning,
   division, merging and retirement net of their costs. A new goal never creates
   a cell automatically. Descendants receive the same proposal/revision path.

An updated belief may invalidate a goal before its next job; already-running
effects follow the existing cancellation/revalidation contract, without claiming
rollback of spent resources or irreversible effects. Goal records are data and
never supply executable evaluators or grant capabilities.

## Core and demo delivery slices

1. **O1 core contract:** add Activities-owned versioned goals/relations and
   explicit intention references. Check transactional revisions, endpoint and
   purpose scope, shared dependencies, blocked prerequisite cycles, lifecycle,
   stale evidence, idempotent retries and checkpoint/recovery. Keep legacy
   intentions readable; missing goal provenance is unknown, never reconstructed
   as endogenous adoption. Define retention/capacity and charge proposal,
   validation and maintenance through existing governed work.
2. **O1 live integration:** replace demo-only goal lists as authoritative state
   with references to core records. Connect observation and research-result
   proposals, reconsideration and explicit commitments through FrameworkServices.
   Preserve the original UI. Project actual committed nodes/edges, origin,
   evidence, revisions, participants, criteria and blocked dependencies. A
   hierarchy is a spanning view with cross-links; label legacy projections and
   absent provenance. Reads must not propose, revise, dispatch or advance time.
3. **O2 competence coupling:** use goal-linked capability deficits to motivate
   paid private learning. Independently qualify competence and its version;
   neither a goal nor a successful acquisition receipt certifies a neural role.
4. **O3 responsibility coupling:** local descendants propose/refine subordinate
   and shared goals, adopt commitments and propose organizational trials.
   Attribution must distinguish proposer, adopter, worker and action scheduler.
   Shared competence and cross-component goals must work without one-cell-per-goal
   allocation. Structural decisions remain comparative.
5. **O4 cumulative qualification:** drifting evidence, demand and obsolete
   specialization exercise invalidation, consolidation and reactivation across
   restart. Optimize independent purpose outcomes per actual resource spent;
   goal count, graph depth and population are diagnostics, never rewards.

Freeze fresh-seed evaluation before running it. Compare the evolving graph with
a frozen-goal policy and the current research-question policy at matched
authorized budgets; report actual spend and evaluate independent purpose
outcomes. Keep random-agenda and no-research controls from doc 149. Supply the
same observations and research access where the comparison permits them, so
extra information is not mistaken for better objective development.

Discriminating acceptance cases include: research alone generates a useful
goal; one competency supports multiple parents; cells adopt different justified
goals; changed evidence invalidates a pursuit; criterion failure prevents false
resolution; obsolete goals are suspended or consolidated; retaining one cell
wins when division has no value; and restored state preserves relationships
without duplicate commitments or unmetered replay. These are required future
checks, not recorded passes.

## Alternatives, risks and rollout

A scheduler-generated tree is simple and remains a useful display, but loses
shared prerequisites and independent responsibility. A flat question queue
already supports bounded inquiry, but cannot express the requested lifecycle
or distinguish durable outcomes from attempts. A new global controller would
duplicate ownership and make local objective development harder to establish.
The chosen graph extends the current explicit-commitment boundary.

Main risks are self-reinforcing invented goals, priority thrashing, growing
metadata cost, duplicate value credit and stale dependency chains. Mitigations
are receipt-backed revisions, independent outcome criteria, bounded proposal
work, explicit reconsideration conditions, shared value attribution and
versioned dependency checks. No numerical priority formula or fixed curriculum
is accepted without evidence.

Introduce additive records behind the existing opt-in developmental path, then
integrate the single founder before descendants. Preserve old checkpoints and
frozen controls. Disable new proposal/adoption at a quiescent checkpoint to
roll back the policy; retain historical graph records and settle existing work
through existing owners. Do not mutate or restart the live process for this
design change.

Open implementation questions: minimum evaluable criterion representation,
bounded retention policy, local arbitration under incomparable values, and
causal credit for shared outcomes. Resolve these in the first implementation
slice with explicit contracts and discriminating checks. They do not justify
postponing durable objective identity to O3.
