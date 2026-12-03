# Module Map — `src/brainos` and `demo/`

One package, stdlib only, Python ≥3.12. Organized into
subpackages (doc 57): `kernel/`, `ecology/`, `cognition/`,
`capabilities/`, `app/`, `experiments/`. Links below point at canonical
locations; flat names resolve through one alias finder
with identical module identity (doc 57). Kernel (governance) and ecology
(learning) are deliberately separate layers: ecology code
may never bypass kernel accounting.

## Kernel (trusted; never learned, never self-modified)

| Module | Role | Key symbols |
| --- | --- | --- |
| [contracts.py](../../src/brainos/kernel/contracts.py) | Errors, canonical encoding, ids, resource vectors | `Refused`, `encode`, `digest`, `uid` |
| [store.py](../../src/brainos/kernel/store.py) | Durable records + hash-linked journal + effect reconciliation | `Store` |
| [authority.py](../../src/brainos/kernel/authority.py) | Operation-bound permits + epoch control; never executes payloads | `Scope`, `Authority` |
| [resources.py](../../src/brainos/kernel/resources.py) | Budgets as sunlight: holds, charges, releases under caps | `Budgets` |
| [runtime.py](../../src/brainos/app/runtime.py) | Composition root: wires kernel + ecology, `open_forest` | `Runtime` |
| [epistemic.py](../../src/brainos/cognition/epistemic.py) | Research as a service: knowledge substrate (epochs), VOI-gated governed investigation, learning-progress intensity, change detection (doc 70) | `KnowledgeBase`, `ResearchService` |
| [reliability.py](../../src/brainos/cognition/reliability.py) | Epistemic reliability: claim kinds copying cannot upgrade, per-context Brier ledger on verified outcomes, class-conditional effective independence, log-odds pool (docs 78/79) | `claim`, `propagate`, `verify`, `ReliabilityLedger`, `effective_n`, `error_correlation`, `pool_log_odds` |
| [regulation.py](../../src/brainos/cognition/regulation.py) | Developmental regulation v0: disagreement diagnosis, candidate proposals, growth-gated selection, coherent action with dissent (doc 77) | `diagnose`, `Regulator`, `coherent_action`, `growth_value` |
| [devmemory.py](../../src/brainos/cognition/devmemory.py) | Contextual developmental memory: latent unit traces, soft failure penalties, value-based eviction (doc 91) | `DevelopmentalMemory` |
| [development.py](../../src/brainos/cognition/development.py) | Developmental loop: measured pressures (interference, redundancy, low value, saturation, divergence, disagreement) → catalogue operations → trials (doc 80) | `DevelopmentLoop`, `PRESSURES` |
| [scheduler.py](../../src/brainos/ecology/scheduler.py) | Async scheduler: many clocks, one budget, no blocking | `Scheduler` |
| [medium.py](../../src/brainos/ecology/medium.py) | Two planes, one object: semantic streams vs regulatory gain | `Medium` |
| [exchange.py](../../src/brainos/ecology/exchange.py) | Governed, bounded cell-to-cell messages: generation-checked identities, idempotency, expiry, request/response, kernel-derived evidence lineage (docs 101/102) | `Exchange`, `Endpoint` |
| [directory.py](../../src/brainos/cognition/directory.py) | Expertise directory: who can answer, learned from verified outcomes (discounted UCB; doc 103) | `Directory` |

Invariant: reserve-before-compute everywhere; rollback keeps
expenditure; journal events are never deleted. See docs 08/09.

## Ecology (learned; evidence-gated)

Progress contracts (docs 94/97): `cognition/control.py` supplies `CycleGate` and
`EvidenceTrial`; `ecology/admission.py` supplies bounded fair admission alongside
preferred work. Domain adapters declare evidence identity and experimental
horizons; observation never advances these controllers.

Experimental acquisition mechanisms (doc 93):

| Module | Role | Key symbols |
| --- | --- | --- |
| [acquisition.py](../../src/brainos/cognition/acquisition.py) | Domain-free acquisition and conditional action values; outcome credit and reusable policy state | `AcquisitionLearner` |
| [concepts.py](../../src/brainos/cognition/concepts.py) | Concept records with provenance/lineage; split or merge only on held-out outcome gain beyond a complexity cost (doc 99, doc 100) | `ConceptRefiner` |
| [primitives.py](../../src/brainos/capabilities/primitives.py) | Trusted operation registration, allowlists, finite metering and public receipts through kernel governance | `Primitive`, `PrimitiveExecutor` |

