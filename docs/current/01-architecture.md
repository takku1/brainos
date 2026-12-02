# Current BrainOS architecture

Implemented baseline: `9921573`, verified against source on 2026-12-02.
BrainOS is a resource-bounded developmental-intelligence research system.
Its running implementation combines a trusted kernel, a neural ecology,
cognitive mechanisms and a domain-specific demo through explicit adapters.

This is the current implementation overview. The proposed next design is
[109 Unified architecture](109-brainos3-unified-architecture.md), supported
by the [107 architectural study](107-brainos3-architectural-audit.md).
That proposal is not a shipped architecture or authorization for a rewrite.

## Owners and boundaries

| Boundary | Current responsibility | Main implementation |
| --- | --- | --- |
| Trusted kernel | Authority, finite resource vectors, reservation/charge/release, local durable records and hash-chained events | `src/brainos/kernel/` |
| Composition and execution | Runtime wires Store/Authority/Budgets/Scheduler/Lifecycle; one Scheduler owns executable Cell attachments | `app/runtime.py`, `ecology/scheduler.py`, `ecology/cell.py` |
| Neural population | Forest owns live TinyNets, learned neural edges, training allocation and population indices | `ecology/forest.py`, `nets.py`, `edges.py` |
| Functional development | DevelopmentLoop measures pressures and trials operations in Organization; ForestDevelopment mirrors and commits accepted changes to Forest | `cognition/development.py`, `ecology/organization.py`, `forest_development.py` |
| Intentional activities | Intentions, attempts, binding-local working state, dependencies and bounded staged jobs | `cognition/activities.py`, `kernel/governance.py` |
| Acquisition and concepts | Source/action learning and outcome-based abstraction refinement | `cognition/acquisition.py`, `concepts.py` |
| Knowledge and research | KnowledgeBase owns claims/epochs; ResearchService owns requests, coalescing, calibrated acquisition policy and notifications | `cognition/epistemic.py` |
| Communication | Exchange owns durable generation-checked messages, receipt, bounded queues, scoped idempotency and evidence lineage | `ecology/exchange.py` |
| Retained competence and reliability | Skills, contextual developmental memory, compatible recall, provenance and verified-outcome weighting | `capabilities/skills.py`, `cognition/devmemory.py`, `reliability.py` |
| Application and independent evaluation | Cyber/Estates, primitive/connector adapters, scoring, live policy composition and read-only Observatory | `demo/` |

The [ownership map](110-brainos3-ownership-and-dependencies.md) lists every
source module and the persistent/working state it owns. Source framework
code stays independent of demo vocabulary and hidden evaluator truth.

## What the live demo executes

```mermaid
flowchart TD
  E[Explicit Engine cycle] --> F[Forest neural training]
  E --> D[Measured ForestDevelopment window]
  D --> O[Organization trial copy]
  O --> C[Governed structural commits into Forest]
  E --> R[Paid validation research and governed evidence deliveries]
  R --> A[Producer owned analysis Activities]
  E --> S[Separate Estate concept learner]
  E --> B[Companion Cell synchronization and periodic Scheduler ticks]
  A --> K[Existing Runtime and kernel resources]
  F --> K
  C --> K
  S --> K
  B --> K
```

Forest's learning path is cycle-driven by the demo. New measured cyber
runs use bounded private-copy training waves with owner-only settlement;
experiments default to sequential slots. Neither is the asynchronous
Scheduler path (see [115](115-procedural-specialization-and-concurrency.md)). Companion Cells expose
operational state and neural descriptors; their `params` are not the
TinyNet weights. Analysis Activities use the existing Scheduler but do
not thereby migrate Forest learning to staged competence commits.

Measured development is the default cyber arm. Forest is the live
population owner; Organization is a trial workspace under
[ADR 0008](../adr/0008-measured-development-in-the-live-demo.md).
`development=legacy` preserves the older controllers as a comparison.

Concept discovery currently runs on a separate governed Estate beside
the Forest. It is not yet the representation driving Forest decisions.
The live research adapter measures existing learners, creates summary
jobs and sends charged epistemic deliveries. Its VOI gate and automatic
change detection are disabled in that configuration. Learned expertise
routing and latent alignment remain separately tested candidates, not
an autonomous live cell-consultation policy.

## Execution, learning and effects

An executable Cell owns persistent state, parameters, a native period
and bounded input state. Activities separate reusable competence from
attempt-local Binding state. A Job invokes a trusted named handler on
immutable inputs and promotes staged owned state only if versions and
availability remain valid. Kernel admission/settlement supplies durable
attempt receipts. Callbacks are cooperative trusted Python; this is not
a preemptive scheduler, code sandbox or distributed runtime.

Immediate `governed()` operations and durable `governed_job()` attempts
have different recovery contracts. Ordinary message receipt is not
verification, learning or useful effect. Exactly-once external side
effects are not established; external reconciliation requires provider
support. Medium is a bounded semantic/regulatory projection, not a
second durable message or evidence store.

## Resource and evidence contracts

Authority and budgets remain distinct from learned value estimates.
New funding is operator-controlled; holds reserve resources and actual
attempts must remain paid even when a model or structural trial is
rejected. Compute, governance overhead and physical cost stay separate.
The legacy live budget/funding path is not a proof of a strict shared
lifetime resource ceiling.

Unknown benefit is already represented explicitly in the valuation
candidate contract. That contract is only partly used across policies;
current development is not one global purpose optimizer. Qualification
requires independent outcomes, relevant context/competence versions,
held-out controls and priced work. Copied or correlated observations
are not independent confirmation.

## Current limits

The opt-in [phase implementation](121-migration-phase-execution.md) adds
`app/continuation.py` for named common-cut profiles and cross-owner
population transitions, and `kernel/artifacts.py` for typed references.
Proposal schema 2 and compatible valuation leave legacy callers intact.
An isolated Activities/Cell pilot uses induced concepts in actual action
competence. It matches raw tabular learning; it does not connect discovery
to the running Forest or establish cumulative intelligence.

Full-organism continuation and global lifecycle/dependency reconciliation
remain open. The study's callable failure-cost reservation and joint
feasible-alternative defects are repaired by [M1](116-m0-m1-contract-repairs.md),
with verification scoped separately from concurrent cyber changes. The
baseline findings remain in [107](107-brainos3-architectural-audit.md).
Passing component tests does
not establish indefinite liveness, integrated cumulative intelligence or
that every implemented operation should run by default.

The next design connects existing owners through common proposal,
artifact, version, cost and outcome contracts. Its [migration plan](111-brainos3-migration-plan.md),
[lifetime benchmark](113-brainos3-lifetime-benchmark.md) and
[acceptance criteria](114-brainos3-decision-criteria.md) retain their
conditional gates. The working direction is accepted; the subsequent
instruction to proceed through the phases authorizes bounded implementation
work while preserving the live-migration and scientific promotion gates.
The trusted kernel and scientific baselines survive that work.

Historical architecture inputs and superseded plans are retained in the
[architecture archive](../archive/2026-12-02-architecture-reconciliation/README.md).
They supply provenance, not the default description of the current system.
