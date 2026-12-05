# 109 Proposed unified BrainOS 3 architecture

Mathematical/research companion:
[122 Developmental control and inquiry](122-developmental-control-and-inquiry.md).
Its four problem classes preserve the ownership contracts here; they do not
introduce four software modules or replace the accepted migration gates.

Status: accepted working direction, 2026-12-02; detailed schemas and
later integration remain conditional. M0/M1 execution is recorded in
[116](116-m0-m1-contract-repairs.md). Baseline implementation and findings:
[107](107-brainos3-architectural-audit.md). This specifies an incremental
target within the existing Python package, local Store, authority,
resource ledger and Scheduler. It introduces no new service, language,
database, universal neural representation or mandatory population size.

## Outcome and boundaries

The target is a continuous, purpose-directed process in which ordinary
work, inquiry, refinement, consultation, practice, delegation, division,
consolidation and recall expose comparable decision contracts where
their estimates are actually comparable. Components retain distinct
state owners, algorithms and clocks. "Common economy" means common
identity, admission, cost, outcome and dependency semantics—not one
omniscient optimizer or one global synchronous cognitive step.

Preserve ADRs 0001-0008, frozen fixtures, negative results and explicit
legacy arms. The ontology below is a proposed translation contract,
not a retrospective renaming of old experimental entities. Acceptance
is governed by [114](114-brainos3-decision-criteria.md).

## Common ontology

The motivational vocabulary is clarified in
[145](145-purpose-drives-goals-and-intentions.md): drives motivate consideration,
goals describe desired states, and intentions are adopted commitments. These
meanings do not require separate registries for each term.

| Entity | Identity and lifetime | Owner and current mapping |
| --- | --- | --- |
| Purpose | Enduring authorized mission, operationalized through versioned outcomes, constraints, utility definition and horizon; outlives an attempt | Kernel `Purposes` for opt-in versioned authorization; legacy purpose strings remain descriptive |
| Drive | Contextual pressure or opportunity to consider inquiry, action or development; not a commitment or authority | Existing measurements/proposal inputs; no complete motivational mechanism or additional registry implied |
| Goal | Desired external or internal state with an evaluable outcome criterion; developmental objectives concern improving abilities or organization | Existing objective/candidate descriptions; a candidate is not yet an adopted commitment |
| Intention | Selected, adopted commitment to pursue a goal, with resolution/reconsideration conditions and purpose/selection provenance where available | `Activities` intention records; an adopted external goal may qualify, while caller creation alone does not prove endogenous formation |
| Activity | One resumable attempt; created through terminal, possibly with multiple bindings | `Activities`; ending it does not retire its cells |
| Cell | Stable computational participant identity, availability generation and competence references | Existing Scheduler attachments and Forest population through explicit adapters; neither owns the other's parameter representation today |
| Binding | Participation of a cell in one activity, with isolated working state and expected competence version | `Activities` binding records; many bindings may reference one cell |
| Job | Bounded trusted operation with immutable inputs, resource cap and terminal/unknown receipt | `Activities` dependency graph; kernel `governed_job` owns admission and settlement |
| Concept | Revisable distinction with scope, evidence and lineage, independent of a neural unit | `ConceptRefiner`; a cell may use many concepts, and many cells may cite one |
| Evidence | Observation/result with source, acquisition time, dependency roots and verification status | Original producer owns the observation; KnowledgeBase and Exchange retain typed references and projections |
| Capability | Demonstrated ability under stated contexts, versions, cost and validation rule | Qualification records attached to competence/skill artifacts; no new permanent cell required |
| Procedure | Reusable composition of trusted named operations and explicit completion conditions | Existing skill contracts extended with bounded composition and qualification; stored descriptions cannot load code |
| Relationship | Versioned contextual opportunity for useful interaction, with cost and revocable evidence | Forest edges, router ownership and consultation relationships remain typed instances, not synonyms |
| Artifact | Versioned retained payload, owner, dependencies, applicability and retention policy | Typed KnowledgeBase, skill, concept, competence and memory owners behind a common reference envelope |
| Developmental operation | Candidate change with a control, evidence requirements and reversible promotion boundary | Existing operation catalogue and valuation candidate contract, admitted through existing governance |

A cell can retire while a validated artifact survives. A capability claim
can expire while its historical evidence remains. A copied artifact
does not become a new independent witness or acquire authority.

## Proposed contract extensions

Extend `ecology.valuation.candidate` and `kernel.proposals.Proposal`
rather than adding another proposal class. Existing callers continue
under their documented legacy schemas; a new schema version is opt-in.

Each new candidate must name:

- Its principal, purpose/intention/activity references, operation kind,
  producing estimator and schema version.
- Context epoch and relevant cell identity generation, competence,
  concept and artifact versions. These are separate version domains.
- A horizon and matched `continue` reference; expected utility delta,
  uncertainty status, evidence roots and applicability conditions.
- Resource vectors for admission, expected execution and future
  maintenance; declared utility conversion if scalar ranking uses one.
- Risk in compatible utility units, plus independent hard constraints
  which risk pricing can never override.