The estate, incidents, endpoint vocabulary and actuator semantics for this line
remain in `demo/discovery/`; the separate runner is `demo/epistemic_development.py`.

| Module | Role | Key symbols |
| --- | --- | --- |
| [cell.py](../../src/brainos/ecology/cell.py) | Single execution primitive: persistent state, native period | `Cell` |
| [nets.py](../../src/brainos/ecology/nets.py) | Trainable micronets that discover specialization | `TinyNet`, `mask_pull` |
| [latent.py](../../src/brainos/ecology/latent.py) | Standalone latent alignment math, declared arithmetic costs and rounded fit-data provenance; not wired into the Exchange (doc 105) | `LatentMap`, `fit_rotation`, `fit_ridge`, `compose`, `fit_hub` |
| [forest.py](../../src/brainos/ecology/forest.py) | Population + learned consultation (1B, repaired in 1B-R) | `Forest`, `run_arm` |
| [edges.py](../../src/brainos/ecology/edges.py) | Learned edges: consultation without imitation (a·z+b, receiver w) | `EdgeAdapter`, `FIXED_GRAPH` |
| [gating.py](../../src/brainos/ecology/gating.py) | Promotion gate: must beat no-edge and shuffled baselines by margin | `gate_decision`, `gate_verdict` |
| [structure.py](../../src/brainos/ecology/structure.py) | Governed structural operations: spawn (via `Forest.add_net`) and retire (archive, then `Forest.remove_net`) under permit, hold/charge and journal | `spawn_cell`, `retire_cell` |
| [lifecycle.py](../../src/brainos/ecology/lifecycle.py) | Contribution-aware development, not survival-of-fittest | `Lifecycle` |
| [topology.py](../../src/brainos/ecology/topology.py) | Stable edge identity; dynamic discovery bounds (E2) | `edge_seed` |
| [development.py](../../src/brainos/kernel/development.py) | Unified `spending()` interface for all developmental mutations | `spending` |
| [valuation.py](../../src/brainos/ecology/valuation.py) | Folded-in economics (pure helpers, no state) | `marginal_gain`, `voi_net`, `GainPerCost`, `ThompsonSunlight` |
| [complement.py](../../src/brainos/ecology/complement.py) | Measurement apparatus: routing/compositional/developmental indices | `complementarity_index`, `compositional_index`, `developmental_index`, `task_affinity`, `lookahead_affinity` |
| [organization.py](../../src/brainos/ecology/organization.py) | Organization of cells, responsibilities (owner/ensemble/context), links, archive, lineage; 31-operation CATALOGUE; transactional budget-matched `trial` (doc 80) | `Organization`, `CATALOGUE` |
| [forest_development.py](../../src/brainos/ecology/forest_development.py) | The general `DevelopmentLoop` over a live `Forest`: mirror cells + responsibilities into an `Organization`, run one measured-pressure window, commit kept changes only through `structure.spawn_cell`/`retire_cell`; window compute metered and charged (ADR 0008) | `ForestDevelopment` |
| [responsibility.py](../../src/brainos/ecology/responsibility.py) | Responsibility routing over any world (`live`, `err`): owners, cheapest-first ownership moves, verification/revert (doc 90) | `ResponsibilityRouter` |
| [operational.py](../../src/brainos/ecology/operational.py) | Per-cell operational record: purpose, objective, action + selector, measured contribution (doc 72) | `record`, `competence_leads`, `contribution_from_competence`, `contribution_from_share` |
| [inheritance.py](../../src/brainos/ecology/inheritance.py) | Critical inheritance: adopt a predecessor's learner, check once, reset to blank on stall; discarded spend stays charged (docs 84/85) | `critical_adopt` |
| [seasons.py](../../src/brainos/ecology/seasons.py) | Seasonal environment: stationary, shifts, recurrences | `Seasons`, `g1`, `g2` |
| [controls.py](../../src/brainos/ecology/controls.py) | 1B-C engineered-complementarity control envs | `Redundant`, `Product`, `Overlap`, `Nonlinear`, `Irrelevant` |

## Additions since the original map (2026-12-03)

Opt-in unless stated; implemented is not live or qualified (STATUS,
doc 129). `capabilities/` holds optional governed capabilities.

Kernel:

