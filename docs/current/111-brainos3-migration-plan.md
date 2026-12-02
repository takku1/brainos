# 111 BrainOS 3 staged migration plan

Status: working direction accepted, 2026-12-02; bounded phase work proceeding.
[116](116-m0-m1-contract-repairs.md) records their execution. Later
packages retain the prerequisites below; this is not permission to
replace or migrate the existing live organism.
M0 preservation and the M1 repairs have now passed their isolated checks;
doc 116 records the exact source scope and concurrent-worktree limit.
Current owners and accepted decisions remain in force. Dependencies
below are engineering/research prerequisites, not a hard-coded
developmental hierarchy inside the organism.

Execution update: [121](121-migration-phase-execution.md) records the subsequent
instruction to proceed through this sequence, the M2/M3 opt-in mechanics,
isolated M4 pilot and remaining gates through M8. The table below retains the
original package contracts; its conditional labels are prerequisites, not a
claim that implemented test profiles qualify every live path.

## Preservation contract

Before implementation, capture the source revision, dirty state, protocol
and runner hashes, dependency/toolchain configuration, seed manifests,
existing controls, test evidence and available result/checkpoint files.
Use SQLite online backup for an open WAL database; preserve its matching
model/state manifest. Do not copy only `live.db`, reuse sealed seeds or
reset spending to obtain a clean comparison.

Frozen runners and preregistrations remain byte-identical. Shared source
mechanism changes need the protocol's parity checks; if semantics must
change, retain an explicitly versioned legacy mechanism/arm and issue a
new protocol. Historical results are never silently regenerated as if
they used the new implementation. Keep the current `development=legacy`
and measured-development paths available as defined controls.

## Work packages

Owners below are implementation responsibility roles. M0/M1 were
executed inline after the study's acceptance; the remaining entries
describe their original planned scope. "Defined" means bounded enough to prepare the change when
authorized; "conditional" names a missing contract or preceding gate.

| Package | Outcome and owner | Prerequisites | Intended write scope | Deciding checks and reversal |
| --- | --- | --- | --- | --- |
| M0 baseline manifest | Reproducible preservation set; verification owner | Existing snapshot and result locations | New manifest/runner under a study or verification path; catalog/status references | Verify checksums, source identities, seed pool separation and a restore on copies. No production mutation. **Defined.** |
| M1 contract repairs | Correct callable failure settlement A03 and feasible-alternative joint selection A04; kernel/regulation owners | M0, retained reproductions from doc 107 | `kernel/governance.py`, `cognition/regulation.py`, focused tests and existing issue documentation | Each probe must fail as a regression before repair and pass after; exhaustive small joint cases, failure-cost exceptions and held-budget invariants. Existing scientific controls unchanged. Revert isolated fixes if regressions appear; never release actual spent funds as rollback. **Defined.** |
| M2 common recovery and lifecycle boundary | One recoverable transition/cut across existing owners; Runtime/lifecycle owner | M0/M1, agreed manifest and transition semantics | Existing Store/Runtime/Lifecycle/Activities plus Forest/structure/router/Exchange adapter boundaries and copy-only recovery tests | Inject failure at admission, staging, population update, responsibility move, detach, message retirement and final receipt. Prove no ghost references, double settlement, clock/funding reset or unauthorized replay. Reversal keeps old read/import format and disables the opt-in path; use a preserved compatible manifest, not a newer DB with older JSON. **Conditional: A01/A02 open.** |
| M3 proposal and artifact compatibility | Opt-in versioned candidate/reference envelope; contract owner | M0, explicit schema choice; M1 before using joint selection | Existing `valuation.py`, `proposals.py`, typed owner adapters, compatibility/serialization tests | Unknown/incomparable/stale round trips; invalid units, forged principal/version and duplicate evidence rejected; old callers retain old behavior. No new scheduler/store. Disable new schema route if incompatible. **Conditional: schema not accepted.** |
| M4 first integrated cognitive slice | One paid inquiry can produce evidence, optional concept refinement/practice and an independently scored outcome on existing competence; cognition adapter owner | M2/M3 for state-changing integration; isolated pilot may precede live promotion | Generic orchestration seams in existing cognition/capabilities; world-specific callbacks in a new demo fixture; source-only and end-to-end tests | Supplied request and self-proposed inquiry share the governed operation path. Compare continue/raw acting against concept-assisted acting. Verify caller/evaluator isolation, no duplicate charge, binding isolation, version invalidation and restart. Disable opt-in slice; retain its artifacts as unqualified history. **Conditional: D2/D3 remain research questions.** |
| M5 consultation and retained-artifact reuse | Cells can propose, request and validate another competence or compatible retained artifact; communication/retention owners | M2-M4, freshness and exact restart contracts | Existing Exchange/Directory/epistemic/devmemory/skills adapters and a separate fixture | Requests terminate on cancellation/retirement; stale/replayed evidence does not promote competence; ordinary answers/cache compete at matched cost; directory RNG/evidence restore exactly. Recall beats fresh reacquisition only if measured. Disable learned routing/recall separately. **Conditional: G5 remainder/Memory-1 open.** |
| M6 developmental choice integration | Measured trials for competing practice, delegate, width, fission and retention alternatives; population owner | M2-M5 and calibrated comparable estimates | Existing DevelopmentLoop/Organization/ForestDevelopment and router composition; isolated mentorship fixture | Matched trained continuation, benefit-sharing/null-interference worlds, no-division controls, teacher/failed-trial/maintenance charges, context-version promotion. Compare original pressure policy. Preserve frozen catalogue defaults; reverse routing/structural decisions through qualified transitions. **Conditional: D4/D5, long-horizon retirement open.** |
| M7 lifetime evaluation | Execute a frozen integrated protocol; experiment owner independent of policy owner | Engineering gates, prepared/tuned baselines and accepted freeze of doc 113 | New benchmark app and prereg/results only; no changes to old fixtures | All arms use equal ceilings and information interfaces; analyze per-world outcomes including failures, with held-out seed and artifact manifests. Uncertainty or negative effect leaves the new default unaccepted. **Conditional: benchmark draft not frozen.** |
| M8 controlled adoption | Make only demonstrated pieces eligible as defaults; runtime/operator owner | M7 and decision criteria in doc 114, recovery drill on copies | Narrow composition/configuration and observatory projections, versioned migration/import code | New default must satisfy correctness, purpose and maintenance gates. Begin on a disposable run/copy; an existing live run requires an explicit compatible migration and user authorization. Never erase failed-arm evidence. **Conditional; not authorized here.** |