- Trial/evaluation rule, promotion preconditions, cancellation,
  retention and recovery owner, deadline and scoped idempotency key.

Unknown or incompatible estimates remain tagged unknown/incomparable.
Missing legacy provenance stays missing; an adapter must not fabricate
verification, zero cost or confidence to fill a new field. A common
artifact reference should carry namespace, kind, stable ID, payload
version/digest, owner principal, producer receipt, dependencies,
applicability epoch and verification status. Typed payload owners
validate it; the Store persists it. This is not a second evidence ledger.

## Decision process

For a declared horizon H, comparable candidates may be ranked by

`E[delta U_H] - lambda dot C_H - R_H`,

subject to authority, availability, resource, deadline and safety
constraints. Costs already included in the utility definition must not
be subtracted again. Baselines and estimators must share the utility
definition, horizon and conversion schedule before their scores are
compared. Otherwise admit only a declared bounded comparison trial or
retain a partial ordering. Feasible `continue`, `wait` and `conserve`
alternatives are always representable; zero spend is not failure.

1. Local mechanisms observe their own evidence and propose operations.
   Acquisition learns source returns; concepts propose distinctions;
   research proposes investigations; the directory proposes partners;
   development proposes structural changes. None grants authority.
2. Existing progress/availability controls reject stale participants
   and duplicate evidence before ranking. Candidate admission names
   budgets and compatible clocks; it does not infer them from scores.
3. A bounded local selection policy chooses known-value work or an
   informative trial. Multi-conflict admission must retain feasible
   alternatives, correcting A04 before relying on joint selection.
4. Existing Scheduler dispatches trusted bounded jobs. Admitted resource
   caps and actual attempted costs are owned by the kernel, not by the
   proposing learner or a dashboard.
5. An independent outcome path evaluates the promised result. It feeds
   estimator calibration and retention only with appropriately scoped
   outcomes; the proposer cannot certify its own prediction as truth.

There is no requirement that every class always offers an alternative
or every local decision solves a global knapsack. Use small reference
selectors for correctness comparisons, and measure scheduling overhead.

### Unknown value and the acquisition trap

The existing `benefit=None` contract is retained. Add explicit reasons:
unmeasured, under-sampled, stale, unidentifiable or incomparable.
Uncertainty about a source's usefulness differs from measured negative
return. Unknown work can compete for a finite exploration allocation
with an explicit information target and stopping rule. Authority and
cost bounds still apply; novelty itself earns no utility credit.

Do not adopt an arbitrary new exploration quota as scientifically
optimal. Compare the existing raw-context policy, fixed-budget random
exploration, uncertainty-directed exploration and representation-aware
proposals on a fresh protocol. When concepts change, invalidate or
re-evaluate affected value estimates with retained lineage; do not wipe
unrelated evidence. Keep raw observations accessible where authorized
until a learned abstraction earns its downstream use (R27-R28).

## Target flow using existing owners

```mermaid
flowchart LR
  Obs[Authorized observations and outcome receipts] --> Local[Existing local learners and development policies]
  Art[Typed retained artifacts] --> Local
  Local --> Propose[Shared versioned candidate envelope]
  Propose --> Admit[Feasibility and bounded local admission]
  Admit --> Sched[Existing Scheduler and Activities]
  Sched --> Kernel[Authority reservation and durable job admission]
  Kernel --> Work[Trusted staged operation]
  Work --> Promote[Version checked owned-state promotion and settlement]
  Promote --> Outcome[Independent outcome and applicability checks]
  Outcome --> Obs
  Outcome --> Art
```

These are logical roles. Runtime remains the composition root; the
Store and budget owner remain singular. Modules and deployment units
need not correspond one-to-one with boxes.

## Persistent competence and lifecycle

First expose an explicit Forest competence adapter. Current companion
Cell metadata is not a weight artifact. A proposed update captures
expected weight/content versions, produces staged state, qualifies it
against a continuation, and promotes only while participant and
ownership versions still match. Forest remains live neural owner in
the initial stages, with Scheduler attachment derived from it under
the adapter contract. Organization stays an isolated trial workspace.

For retirement or fission, one transition owner must prevalidate every
affected binding, router assignment, relationship, Exchange generation,
archive reference and budget obligation. Record the transition intent
and terminal receipt; block or invalidate stale promotions, fail/rebind
dependent waits, preserve competence artifacts and never reuse a retired
identity. If several commits are necessary, persist a recoverable
intermediate state and define its reconciler. Do not claim that a
Python lock makes cross-owner persistence atomic.

Promotion and checkpoint design must keep work already performed paid.
ADR 0007 explicitly rejected a whole-cycle rollback transaction that
could erase charges for in-memory training. Use bounded staged jobs
and durable attempt receipts, not a giant transaction around the
organism. A03 must be repaired before expanding callable failure-cost
use; blocked-before-admission, failed-after-attempt and crash-unknown
must stay distinguishable.

## Retained intelligence

