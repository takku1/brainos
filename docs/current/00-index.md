# BrainOS Documentation Index

Read [01 Current architecture](01-architecture.md) for the implemented
design. [STATUS](../STATUS.md) is the single source of truth for project
state. [107 Architectural study](107-brainos3-architectural-audit.md)
and [109 proposed unified design](109-brainos3-unified-architecture.md)
describe the accepted working direction, not a deployed replacement.
[116 M0/M1 execution](116-m0-m1-contract-repairs.md) records baseline
preservation and contract repairs; later gates remain conditional.
[121 Phase execution](121-migration-phase-execution.md) records opt-in
M2/M3 mechanics, the M4 engineering pilot and remaining gates through M8.

## Current integration and research references

P0 engineering: [97 Cross-system correctness and liveness audit](97-cross-system-correctness-audit.md)
records confirmed defects, fixes, stateful tests and the remaining continuation blocker.

New experimental direction: [93 Endogenous Epistemic Development](93-endogenous-epistemic-development.md)
defines the separate discovery environment and the generic source acquisition contracts.

Proposed next framework: [99 Discovery, competence and mentored functional fission](99-discovery-competence-mentored-fission.md)
(gates D0–D6; proposed, not validated). Integration status: [98 Source-first, then demo integration audit](98-src-demo-integration-audit.md).

