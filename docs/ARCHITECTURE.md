# BrainOS 3 architecture contract

The one normative description of the target architecture. [STATUS](STATUS.md)
reports progress against it; numbered documents in `current/` are the
evidence and design record behind it and are not rewritten to match it.

When sources disagree, this order decides: this contract, then accepted ADRs
(`adr/`), then [109](current/109-brainos3-unified-architecture.md) (meaning),
[110](current/110-brainos3-ownership-and-dependencies.md) (owners),
[111](current/111-brainos3-migration-plan.md) (sequencing) and
[114](current/114-brainos3-decision-criteria.md) (acceptance), then reports.
[129](current/129-traceability-matrix.md) is the per-mechanism keep/merge
record; [40](current/40-module-map.md) describes modules. The HTML specs in
`specs/` are design inputs, not contracts.

Baseline: `main` at `122fbb9` (2026-12-03).

## Motivational vocabulary

Purpose is externally authorized direction; a drive is contextual pressure or
opportunity; a goal is a desired state; an intention is an adopted commitment
to pursue a goal. Activities are attempts, actions are operations, and competence
is demonstrated ability. A developmental objective concerns improving the
system itself. Action selection alone does not establish an intention, and
endogenous goal formation never grants authority to revise purpose.

[145](current/145-purpose-drives-goals-and-intentions.md) defines these terms,
their mapping to code and their BDI/planning foundations. Endogenous Motivational
Dynamics names the proposed generation, arbitration and revision process; it is
not a new controller or a claim of completed implementation.

Objective development uses a versioned dependency graph through existing
owners ([ADR 0028](adr/0028-objectives-evolve-through-existing-owners.md),
[design 151](current/151-endogenous-objective-graph-development.md)). Activities
owns durable goals and their links to explicit intentions; local policies
propose revisions from evidence. Shared goals and competence references do not
imply shared authority or automatic cell creation. This is an O1 architectural
requirement. Activities-owned records and objective-bound research admission are
implemented; the full objective lifecycle, autonomous policy and O1-O4
qualification remain pending ([155](current/155-integrated-developmental-implementation.md)).

Developmental need denotes evidence of a purpose-relevant shortfall or
uncertainty. A developmental opportunity is a feasible proposed change with a
causal hypothesis, matched alternative and independently checked net value over
a declared horizon. These extend existing valuation and owner contracts; they
do not introduce a scalar global drive. Churn, idleness, error and model size
are diagnostics whose causes require investigation. Unknown value remains
unknown. [154](current/154-post-reboot-developmental-audit.md) defines this
framing and separates it from the legacy churn-based pressure readout.

## Collective cognition research boundary

[DRCF](current/152-developmental-reentrant-cognitive-field.md) unifies the
proposed research on Plato's Key interoperability, developmental organization
and persistent collective identity ([ADR 0029](adr/0029-drcf-as-a-deferred-research-framework.md)).
Collective contexts would arise through selective recurrent interactions and
affect subsequent local cognition, without requiring a permanent central mind
or universal latent vector. This is a deferred research hypothesis, not a
qualified runtime layer. Existing owners and authorized purpose remain binding;
O1-O4 integration takes priority. Closed consensus/oscillator implementations
remain closed. Offline receipt comparison is not mechanism qualification.

## Settled decisions

Changing any of these needs new evidence and an ADR.

1. One trusted kernel, one Store, one resource ledger, one Scheduler. No
   second scheduler, population registry, evidence ledger or knowledge database.
2. Forest owns live neural weights. Organization owns isolated developmental
   trials and never becomes a second live population (ADR 0008).
3. Activities owns intentions, attempts, bindings and jobs; the kernel's
   `governed_job` owns admission and settlement (ADR 0004).
4. Typed knowledge owners stay distinct (KnowledgeBase, ConceptRefiner,
   SkillRegistry, DevelopmentalMemory, competence owners). They converge on
   shared identity, dependency and invalidation references, not on one payload.
5. Local policies propose work through compatible decision contracts. A common
   economy does not mean a central cognitive optimizer. Unknown values stay
   unknown, and `continue`, `wait` and `conserve` are always representable.