KnowledgeBase owns claim validity and epochs; ConceptRefiner owns
assignments; SkillRegistry owns executable-contract metadata;
DevelopmentalMemory owns contextual traces; competence owners own
model payloads. Share dependency references and invalidation semantics,
not a universal payload or authority model. Model and trace compression
may be lossy and must declare codec/version and qualification.

Recall returns a candidate with compatibility and stale-context checks.
Copying or looking up does not earn causal savings. Count reuse savings
only against a charged, matched reacquisition/control estimate; one
avoided cost is credited once. Invalidation stops future use but retains
history. Explicit retention/eviction must protect live dependents,
receipts and evidence needed for audit and recovery.

## Communication

Keep Exchange as transport and evidence-lineage substrate, Medium as
bounded local semantic/regulatory projection, and EdgeAdapter as a
particular learned neural relationship. Do not pretend these interfaces
have equal durability, guarantees or cost. Directory selection remains
a proposal requiring current availability and independently checked
outcomes. Receipt does not mean answer validation, training or benefit.

A consultation operation must choose among an ordinary answer, evidence,
procedure reference or optional latent codec under the same cost boundary.
Latent maps require source/recipient competence versions, full map and
anchor identity, expiry/refresh policy and transfer validation. Current
rounded fit digests do not satisfy that identity contract. Both ridge
and rotation remain rivals; latent transfer is off by default until K2
and K4 have evidence. Freshness is assessed against the support needed
for the claim, not merely the newest convenient observation.

## Recovery, concurrency and observation

One binding owns one attempt's working state. Shared competence updates
are serialized by explicit version checks; callbacks are cooperative and
must terminate. Dependencies must fail or unblock on retirement,
cancellation, deadline or unknown producer results. Unknown attempted
work is not blindly replayed; an authorized new attempt needs a new
identity and accounted resources. External side effects remain outside
the staged guarantee unless a provider supplies reconciliation.

A full checkpoint needs a manifest tying kernel journal head and budget
identities to population/artifact versions, activity graph, scheduler
deadlines and allocator/RNG state, Medium, controller and environment
state, clock domains and pending effects. Capture through a quiescent
committed-boundary barrier; use SQLite backup with WAL awareness and a
durably published manifest. A newer database plus older JSON snapshot
must be refused or explicitly reconciled, never silently labeled exact
continuation. Copies and process-boundary fault tests must prove this
before live migration. Observer reads only project committed state.

## Alternatives and tradeoffs

| Alternative | Benefit | Why it is not the recommended default |
| --- | --- | --- |
| Continue adding independent controllers | Lowest immediate change cost; preserves fixtures | Does not resolve ownership, recovery or incompatible policy/cost contracts |
| One central cognitive optimizer and population registry | Superficially uniform decisions and ownership | Unvalidated estimators, bottleneck, high migration risk and conflict with ADRs 0004/0008 |
| One representation or neural cell type for everything | Simplifies some payload interfaces | Rejects legitimate typed artifacts and assumes unproved latent superiority |
| Rewrite the kernel and all scientific runners | Maximum implementation freedom | Discards the strongest engineering controls and comparability without evidence of necessity |
| Incremental adapters and common contracts | Reuses working owners, reversible empirical slices | Temporary adapter cost and explicit partial integration; accepted only while measured gates justify it |

## Assurance and open decisions

The proposed boundaries raise security, verification, reliability,
operations, observability and maintainability. They do not authorize a
new external connector, paid service or personal-data store. Controls
below are **required design obligations**, not newly implemented passes.

| Claim or threat | Owner/control | Evidence status and deciding check |
| --- | --- | --- |
| Untrusted observations/artifacts cannot authorize or load code (spoofing/elevation) | Authority, named handler/primitive/skill registries; data-only payloads | Current named boundaries inspected; proposed adapters need refusal tests for forged principal, scope and version |
| Copying does not manufacture evidence or hide tampering | Typed producer receipts, payload digest and retained roots | Exchange/KnowledgeBase mechanics exist; cross-artifact forged-root/conflict tests pending |
| Failed or interrupted work retains cost and owned terminal state (denial of service through stranded reservations) | Kernel receipts and lifecycle reconciler | A03 confirmed open; failure/crash/cancellation sweeps required |
| Retrieval cannot turn historical claims into independent truth | Reliability, source groups, context epochs and independent evaluators | R20 evidence is conditional; integration feedback/poisoned-copy tests pending |
| State survives interruption without funding or clock reset | Checkpoint transition owner using Store backup and a common manifest | A01 open; process restart and mismatched-manifest rejection pending |
| Observation cannot dispatch or mutate development | Committed read models, CycleGate and journal correlation | Bounded existing evidence in doc 97; extend polling/interleaving oracles per slice |
| Adapters do not become competing owners | Runtime composition and package/import/contract checks | Proposed fitness checks and eventual adapter retirement tests |

Python callbacks remain trusted code, not a sandbox. This is a local,
single-authority design; authenticated distributed transport and
multi-tenant security are not established. Open choices: the exact
artifact envelope schema, cross-owner transition persistence, horizon
calibration and unknown-work exploration policy. [111](111-brainos3-migration-plan.md)
assigns these to bounded prerequisite slices instead of hiding them
inside an implementation task.