| Module | Role | Key symbols |
| --- | --- | --- |
| [governance.py](../../src/brainos/kernel/governance.py) | Governed immediate operations and durable staged jobs: permit, reserve, settle, reconcile unknown outcomes | `governed`, `governed_job`, `reconcile_job` |
| [proposals.py](../../src/brainos/kernel/proposals.py) | Proposal lifecycle and joint reference selector; a proposal never mutates the world (Rev2 07/16) | `Proposal` |
| [recovery.py](../../src/brainos/kernel/recovery.py) | Undo-to-cut recovery: owner payload and Store commit one consistent cut; expenditure kept (doc 124) | recovery cut helpers |
| [evidence.py](../../src/brainos/kernel/evidence.py) | Optional explicit observation timing/configuration metadata; a claim, never an attestation (doc 136 S4) | `observation_metadata`, `normalize_observation` |
| [purposes.py](../../src/brainos/kernel/purposes.py) | Operator-owned versioned purposes as named data contracts; learners get a read view (doc 136 S4, ADR 0015) | purpose versions, `PurposeView` |
| [artifacts.py](../../src/brainos/kernel/artifacts.py) | Typed retained-artifact references; payload validity stays with its owner | artifact references |

Cognition, ecology and app:

| Module | Role | Key symbols |
| --- | --- | --- |
| [goal0_seq.py](../../src/brainos/cognition/goal0_seq.py) | Goal-0 sequential causal loop (docs 37/46/47, 49-50) | `goal0_seq` |
| [inquiry.py](../../src/brainos/cognition/inquiry.py) | Finite pure-observation inquiry value: EVSI net of declared cost, without dispatch (doc 132, S1) | inquiry valuation |
| [viability.py](../../src/brainos/cognition/viability.py) | Exact finite-horizon witness checking and common-policy admission, without dispatch (doc 133, S2) | viability witnesses |
| [modelset.py](../../src/brainos/cognition/modelset.py) | Exact scalar-affine bounded-error model sets (doc 134, S3, ADR 0013) | model-set tracking |
| [competence_adapter.py](../../src/brainos/ecology/competence_adapter.py) | Staged adapter from discovered distinctions to Forest competence; experimental, not live (docs 126/131) | competence adapter |
| [interoception.py](../../src/brainos/ecology/interoception.py) | Viable bands, filtered pressure and shadow prices from internal sensing (Rev2 06) | interoception |
| [population_state.py](../../src/brainos/ecology/population_state.py) | Private snapshots for rollback of Forest-owned population transitions | population snapshots |
| [training_wave.py](../../src/brainos/ecology/training_wave.py) | Bounded private-copy learning waves; the caller owns governance and live state | training waves |
| [continuation.py](../../src/brainos/app/continuation.py) | Opt-in common cuts for declared single-writer compositions (doc 123) | continuation cuts |

Capabilities:

| Module | Role | Key symbols |
| --- | --- | --- |
| [primitives.py](../../src/brainos/capabilities/primitives.py) | Trusted operation registration, allowlists, finite metering, public receipts | `Primitive`, `PrimitiveExecutor` |
| [skills.py](../../src/brainos/capabilities/skills.py) | Versioned executable skills as validated contracts (Rev2 09) | `SkillSpec` |
| [instruments.py](../../src/brainos/capabilities/instruments.py) | Opt-in versioned observation instruments on governed jobs (doc 138-adaptive-instrumentation, S5, ADR 0016) | instruments |
| [semantic.py](../../src/brainos/capabilities/semantic.py) | Governed provider-independent semantic proposals, never execution authority (doc 140, ADR 0017) | semantic proposals |
| [ollama.py](../../src/brainos/capabilities/ollama.py) | Loopback-only Ollama transport for the optional semantic capability; off by default (doc 140) | Ollama transport |

The Directory row above now also covers relationship and coalition
evidence, developmental signals, governed charging and
`OrganizationalRecall` (doc 141, Gate 3, opt-in).

Goal-0 runners `experiments/exp_goal0_seq.py` (engineering seeds) and
`experiments/exp_goal0_science.py` (fresh seeds, frozen protocol) join
the runner table below.

## Experiment runners (thin; each cites its prereg)

Rev3 opt-in execution additions (docs 95/96):

| Module | Role | Key symbols |
| --- | --- | --- |
| [activities.py](../../src/brainos/cognition/activities.py) | Store-backed intentions, attempts, bindings and staged jobs on the existing Scheduler cell registry | `Activities` |
| [governance.py](../../src/brainos/kernel/governance.py) | Immediate operations plus durable staged-job admission, settlement and unknown-outcome reconciliation | `governed`, `governed_job`, `reconcile_job` |
| [runtime.py](../../src/brainos/app/runtime.py) | Activity wiring and owner-checked budget reattachment on restart | `Runtime.open_activities`, `resume_budget_id` |
| [rev3_execution.py](../../demo/rev3_execution.py) | Scripted raw-operation controls; serial/interleaved and observer variants | `run_case` |