6. Independent outcomes qualify learning, communication and development; a
   proposer never certifies its own prediction.
7. Authority and budget admission cannot be overridden by learned value. Spent
   cost stays spent after rollback.
8. Complexity must earn its place: a mechanism enters the default only through
   the three milestones below, and a test pass is not scientific qualification.
9. Communication layers stay distinct: Exchange (durable transport and
   lineage), Medium (bounded local projection), EdgeAdapter (a learned neural
   relationship), Directory (partner proposals). They share contracts, not code.
10. Closed directions stay closed: oscillatory coordination, the consensus layer
    and embedding Spiral (docs 136-138, STATUS). Legacy DevOps is a comparison
    arm, never an alternative production direction.

## Classification

Every module has exactly one class in [inventory.toml](inventory.toml), and
`tests/test_architecture.py` enforces it. Import reachability is computed
(`py tools/architecture.py reach`); it is a lower bound on what the live path
can load, not proof that a module executes or is needed.

| Class | Meaning | Rule |
| --- | --- | --- |
| active-core | Required by the selected architecture | May be live |
| optional-capability | Qualified, available when useful, default off | Opt-in only |
| integration-candidate | Implemented, awaiting integration and qualification | Must not be on the live path until reclassified |
| experimental-control | Frozen runner, fixture or legacy arm | Kept for comparison; runners hash-frozen |
| rejected | Evidence for a closed direction | Never imported; hash-frozen |
| compatibility | Superseded path kept for migration or reproduction | Needs a named retirement condition |
| environment | Demo world, independent evaluator, read-only observatory | Demo only |

## Three milestones per mechanism

Passing one never implies the next (doc 114).

1. **Implemented**: mechanism and focused tests exist, opt-in.
2. **Integration correct**: runs through its existing owner on the composed
   path, with recovery, settlement and version checks proven on that path.
3. **Scientifically qualified**: beats matched-resource controls on a frozen
   protocol with fresh seeds. Only then is it eligible for the default (M8).

## Known structural drift

**Execution has four generations of paths.** Each is legitimate, but they do
not yet share one admission, capacity, version and settlement contract:

| Path | Location | Notes |
| --- | --- | --- |
| Serialized jobs | `Activities.execute` (`cognition/activities.py:313`) | Default |
| Concurrent staged jobs | `Activities._execute_staged` (`:344`), `Scheduler._concurrent_jobs` (`ecology/scheduler.py:77`) | Opt-in profile, doc 142 |
| Periodic ticks | `Scheduler.step` (`:169`) via `demo/observatory/runtime_bridge.py:135` | Companion Cells around TinyNets |
| Neural training | `Forest.run_custom_cycle` (`ecology/forest.py:706`), `training_wave.py` | Driven by the Observatory, outside Activities |
| Observatory cycle | `Engine.advance` (`demo/observatory_server.py:325`), `FrameworkServices.advance` (`demo/observatory/framework.py:259`) | Composes the above |

`FrameworkServices` opens either the serial reference or the explicitly selected
concurrent Activities profile. The base handler summarizes validation; the
domain-research opt-in adds governed acquisition stages. Native Forest training
still uses its private training path rather than staged Activities jobs.

**The runtime still mirrors Forest cells.** Forest holds real weights;
`ForestCell.competence_version` now binds Activities to the authoritative neural
version (ADR 0021 S2). Companion descriptors remain display metadata. The mirror
tick path and native training remain separate execution strategies requiring
the common admission/recovery contract (R2/R3/R7).

**Live orchestration lives in `demo/`.** The live entry imports flat demo
modules through `sys.path`. Only demonstrated, domain-independent orchestration
moves into `src` owners (R8); worlds, evaluators and read models stay in demo.

## Work packages

Consolidation packages, mapped onto the existing gates and migration packages.
They are not new research directions.

