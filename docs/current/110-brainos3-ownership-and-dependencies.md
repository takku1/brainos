# 110 BrainOS 3 module ownership and dependency map

Status: current owners at `9921573` with proposed deltas, 2026-12-02.
[109](109-brainos3-unified-architecture.md) owns proposed contract meaning;
this map does not create new runtime registries.

## Persistent and working state

| State or decision | Current authoritative owner | Readers or projections | Proposed reconciliation |
| --- | --- | --- | --- |
| Funding, holds, charges and resource issuance | Kernel Budgets and Store records | Runtime and every governed operation | Keep one ledger; explicit parent funding/transfer and lifetime issuance accounting in new arms |
| Permit scope and epoch | Authority | Executors and lifecycle helpers | No learned policy may broaden authority |
| Durable events, receipts and record checksums | Store; `governed_job` owns attempt receipt semantics | Auditors, recovery and projections | Common committed-boundary manifest, not another journal |
| Live neural membership and weights | Forest `nets`/`by_id` and TinyNet objects | Router, development mirrors, telemetry and runtime companion bridge | Preserve Forest owner initially; explicit competence version and staged promotion adapter |
| Executable Cell membership and native deadlines | Scheduler `cells`, heap and allocator | Activities and Lifecycle | Derive companion attachments from population transitions; no second scheduler |
| Binding-local attempt state, dependencies and competence records | Activities and its `activity-*` Store records | Job dispatch and analysis views | Preserve local state; distinguish metadata competence from real neural artifact versions |
| Trial population and prospective responsibilities | Organization, scoped to its trial/workspace | DevelopmentLoop and ForestDevelopment | Discard/reconcile workspace after qualification; never publish it as another live registry |
| Live responsibility assignments and pending verification | ResponsibilityRouter | Training selection, development adapters | One routing writer per transition; qualify proposed owner changes, retain fallback/invalidation |
| Development pressure history and proposal choice | DevelopmentLoop; demo regulatory policies also choose actions | ForestDevelopment, regulator readouts | Expose compatible candidates while keeping estimators local; shadow decisions first |
| Acquisition returns, action values and RNG | AcquisitionLearner | DevelopmentalAgent | Snapshot/revalidate by context and representation version; retain raw-context rival |
| Concept membership, evidence and assignment versions | ConceptRefiner | Discovery agent and operator readout | Typed concept artifacts, independent of cell count |
| Knowledge payload validity, uses and domain epochs | KnowledgeBase in Store, with owned in-memory cache | ResearchService and authorized consumers | Shared reference envelope; original claim owner retains validation rules |
| Research queue, subscribers, intensity and calibration | ResearchService policy state; adapter owns callback descriptors | Engine and framework readout | Common checkpoint cut and explicit research-as-job adapter |
| Expertise ranking and RNG | Directory, currently fixture-local state | Caller-supplied live candidate list | Versioned exact restart state before live selection; diagnostic `snapshot()` is not a restore contract |
| Skill contracts and trusted callable bindings | SkillRegistry metadata; trusted setup/SkillExecutor bindings | Task adapters | Procedure composition references named trusted operations; no serialized executable callbacks |
| Model archives, failed/successful trial traces and retention estimates | Typed Forest/Organization archives and DevelopmentalMemory | Compatibility-filtered recall and development | Common dependencies/applicability without flattening payload types or duplicating savings credit |
| Message generations, queues, idempotency and observation roots | Exchange Store records | Endpoints and read-only snapshot | Integrate population retirement; selection policy stays outside transport |
| Neural consultation edges and their promotion evidence | Forest/EdgeAdapter | Learning and scheduler route projection | Preserve gates and full costs; do not equate with durable Exchange messages |
| Latest semantic topics and gain/pressure | Medium in memory | Periodic Cells and scheduler | Bounded projection; explicit checkpoint state if used for continuation |
| World truth, reward and hidden process identities | Demo environment and independent evaluator | Only authorized observations to learners; truth to operator diagnostics | Evaluator state and hidden seeds remain outside policy inputs |
| Dashboard, histories and derived metrics | Demo readout modules | Operator | Committed read models only; polling cannot change decisions |

Retiring a cell must not delete artifacts still referenced by a binding,
procedure, evidence chain or recovery receipt. Ending an activity must
not retire its shared worker. A transition coordinator owns reconciliation;
individual data owners retain their validation and mutation boundaries.

## Complete source inventory by ownership group

Follow-up implementation: [121](121-migration-phase-execution.md) adds
`app/continuation.py` as a composition adapter over the existing Store and
owners, and `kernel/artifacts.py` as typed reference validation. Existing
Proposal/valuation and Activities/governed-job APIs gain opt-in contracts.
The inventory below remains the 63-file audited baseline, not a fresh census
of later work. No additional neural, budget or evidence ledger is introduced.