These additions do not migrate the live Observatory or replace frozen
Forest/Organization experimental policies. Periodic `Scheduler.step` retains
its behavior; new bounded jobs use the same instance's `step_jobs`.

| Runner | Protocol | Output |
| --- | --- | --- |
| [exp1a.py](../../src/brainos/experiments/exp1a.py) | Doc 04 (1A) | `results/forest-1a/` |
| [exp1b.py](../../src/brainos/experiments/exp1b.py) | Doc 06 (1B) | `results/forest-1b/` |
| [exp1br.py](../../src/brainos/experiments/exp1br.py) | Doc 08 (1B-R) | `results/forest-1br/` |
| [exp1bc.py](../../src/brainos/experiments/exp1bc.py) | Doc 11 (1B-C) | `results/forest-1bc/` |
| [exp1e.py](../../src/brainos/experiments/exp1e.py) | Doc 16 (E3) | `results/forest-1e3/` |
| [exp1f.py](../../src/brainos/experiments/exp1f.py) | Doc 18 (E4) | `results/forest-1f/` |
| [goal0.py](../../src/brainos/experiments/goal0.py) | Docs 37+46+47 (Goal-0) | Episode causes, G0/G1/G2/D1/Random arms, calibration artifact |
| [exp_goal0.py](../../src/brainos/experiments/exp_goal0.py) | Docs 37+46+47 | `results/goal0/` (generated, gitignored) |

Runners must refuse QUAL seeds for training. That refusal is part
of the protocol, not a courtesy — do not weaken it.

## Demo (experiment code, NOT the package)

`src/` is untouched by Intent-0/Goal-0 demo work by design.

| File | Role |
| --- | --- |
| [demo/intent0_env.py](../../demo/intent0_env.py) | Deterministic service-demand environment; sha256-seeded streams |
| [demo/intent0.py](../../demo/intent0.py) | Intent-0 closed loop: arms A–E, permit/budget-gated actions |
| [demo/intent01.py](../../demo/intent01.py) | Intent-0.1 attribution: `--mode frontier\|ablation\|diagnose` |
| [demo/observatory_server.py](../../demo/observatory_server.py) | Live observatory server (stdlib only): config, `Engine` core (run lifecycle, stepping, controls), HTTP handler, main loop (~900 lines) |
| [demo/observatory/](../../demo/observatory/) | `Engine` mixins: `development` (measured development, default: src `ForestDevelopment` with campaign data and router owners), `discovery` (live doc 99 concept learner on the Estate, governed "units" budget, bounded memory), `devops` (legacy development arm: governed structural ops, consolidation, created-child training; also tasks), `intent` (live intent loop), `readouts` (snapshot, science, journal tail, cell detail), `persistence` (checkpoints, quarantine, replay), `_shared` (imports + helpers) |
| [demo/operational.py](../../demo/operational.py) | Observatory wording for the per-cell operational record: env purposes, cyber objective phrasing, status descriptions (doc 72) |
| [demo/web/](../../demo/web/) | Observatory front end: `index.html`, `observatory.css`, `js/` (one file per concern; views grouped Purpose / Organization / Evidence) |
| [demo/visualizer.py](../../demo/visualizer.py) | Tiny forest visualizer (throwaway) |
| [demo/_provenance.py](../../demo/_provenance.py) | Asserts runners import this repo's `src`, not an installed copy |
| [demo/probe_budget.py](../../demo/probe_budget.py) | Probe-budget utility |

## Dependency direction

```text
demo/*  ──►  src/brainos (via _provenance check)
runners ──►  forest ──► nets, edges, gating, lifecycle, valuation
forest  ──►  runtime ──► store, authority, resources, scheduler
everything ──► contracts
```

No reverse arrows. If a change needs one, it is an architecture
decision: record it in [03 Alternatives](03-alternatives.md) first.

## Where to add things

- New mechanism → ecology module + experimental flag + prereg doc.
- New environment → `controls.py`-style class with analytic bounds.
- New metric → `complement.py` with a synthetic positive/negative
  control pair (see doc 11 §A) before any forest claim uses it.
- New runner → `exp*.py` citing its frozen protocol in the docstring.