| Package | Priority | Existing owners and paths | Done when | Gate / doc 111 |
| --- | --- | --- | --- | --- |
| R1 Architecture and configuration | High | This contract, `inventory.toml`, Runtime composition | One named BrainOS 3 integration profile composes only active-core and qualified-optional modules, with a profile test refusing incompatible combinations | All |
| R2 Execution unification | Critical | `cognition/activities.py`, `ecology/scheduler.py`, `ecology/training_wave.py`, `kernel/governance.py` | Periodic work, staged jobs and neural training share admission, reservation, capacity, version check, cancellation and settlement contracts; specialized strategies remain | Gate 1, M2 |
| R3 Competence ownership | Critical | `ecology/forest.py`, `ecology/competence_adapter.py`, `demo/observatory/runtime_bridge.py` | Activities bind versioned Forest competence; companion descriptors retired from competence claims | M2, M4 |
| R4 Epistemic and capability integration | Critical | `cognition/inquiry.py`, `capabilities/instruments.py`, `capabilities/semantic.py`, `cognition/concepts.py`, `capabilities/skills.py`; S6 slice in `demo/relational_*` | S6 shown: acquisition, independent verification, executable competence, retained improvement with the semantic provider removed | Gate 2, M4 |
| R5 Collective organization | High | `cognition/directory.py`, `ecology/exchange.py`, `cognition/devmemory.py` | Consultation and organizational recall run live and beat recall-disabled and independent controls at matched cost | Gate 3, M5 |
| R6 Developmental economy | High | `ecology/valuation.py`, `kernel/proposals.py`, `cognition/development.py`, `cognition/regulation.py`, `ecology/forest_development.py` | One candidate envelope across operations; unknown stays unknown; matched trained continuation can win | M3, M6 |
| R7 Persistence and lifecycle | Critical | `kernel/recovery.py`, `app/continuation.py`, `ecology/lifecycle.py`, `demo/observatory/persistence.py` | Common checkpoint manifest qualified on the composed path across interruptions, retirement, artifact dependencies and settlement (A01/A02 closed) | M2 |
| R8 Application and Observatory | High | `demo/observatory/framework.py`, `demo/observatory_server.py` | Reusable orchestration moved to source owners; the Observatory is a read-only projection of committed state | M8 |

Sequence: R1, then R2, R3 and R7 as one shared engineering foundation,
then R4, R5, R6, R8. The joint R2/R3/R7 design and its first slices are in
[ADR 0021](adr/0021-execution-competence-recovery-foundation.md). R7 is exercised throughout R2 and R3 (every new
execution or competence transition gets its crash and settlement tests in
the same change), not deferred until they finish. Integrating cognition
into an execution architecture that cannot yet preserve state, ownership and
resource obligations would have to be redone. Gate 4 (doc 113 lifetime
experiment) qualifies the whole; it is not a work package.

### Convergence rule

Every new implementation declares its relationship to what exists: it
**extends** an owner, **replaces** a path (naming the retirement condition),
or **justifies** why both survive (as a control, a compatibility route or a
different contract per doc 129). A package is not complete while its new
path runs beside the old one as an opt-in: completion means consumers moved,
the old path is compatibility-only or retired, and the evidence below holds.
No package adds a scheduler, controller, state registry or resource economy.

| Package | Replaces | Stays authoritative | Becomes compatibility-only | Evidence that permits removal |
| --- | --- | --- | --- | --- |
| R2 | Per-path admission and settlement in companion ticks (`runtime_bridge.py:135`) and Observatory-driven training (`Forest.run_custom_cycle`); `FrameworkServices` opening Activities without the profile | Scheduler (time, cells), Activities (attempts, jobs), `governed_job` (admission, settlement), Forest (training algorithm) | Serialized `Activities.execute` as a reference control once staged execution is the Observatory default | Default parity digest unchanged or deliberately re-baselined; recovery drills pass on the composed path; doc 114 engineering eligibility |
| R3 | Companion-Cell descriptors standing in for competence | Forest weights and their versions | `runtime_bridge.py` neural-metadata shadowing | Actual competence identity, ticks and checkpoint parity proven (doc 110 adapter table) |
| R7 | Observatory undo-to-cut and continuation profiles as separate restore claims | Store, kernel recovery, one checkpoint manifest | Old checkpoint format as an import path (`observatory/persistence.py`) | A01/A02 closed; interruption at each transition step leaves no ghost references, double settlement or funding reset |
| R4 | Validation probes and summary jobs labeled as research | Activities, instruments, semantic proposer, ConceptRefiner, SkillRegistry | Estate discovery sidecar (`observatory/discovery.py`) | S6 retained improvement with the provider removed, against structural controls |
| R5 | Fixture-only consultation and recall | Directory, Exchange, DevelopmentalMemory | Fixture snapshots | Live recall on/off at matched cost (Gate 3 qualification) |
| R6 | Policy-specific value units across Regulator, DevelopmentLoop, Proposal | `valuation.candidate`, `kernel.proposals.Proposal`, operation catalogue | Legacy candidate schemas | Calibrated comparable estimates; matched continuation can win (M6) |
| R8 | Domain-independent orchestration in `demo/observatory/framework.py` | Source owners (Activities, Runtime) | Legacy DevOps arm stays as a declared control | Observatory reads only committed state; extracted orchestration has source tests |

