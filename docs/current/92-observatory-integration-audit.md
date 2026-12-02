# Observatory source integration audit (2026-12-01)

Scope: the live `demo/observatory_server.py` composition root, its
mixins, and the `src/brainos` interfaces it invokes. This is an
integration audit, not a scientific validation of every experiment.

## Implemented in this update

- Shutdown signals the cycle worker, waits for its in-flight cycle,
  closes the HTTP listener, freezes engine state under its lock, saves,
  and closes the store. Further Ctrl-C signals are ignored during cleanup.
- Checkpoints serialize to a temporary file in the checkpoint directory,
  flush and fsync, then atomically replace the named checkpoint. A failed
  serialization or replacement preserves the previous checkpoint.
- The live worker saves `latest` every 25 successful cycles. Failures are
  reported without treating a filesystem failure as a training failure.
- Checkpoints retain operator communication/science/regulation settings,
  division mode, developmental evidence and competition trials, archived
  and suspended weights, retired ids, cooldowns, creation history,
  task learning, adaptive population cap and review history.
- Restored population membership follows the saved live nets, including
  founders that were removed. Suspended cells remain available to the
  existing governed reactivation path.
- The core responsibility router now saves its policy settings and
  consecutive dedicated-cell stagnation counters, alongside its existing
  owners, verification queue and contextual developmental memory.
- Coverage now identifies responsibility routing, developmental memory,
  governance and the regulation selector, and names additional gaps.

Old checkpoints remain readable. State absent from an old checkpoint
uses existing defaults; previously lost evidence cannot be reconstructed.
Runtime scheduling deadlines, inboxes and Medium state are rebuilt; this
is a learning-state checkpoint, not an exact process snapshot. The live
database and existing checkpoint were not rewritten during this work.

## Current source integration

| Subsystem | Live integration |
| --- | --- |
| Runtime, Authority, Budgets, Store | Shared governance root, journal and metering |
| Forest, TinyNet, EdgeAdapter, gating, valuation | Live training and consultation |
| Scheduler, Cell, Medium, Lifecycle | Companion cells tick; semantic/regulatory signals; lifecycle controls |
| Complement, seasons, control environments | Probes, science readouts and environment selection |
| Operational records | Per-cell purpose, actions and measured contribution |
| Regulation and proposal selector | Self-regulator diagnoses and selects bounded responses |
| Responsibility and developmental memory | Routed training, verification, archived traces and contextual penalties |
| Goal-0 sequential engine | On-demand isolated probe; not the live population |

## Remaining adapters

These modules are exposed as `not-wired` in `/api/coverage`. They are
not interchangeable with the current Forest contracts, and are not
claimed as implemented by this update.

| Module | Work required for a live adapter |
| --- | --- |
| `ecology.organization`, `cognition.development` | Map Forest membership, routing and held-out evaluation to Organization; replace the competing demo DevOps policy with a single trial owner |
| `cognition.epistemic` | Govern research requests and knowledge epochs through ResearchService; supply a real investigation/verification callback |
| `cognition.reliability` | Supply externally verified binary outcomes, predictor provenance and calibration history; quorum agreement alone is insufficient |
| `ecology.inheritance` | Adapt critical adoption and stall evaluation to Forest child creation |
| `ecology.structure` | Consolidate demo structural governance with source spawn/retire transactions while preserving refusal/rollback behavior |
| `ecology.interoception` | Define viable bands and units for the live reserve/latency signals before applying pressure control |
| `capabilities.skills` | Adapt task execution to versioned SkillSpec validation and rollback contracts |
| `spiral.cell` | Separate optional PyTorch runner exists; a Forest adapter must define training, state and FLOP accounting before replacing TinyNet |

Frozen experiment runners remain standalone. Their results are not live
observatory evidence. Source mechanisms should retain their own tests
and experiment contracts when adapters are added.

## Consolidation boundary confirmed by follow-up

`Engine.step_one` first calls the core router's `observe`/`rebalance`, may
apply a governed growth request, then calls the separate demo
`DevOps.evaluate` and applies its proposals. The Organization
`DevelopmentLoop` uses its own transactional `Organization.trial`; it is
not the live population's structural owner. Thus sharing a memory class or
governance kernel does not unify developmental execution.

The bounded follow-up consolidates context signatures, metadata cleanup and
failure-candidate indexing inside `DevelopmentalMemory`, and passes trial
identifiers through both existing callers. It does not replace either
developmental policy. Before a Forest adapter, specify one proposal/trial
owner, one before/after held-out evaluation contract, charged training cost,
rollback with expenditure retained, and checkpoint restoration of pending
trials. Prove that contract on a copied fixture before moving the live loop;
keep the frozen experimental runners unchanged. Competence-ranked,
compatibility-filtered ancestor selection is now implemented in core and the
live created-child call path (doc 91, ADR 0003). Counterfactual retention
valuation and one shared developmental trial owner remain open work.