M2 and M3 require sequenced changes to shared contracts and Runtime.
M4-M6 can be investigated independently in isolated fixtures, but their
integration depends on those contracts. A failed science gate does not
prevent unrelated kernel correctness repairs; a repaired kernel does not
waive an unsuccessful behavioral gate.

## Representative first slice

Start with one persistent learner and two overlapping activities. One
performs useful work while the other investigates an uncertain source.
An inquiry returns provenanced observations; an optional concept change
invalidates only affected estimates. A practice job may then propose an
updated competence version. Evaluate against the same learner continuing
ordinary raw-context work with equal resource access. Include a world
where no distinction helps, and one where a source remains valuable
despite initially poor empirical returns.

This slice needs no fission, latent communication, new neural substrate
or autonomous research specialist. Its purpose is to show the shared
contract improves the decision path without fabricating benefits.
Instrument proposal, admission, attempt, result, independent outcome
and retained artifact as distinct events.

## Migration controls

- Shadow selection observes the same committed inputs and makes no
  mutations. If a shadow's computation informs the organism, count its
  cost in that arm; off-line analysis stays evaluator-side.
- Do not dual-write two authoritative populations or knowledge stores.
  Adapters translate and reference the current owner; publication has
  one expected version and one owning receipt.
- Add compatibility before switching consumers. Keep old reads and
  legacy execution until the new path has parity and a deliberate
  retirement criterion. No destructive schema contraction is part of
  this plan.
- Population rollback is a new governed transition or staged rejection,
  not deletion of an event or budget history. If rollback cannot restore
  pending dependency semantics, keep the path disabled.
- A whole-organism save/restore comparison must include environment,
  clocks, queues, counters, RNGs, artifacts and spending. Weight equality
  alone is insufficient.
- Public readouts state which path ran, which estimates were unknown,
  what was charged and which result was verified. They cannot quietly
  reclassify executed work or turn a delivery into competence credit.

## End of the temporary adapters

Remove a temporary adapter only after its consumer has moved to the
validated owner contract, old checkpoint/fixture access has a supported
compatibility route, and tests prove the adapter no longer supplies
unique behavior. [112](112-brainos3-mechanism-disposition.md) contains
removal candidates and evidence requirements. No existing module is
declared unused solely because it is absent from the proposed diagram.