## Convergence metrics

What consolidation should reduce, reported in STATUS at each committed
checkpoint. Lint counts and module counts are not among them.

| Metric | At `122fbb9` | After S1 | Source |
| --- | --- | --- | --- |
| Competing execution paths | 5 | 5 | Known structural drift table |
| Admission mechanisms outside the kernel contracts | 1 (`Scheduler._step` by hand) | 0 | ADR 0021 S1 |
| Abandoned-hold recovery rules | 2 (undo-to-cut only; plain Runtime none) | 1 (`Budgets.reconcile_abandoned`) | ADR 0021 S1 |
| Duplicate state representations (competence) | 1 (Forest weights vs companion descriptors) | 1 (Forest weights vs companion descriptors) | R3 |
| Temporary adapters with open retirement conditions | 5 (doc 110 adapter table, excluding legacy controls) | 5 (doc 110 adapter table, excluding legacy controls) | doc 110 |
| Disconnected mechanisms (integration candidates) | 11 src + 7 demo | 11 src + 7 demo | `inventory.toml` |
| Independent developmental decision paths | 4 (Regulator, DevelopmentLoop, Proposal selector, legacy DevOps arm) | 4 (Regulator, DevelopmentLoop, Proposal selector, legacy DevOps arm) | R6 |
| Unresolved cross-owner lifecycle boundaries | A01, A02 open | A01, A02 open | doc 111 M2 |

## Enforced checks

`tests/test_architecture.py`, pure AST, no imports executed:

- every `brainos` and demo module classified once; no stale entries
- no rejected module reachable from the live entry or imported anywhere
- no integration candidate on the live path without reclassification
- kernel imports no ecology, cognition, capabilities, app or experiments
- the package never imports demo, tests, tools or Spiral, and is stdlib only
- only runners import runners
- frozen runners, preregistrations, provider pins and rejected fixtures match
  `experiments/FROZEN.sha256` (LF-normalized)

Checks grow with the contracts they test; none is written ahead of the
architecture it would check.

| Invariant | Enforcement | Status |
| --- | --- | --- |
| No undocumented architectural change | Inventory and contract consistency | Enforced (R1) |
| No historical evidence mutation | Frozen code hashes | Enforced (R1) |
| No rejected mechanism in active execution | Reachability and import checks | Enforced for imports (R1); configuration profiles with R1's integration profile |
| One execution architecture | Execution-contract conformance for every path in the drift table | With R2 |
| One authoritative state owner | Ownership and mutation-boundary checks | With R3/R7 |
| One resource economy | Conservation and admission on the composed path | With R2/R7 |
| No misleading qualification claims | Commit-specific verification manifest for STATUS test claims | Next, before R2 claims |

## Done

BrainOS 3 consolidation is finished when all of these hold: one contract
(this), one integration profile, unified execution admission (R2), neural
competence bound to activities (R3), independent capability acquisition (R4),
live consultation and recall (R5), common developmental contracts (R6),
whole-organism recovery (R7), legacy paths isolated (enforced above), and the
doc 113 lifetime experiment against matched-resource baselines. Module count,
test count, cell count and message volume are not success measures.