Communication: the [archived Rev2 proposal](../archive/2026-12-02-architecture-reconciliation/root-inputs/BrainOS_Adaptive_Cognitive_Communication_Rev2.html) is audited in
[101 G0 audit, source review and slice contract](101-communication-rev2-audit-and-review.md); the
minimal slice and its gates G1–G4 are in [102 Evidence](102-evidence-communication-slice-g1-g4.md); freshness, the learned
whom-to-ask directory (G5) and live research-delivery wiring (G6) are in [103 Evidence](103-evidence-communication-freshness-directory-live.md). The latent
(representational) channel: [104 Plato's Key source notes](104-platos-key-source-notes.md) and
[105 application, `ecology/latent.py` and engineering fixture](105-platos-key-application.md).
[106 final engineering report](106-platos-key-final-report.md) consolidates
findings, exact reproductions, the measured refactor and open gates.

## How to read this tree

| If you want | Read |
| --- | --- |
| Current state, next step | [STATUS](../STATUS.md) |
| Implemented system design | [01 Current architecture](01-architecture.md) |
| Proposed next design and migration | [109](109-brainos3-unified-architecture.md), [111](111-brainos3-migration-plan.md) |
| Research findings and architectural consequences | [108](108-brainos3-research-traceability.md) |
| Historical architecture and rejected alternatives | [Architecture archive](../archive/2026-12-02-architecture-reconciliation/README.md) |
| Every experiment, in order | Tracks A–E below |
| Code layout | [40 Module map](40-module-map.md) |
| Evidence files on disk | [41 Results catalog](41-results-catalog.md) |
| Run the live demo | [42 Demo & observatory guide](42-demo-observatory-guide.md) |
| Terms, seeds, verdict words | [43 Glossary & conventions](43-glossary-conventions.md) |
| Contribute / add an experiment | [44 Developer guide](44-developer-guide.md) |
| Open questions & literature | [45 Research frontier](45-research-frontier.md), [38 Relational track](38-relational-learning-track.md) |

## Architectural reconciliation study

| Doc | Deliverable | Status |
| --- | --- | --- |
| [107](107-brainos3-architectural-audit.md) | Current-state audit and confirmed contract findings | Study; source baseline 9921573 |
| [108](108-brainos3-research-traceability.md) | Research-to-architecture traceability | Recorded evidence and corrections |
| [109](109-brainos3-unified-architecture.md) | Unified architecture and ontology | Accepted working direction; integration conditional |
| [110](110-brainos3-ownership-and-dependencies.md) | Complete source ownership/dependency map | Current owners and proposed deltas |
| [111](111-brainos3-migration-plan.md) | Staged migration preserving validated behavior | Executing bounded packages; later gates retained |
| [112](112-brainos3-mechanism-disposition.md) | Retain/consolidate/isolate/remove recommendations | No implementation deletion approved |
| [113](113-brainos3-lifetime-benchmark.md) | Lifetime benchmark specification | Draft; not frozen or executed |
| [114](114-brainos3-decision-criteria.md) | Consolidation acceptance and stop criteria | Proposed |
| [116](116-m0-m1-contract-repairs.md) | Baseline preservation and A03/A04 repairs | M0/M1 authorized; isolated execution evidence |
| [121](121-migration-phase-execution.md) | Recovery, compatibility, cognitive pilot and phase gates | Opt-in mechanics; raw superiority not demonstrated |
| [123](123-engine-foundation-refactor.md) | Engine state ownership, continuation owners and cost | Engineering; parity-preserving |
| [124](124-arbitrary-interruption-recovery.md) | Crash recovery: in-store cut plus undo-to-cut log | 57/57 crash drills pass; lost work bounded by cut interval |
| [126](126-discovery-to-competence.md) | Discovery-to-competence adapter, preregistered vs raw | Beats raw on unseen keys, narrowly vs strongest; equal on known keys; off by default |
| [127](127-doc122-implementation-plan.md) | Doc 122 implementation plan: slices S0-S9, conflicts, owner questions | Plan only; S0-S3 foundation-independent |

The remaining track tables are the historical research catalog. They
preserve evidence and protocol IDs, not competing current architectures.

## Rules that govern all docs

- **Frozen means frozen.** Preregistrations (04, 06, 08, 11, 16, 18,
  21, 22, 37, 68, 74, 78, 84) are never edited after freezing; corrections go in a
  new numbered doc that cites them.
- **Implemented ≠ certified.** A mechanism exists in code long before
  evidence supports it. See the status key in
  [12 Implementation matrix](12-implementation-matrix.md).
- **QUAL seeds stay sealed** (903/904 forest; 9001/9002, 9011/9012
  intent; 9021/9022 Goal-0). MEASURE seeds are for analysis only.
- Numbering is chronological, not topical. Frozen files are never
  renamed; gaps are explained here. New docs take the next free
  number (check this index first — two tracks once collided, see
  Track F).

## Track A — Forest ecology (slices 1A–1B-C)

| Doc | Kind | One-line verdict |
| --- | --- | --- |
| [01](01-architecture.md) | Current design | Implemented owners, execution paths, resource/evidence contracts and limits |
| [02](02-slices.md) | Historical plan pointer | Earlier slice plan archived; proposed migration is doc 111 |
| [03](03-alternatives.md) | Historical alternatives pointer | Original rejected approaches preserved in architecture archive |
| [04](04-prereg.md) | Prereg (frozen) | Slice-1A: 8 micronets, arms A/C/F0 |
| [05](05-evidence-1a.md) | Evidence | H1–H5 supported; monolith forgets (1.39×), F0 does not |
| [06](06-prereg-1b.md) | Prereg (frozen) | Learned edges: does consultation help? |
| [07](07-evidence-1b.md) | Evidence | Refuted for output-mixing; gate too permissive |
| [08](08-prereg-1br.md) | Prereg (frozen) | 1B-R: evaluation & governance repair (8 fixes) |
| [09](09-evidence-1br.md) | Evidence | 1B claims survive on honest deploy metric; edges still ≈0 |
| [10](10-structural-plasticity-proposal.md) | Proposal | Learn what/how/with whom/when to compute; proposal only |
| [11](11-prereg-1bc.md) | Prereg (frozen) | 1B-C: conditions for complementarity (5 control envs) |
| [12](12-implementation-matrix.md) | Living matrix | E0–E9, X1–X7 milestones and research findings |
| [13](13-evidence-1bc.md) | Evidence | All 5 envs FAIL four-gate rule; diversity is imposed, not discovered |
| [14](14-evolutionary-development-synthesis.md) | Research | DeepMind mechanisms mapped to BrainOS joints |
| [15](15-dynamic-churn-note.md) | Note | Gate retires product edges, retains overlap — not uniformly harsh |

## Track B — Composition & teaching (E3/E4)

| Doc | Kind | One-line verdict |
| --- | --- | --- |
| [16](16-prereg-e3.md) | Prereg (frozen) | Bilinear composition J(x,m) vs additive consult |
| [17](17-evidence-e3.md) | Evidence | Mechanism unit-verified; all 4 gates FAIL under full views |
| [18](18-prereg-e4.md) | Prereg (frozen) | Peer teaching by distillation, matched control |
| [19](19-evidence-e4.md) | Evidence | Conditional pass: 14/20 taught under asymmetry, 0 under symmetry |

## Track C — Intent & minimal origin

| Doc | Kind | One-line verdict |
| --- | --- | --- |
| [20](20-intent-0-proposal.md) | Proposal | Goal-to-action loop, no LLM bolt-on |
| [21](21-prereg-intent0.md) | Prereg (frozen) | Availability ≥0.99 under demand shifts; arms A–E |
| [22](22-prereg-intent01.md) | Prereg (frozen) | Intent-0.1: is development intent-directed? |
| [23](23-minimal-origin-hypothesis.md) | Hypothesis | Start from one competent cell; additions must earn their keep |
| [24](24-minimal-origin-design.md) | Design | Freedom ladder M0→M1+; unfrozen |
| [25](25-minimal-origin-cold-start.md) | Review | Probe vs deploy gates; UNKNOWN is a state |
| [26](26-minimal-origin-v3.md) | Design v3 | Admissibility first; merit never invented at E0 |
| [27](27-prereg-m1-candidate.md) | Prereg candidate | When is updating worth its cost? (M0/M1 arms) |
| [28](28-analytical-foundations.md) | Derivations | Break-even p<0.667; coverage & Pareto results |
| [29](29-correctness-objective-pass.md) | Pressure test | Availability-only objective is degenerate (max-alloc = 0.997–1.0) |
| [30](30-m1-execution.md) | Engineering | Op-count audit; decision machinery priced honestly |
| [37](37-goal-zero-protocol.md) | **Protocol (frozen v1)** | Goal-0 v1: G0–G2 arms, 48 episodes, seeds 9021/9022 |
| [46](46-goal-zero-amendment-v1.1.md) | **Amendment (frozen v1.1)** | Restores G2>G1+D1 pass bar; arms/mappings/ceilings/scoring specified; n=64 paired |
| [47](47-goal-zero-amendment-v1.2.md) | **Amendment (frozen v1.2)** | Power on primary denominator (n=80/60); matched-opportunity vs spend; W=2500 conversion; D1 descriptive only; task improvement required |
| [48](48-evidence-goal0.md) | Evidence (exploratory, withdrawn — doc 49) | Retrospective classifier only; not protocol-compliant |
| [49](49-goal0-source-audit-correction.md) | Correction | Withdraws doc-48 verdicts; faithful sequential replacement specified |
| [50](50-goal0-traceability.md) | Traceability | goal0_seq ↔ docs 37+46+47, 10 points; science disabled |
| [52](52-unified-core-roadmap.md) | **Roadmap (living)** | Baseline, Gate A–H plan, dependency map, cyber→core mapping |
| [53](53-gate-a-audit.md) | Gate A audit (conditional pass) | Kernel sound; demo division/prune gaps gated; roadmap corrections |
| [54](54-gate-a-closure-certification.md) | Gate A closure + Goal-0 certification | fail_cost, fund, structure.py, episode permit, Table A, persistence; science blocked |
| [55](55-goal0-readiness-manifest.md) | Readiness + freeze manifest | Comparator certified, fidelity checklist, fresh seeds 200–279, calibration hashes |
| [56](56-evidence-goal0-science.md) | Scientific evidence (fresh) | Formation PASS, developmental success NOT passed → formation-only |
| [57](57-package-organization.md) | Refactor record | Flat src → kernel/ecology/cognition/app/experiments + flat-name alias finder |

> Intent-0/0.1 headline evidence lives in [STATUS](../STATUS.md) and
> [41 Results catalog](41-results-catalog.md): monolith C wins at
> ~88k flops (~0.87 held-out); developmental E needs 4M+ for 0.80–0.84.

## Track D — Motivation, synthesis & open research

| Doc | Kind | One-line verdict |
| --- | --- | --- |
| [31](31-demand-driven-synthesis.md) | Research | Impasse-driven development; three-space model (hypothesis) |
| [32](32-hierarchical-motivation.md) | Hypothesis | Purpose→strategy→goals→tasks; replaceability principle |
| [33](33-motivation-hierarchy-extension.md) | Research | Seven functions mapped; goal formation is the largest gap |
| [34](34-unified-synthesis.md) | Synthesis | Consolidated direction from docs 20–33 |
| [35](35-goal-zero-design.md) | Design candidate | Endogenous goal formation, G0–G4 ladder |
| [36](36-goal-zero-pressure-test.md) | Review | Explanation format; conditionally ready to freeze |
| [38](38-relational-learning-track.md) | Research (open) | Information economics of cooperation; textbook glossary |
| [45](45-research-frontier.md) | Research map | External literature vs BrainOS gaps, ranked follow-ups |

## Track F — Application ecosystem & developmental regulation

The cyber demo is the first application ecosystem, not core
architecture. Docs 61–66 were numbered 50/52/54–57 while this track
ran in parallel with Track C; they were renumbered on 2026-12-01 to
end the collisions (each file's title keeps its old number).

| Doc | Kind | One-line verdict |
| --- | --- | --- |
| [51](51-cyber-economics-investigation.md) | Investigation | Preserve live run, fix instrumentation only; populations cost ~3.9× FLOPs for worse outcomes |
| [61](61-cyber-ecosystem-demo.md) | Design (was 50) | Demo becomes a developmental SOC on the framework; `src/` stays scenario-free |
| [62](62-developmental-regulation-milestone.md) | Design (was 52) | Goal/intent terminology; developmental controller + common valuation contract |
| [63](63-core-audit-additions.md) | Audit (was 54) | Core audited vs docs 52/53/62; missing generalized pieces added, demo moved onto core |
| [64](64-stem-cell-differentiation.md) | Synthesis (was 55) | Resource-constrained demand-driven differentiation as the central hypothesis |
| [65](65-differentiation-fixture-results.md) | Evidence (was 56) | Bounded negative: population/curriculum/asymmetry give no gain over solo on cyber campaigns |
| [66](66-separability-fixture-results.md) | Evidence (was 57) | Specialization can pay (SUPPORTED); "only separable+scarce" (REFUTED) |
| [58](58-operational-intent-autonomous-niches.md) | Design | Purpose > objective > intent > activity; autonomous niche selection |
| [59](59-consolidation-hypothesis.md) | Implemented trial | Governed consolidation: absorption/fusion/factorization/rejection by held-out evidence |
| [60](60-coordinated-development-results.md) | Evidence | Coordination SUPPORTED: credible commitments match assigned/oracle; herding 22/24 → 0 |
| [67](67-endogenous-fission-results.md) | Evidence | Endogenous fission SUPPORTED: cell divides on its own measured interference only where it pays; gate rejects 10/10 false alarms |
| [68](68-prereg-cumulative-development.md) | Prereg (frozen) | Cumulative development: ratchet vs Rogers' paradox; arms R/W/T/V/Rnd, seeds 720–727 |
| [69](69-evidence-cumulative-development.md) | Evidence | Ratchet SUPPORTED on cost (0.20×, 24/24); Rogers' paradox REFUTED here; critical parallel probe mispriced |
| [70](70-epistemic-development.md) | Implemented + evidence | Research as a service (core `cognition/epistemic`): retention 13k vs 90k spend at equal error; change detection rescues stale intel; VOI gate untested here |
| [71](71-integration-research-plan.md) | **Plan (living)** | Next phase: runtime convergence + developmental selector (A), recurrence/memory/attention (B), epistemic corrections + independent research (C), compositional representation (D), Integration-0 |
| [72](72-operational-record.md) | Engineering | Per-cell operational record in core + observatory: objective always shown, contribution measured or explicitly not; "intent link: UNKNOWN" retired |
| [73](73-emergent-organization-cyber.md) | Design | Cyber-1: define the physics, not the profession; human taxonomy is a reference and baseline, never a reward; three observatory graphs |
| [74](74-prereg-cyber1a-emergence.md) | Prereg (frozen) | Cyber-1a emergence: MONO/MONO-L/HUMAN/RANDOM/LATENT/DEV, seeds 800–807 |
| [75](75-evidence-cyber1a-emergence.md) | Evidence | Emergent organization SUPPORTED: from one cell, AMI 0.67 vs latent mechanisms, −41% error vs monolith (8/8); ties the human-assigned map at 1.46× compute |
| [76](76-live-run-review.md) | Review | Live cyber run: messages 48.5% vs training 7.4% of compute, budget exhausted, hard campaigns flat, near-clones; comm cap + HEALTH tab + tab audit |
| [77](77-disagreement-regulation.md) | Implemented (core) | Disagreement as developmental pressure: six measured diagnoses, cheapest-first responses, growth only if G>0 + persistent + affordable; first piece of doc 71 A1 |
| [78](78-prereg-collective-hallucination.md) | Prereg (frozen) | Collective hallucination: majority vote vs earned per-context reliability vs independence; 5 scenarios, seeds 740–747 |
| [79](79-evidence-collective-hallucination.md) | Evidence | 8 agreeing nodes = 1.8 witnesses; weighted pool fixes majority (0.19→0.76) and finds the correct minority; consensus self-training collapses 6/8 seeds |
| [80](80-developmental-operations.md) | Implemented (core) + demo | Every way cells change: 31-operation catalogue (27 built) with pressure, effect, acceptance, reversal, analogs; measured pressures → cheapest operations → budget-matched trials |
| [81](81-rev3-rearchitecture-spec.md) | Historical plan pointer | Rev2-derived build plan archived; current architecture is doc 01 |
| [82](82-rev3-proposal-skill-contracts.md) | Historical contract pointer | Original proposal/skill plan archived; current code contracts and A04 audit linked |
| [83](83-prereg-development1.md) | Prereg (frozen) | Development-1: MONO, LATENT, FISSION, LOOP, RANDOM-OP on Cyber-1a, seeds 860–867 |
| [84](84-prereg-critical-inheritance.md) | Prereg (frozen) | Critical inheritance: Rogers' paradox under frozen inheritance; sequential copy-check-reset; seeds 760–767 |
| [85](85-evidence-critical-inheritance.md) | Evidence | Paradox appears without plasticity (8/8, 1.3×); check catches broken copies 8/8 but not capped ones (2.5×); cost 2.0× |
| [86](86-evidence-development1.md) | Evidence | General loop SUPPORTED: −26% error vs monolith (8/8), beats random proposals (6/8), AMI 0.33 vs 0.02; full catalogue = fission here; stalls on 2/8 seeds |

## Track G — Adaptive spiral recurrent primitive (PyTorch, optional)

Separate research line: is a learned norm-preserving rotation plus radial and
excitation feedback a useful recurrent primitive? Primitive in `src/spiral/`, benchmark app in `demo/spiral_bench/`
(optional `spiral` extra; the kernel never imports it). Origin scripts:
`tests/*model_test.py`, `tests/learned_primitive_test.py` (reference oracle).

[Spiral continuation and one-hop gate](89-spiral-continuation.md): exhausted
small-table split fixed; dedicated GRU lookup and retention gates pass.
Run instructions: [benchmark README](../../demo/spiral_bench/README.md).

| Doc | Kind | One-line verdict |
| --- | --- | --- |
| [87](87-prereg-development2.md) | Prereg (frozen) | Development-2: sequential acceptance, homogeneous negative control, consolidation; compute-matched baselines; seeds 880–887 |
| [88](88-spiral-primitive-design.md) | Design + plan | Guarantees C1–C6/D1–D6 proved and tested; U1 (gradients), U2 (absorbing zero), U8 (bf16 ρ) open or handled |
| [89](89-evidence-development2.md) | Evidence | Organization pays at equal compute (8/8, 0.229 vs 0.355); no harm in homogeneous world (7/8); sequential acceptance NOT adopted (worse); consolidation NOT supported (2/8); doc 86 confound measured |
| [90](90-responsibility-routing.md) | Implemented (core + live) | Responsibility routing: owners train on their campaign; cheapest-first moves (adopt, reassign, bud-style dedicate, governed grow) verified and reverted |
| [91](91-contextual-developmental-memory.md) | Implemented (core + live) | Contextual developmental memory: latent unit traces, soft context-bound failure penalties with re-tests, value-based eviction; research basis |

## Track E — Engineering references (new, living)

| Doc | Kind |
| --- | --- |
| [40 Module map](40-module-map.md) | Every `src/brainos` module: role, key symbols, tests |
| [41 Results catalog](41-results-catalog.md) | Every `results/` artifact → doc, verdict, reuse rules |
| [42 Demo & observatory guide](42-demo-observatory-guide.md) | Run, read, and not corrupt the live demo |
| [43 Glossary & conventions](43-glossary-conventions.md) | Terms, seed discipline, cost model, verdict states |
| [44 Developer guide](44-developer-guide.md) | Setup, test, prereg workflow, doc lifecycle |

## Rev3 execution consolidation

| Doc | Kind | Scope |
| --- | --- | --- |
| [95](95-rev3-execution-consolidation.md) | Design + engineering contracts | Intention/activity/binding/job execution through existing Runtime and Scheduler |
| [96](96-rev3-primary-research-gap-review.md) | Primary research review | Verified source claims, implementation implications and unresolved gaps |
| [97](97-cross-system-correctness-audit.md) | Engineering audit | Temporal correctness, lifecycle consistency, liveness and observer purity |
| [98](98-src-demo-integration-audit.md) | Engineering audit | Which `src` mechanisms are live in the demo; framework adapters |
| [99](99-discovery-competence-mentored-fission.md) | Proposed framework | Discovery, competence graduation and mentored functional fission; gates D0–D6 |
| [100](100-evidence-doc99-d0-d1.md) | Evidence | D0 passed; D1 induced concepts beat coarse 19/20 on fresh seeds, ARI 0.69 (partial recovery); no D1 pass claimed |
| [104](104-platos-key-source-notes.md) | Source notes | Hazy Research "Plato's Key" (2026-11-25), paraphrased section by section |
| [105](105-platos-key-application.md) | Design + engineering fixture | Closed-form latent key exchange between cells; gates K0–K6; not evidence |
| [106](106-platos-key-final-report.md) | Final engineering report | All Plato's Key findings, limitations, reproducibility, SVD optimization and open research gates |

The [current architecture](01-architecture.md) describes implementation.
The original Rev3 HTML input and Rev2-derived doc 81 plan are preserved
in the [architecture archive](../archive/2026-12-02-architecture-reconciliation/README.md).
Accepted ADRs remain in force; the activity execution slice does not
itself migrate Forest learning.

## Open-world inquiry research

Start with [122 Developmental control and inquiry](122-developmental-control-and-inquiry.md),
the consolidated mathematical/research reference. The former 118, 119 and
discoverymath drafts are archived with navigation stubs at their old paths.
The evidence reports below are retained separately from the theory.

- [121 Integrated epistemic transfer pilot](121-integrated-epistemic-transfer.md):
  real SQL observations, captured online documentation, paid qualification and retention controls.

- [120 AEOD standalone engineering check](120-aeod-standalone-engineering-check.md):
  executable checks of discoverymath revision 2, output interpretation and remaining gaps.

- [117 Live cyber breadth assessment](117-live-cyber-breadth-assessment.md)
- [118 Research drivers and discovery starting points](118-research-drivers-and-discovery-start.md)
- [119 Integrated developmental inquiry](119-integrated-developmental-inquiry-research.md):
  philosophy, psychology, game theory and AI; mixed evidence and multi-node workflows.

## Archive policy and implementation follow-up

Current implementation follow-up:
[115 Procedural specialization and bounded concurrent learning](115-procedural-specialization-and-concurrency.md)
and [ADR 0010](../adr/0010-procedural-cyber-and-training-waves.md).

Superseded docs move to `docs/archive/YYYY-MM-DD-<reason>/` and
STATUS is updated in the same change. Superseded architecture inputs
and plans are archived under `2026-12-02-architecture-reconciliation`;
short current-path entry files preserve existing citations. Frozen
protocols, scientific evidence and accepted ADRs are unchanged. Historical
research links do not make an old architecture the current design.