All paths below are under `src/`; counts include `__init__.py`.
This covers all 63 source Python files, not a claim that every line was
manually reviewed. Exact symbols/imports were captured by AST in
`results/brainos3-study/source-inventory.json`.

| Group | Count | Files and ownership |
| --- | ---: | --- |
| `brainos/` compatibility composition | 1 | `__init__.py`: existing flat-name aliasing; preserve identity and import compatibility |
| `brainos/kernel/` | 8 | `__init__`, `authority`, `contracts`, `development`, `governance`, `proposals`, `resources`, `store`: authority, ledgers, attempt protocols, serialization and transactions |
| `brainos/ecology/` execution | 6 | `__init__`, `admission`, `cell`, `scheduler`, `lifecycle`, `medium`: executable identity, availability, time and local projections |
| `brainos/ecology/` competence/population | 8 | `nets`, `forest`, `forest_development`, `organization`, `responsibility`, `structure`, `inheritance`, `operational`: learning, ownership, trials, live commits and operational evidence |
| `brainos/ecology/` relationships/economics | 7 | `edges`, `exchange`, `gating`, `topology`, `valuation`, `interoception`, `latent`: distinct communication and selection mechanisms |
| `brainos/ecology/` analysis/controls | 3 | `complement`, `controls`, `seasons`: measurements and historical controlled environments; preserve experiment imports |
| `brainos/cognition/` | 12 | `__init__`, `acquisition`, `activities`, `concepts`, `control`, `development`, `devmemory`, `directory`, `epistemic`, `goal0_seq`, `regulation`, `reliability`: distinct learned and attempt-local policy owners |
| `brainos/capabilities/` | 3 | `__init__`, `primitives`, `skills`: trusted operation and procedure execution contracts |
| `brainos/app/` | 2 | `__init__`, `runtime`: composition of existing providers, not cognitive authority |
| `brainos/experiments/` | 11 | `__init__`, `exp1a`, `exp1b`, `exp1bc`, `exp1br`, `exp1e`, `exp1f`, `exp_goal0`, `exp_goal0_science`, `exp_goal0_seq`, `goal0`: preserved runners, including explicitly deprecated exploratory Goal-0 |
| `spiral/` | 2 | `__init__`, `cell`: optional primitive, separate dependency/evaluation lane |

## Dependency rules

```mermaid
flowchart TD
  Demo[Demo worlds evaluator and Observatory] --> Runtime[app Runtime composition]
  Demo --> Cognition[cognition policies and Activities]
  Demo --> Ecology[ecology population execution and transport]
  Demo --> Caps[capabilities trusted operation contracts]
  Runtime --> Cognition
  Runtime --> Ecology
  Cognition --> Ecology
  Caps --> Kernel[kernel authority budgets governance Store]
  Ecology --> Kernel
  Cognition --> Kernel
  Runtime --> Kernel
  Trials[Preserved experiment runners] --> Cognition
  Trials --> Ecology
  Demo -. optional adapter only .-> Spiral[Optional Spiral primitive]
```

These are permitted logical dependencies, not an assertion that all
imports are one-directional at file granularity. Existing ecology
ForestDevelopment imports cognition DevelopmentLoop, which imports
ecology Organization. This intentional collaboration must be mediated
by contracts/composition if later extracted; a blanket "ecology never
imports cognition" rule would fail today and is not adopted here.

Kernel has no AST imports of ecology, cognition or demo in the
inventoried baseline. Preserve that separation. Source must not import
domain demo code or hidden evaluators. Runtime's lazy `open_activities`
is composition, not a competing scheduler. Import presence alone does
not demonstrate execution or paid cost.

## Adapter ownership and removal conditions

| Adapter | Current role | Retirement or consolidation condition |
| --- | --- | --- |
| `demo/observatory/runtime_bridge.py` | Companion Cells around TinyNets and Medium projection | Retire neural-metadata shadowing only when actual competence identity, ticks and checkpoint parity are proved |
| `src/brainos/ecology/forest_development.py` | Trial mirror and governed population commits | Retain until a replacement preserves trial isolation, attempted cost and single live ownership; no speculative removal |
| `demo/observatory/framework.py` | Bind source research/skills/reliability and analysis to paid demo operations | Keep world-specific callbacks in demo; extract only demonstrated reusable orchestration contracts |
| `demo/observatory/discovery.py` | Separate governed Estate research sidecar | Shared policy integration only after D2/D3 evidence and an explicit information/cost boundary |
| `demo/observatory/persistence.py` | Learning checkpoints and policy restoration | Supersede continuation claims only after common-manifest recovery tests; old format remains a comparison/import path |
| Legacy demo controllers | Explicit `development=legacy` controls | Retain for frozen/legacy reproduction even after a new default qualifies |

Implementation package owners in [111](111-brainos3-migration-plan.md)
are responsibility roles, not newly assigned people or agents. Shared
schemas, lifecycle boundaries and the composition root require sequenced
ownership; different files do not make the work independent.
