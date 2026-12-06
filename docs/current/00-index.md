# BrainOS Documentation Index

Reconciled to main `c548931`, 2026-12-03. This index inventories each current
Markdown file exactly once. The normative target is docs/ARCHITECTURE.md and
current state is in docs/STATUS.md (one level above this directory); implementation status is reconciled in document 129,
and the active correctness/integration task board is document 128.

Start with 01 for implemented architecture, 109-114 for the accepted working
direction and gates, and 122 for proposed mathematics. Documents 123/124/126
record work now merged into main; merged does not mean live or qualified.
Document 127 remains the staged plan; S0-S5 have bounded engineering evidence
under 128 and S6 onward remains gated.

## Numbering and evidence rules

Both 138 files, both 136 files, both 121 files and both 89 files are distinct reports with shared numerical
prefixes. Use their full filenames/titles rather than an ambiguous number.
No frozen evidence is renumbered. Owner design specifications (HTML) are in
docs/specs, listed in its README.

Historical protocols, evidence, design studies, living references and archive
navigation stubs coexist here. Their titles do not confer implementation or
qualification status. Preserve protocol/evidence contents and follow their
own reproducibility requirements. Source and declared controls govern claims.

## Complete current-document inventory

| Document | Title |
| --- | --- |
| [00-index.md](00-index.md) | BrainOS Documentation Index |
| [01-architecture.md](01-architecture.md) | Current BrainOS architecture |
| [02-slices.md](02-slices.md) | Current plan and historical experiment slices |
| [03-alternatives.md](03-alternatives.md) | Current decisions and historical alternatives |
| [04-prereg.md](04-prereg.md) | Slice-1a Preregistration: the first forest |
| [05-evidence-1a.md](05-evidence-1a.md) | Slice-1a Evidence Report (first checkpoint) |
| [06-prereg-1b.md](06-prereg-1b.md) | Slice-1b Preregistration: Learned Interoperability |
| [07-evidence-1b.md](07-evidence-1b.md) | Slice-1b Evidence: Learned Interoperability (developmental only) |
| [08-prereg-1br.md](08-prereg-1br.md) | Slice 1B-R Preregistration: Evaluation & Governance Repair |
| [09-evidence-1br.md](09-evidence-1br.md) | Slice 1B-R Evidence: Validity & Governance Repair (developmental) |
| [10-structural-plasticity-proposal.md](10-structural-plasticity-proposal.md) | Structural Plasticity & Computational Morphogenesis — Proposal |
| [11-prereg-1bc.md](11-prereg-1bc.md) | Slice 1B-C Preregistration: Conditions for Complementarity |
| [12-implementation-matrix.md](12-implementation-matrix.md) | Implementation Matrix (living) |
| [13-evidence-1bc.md](13-evidence-1bc.md) | Slice 1B-C Evidence: Conditions for Complementarity (developmental) |
| [14-evolutionary-development-synthesis.md](14-evolutionary-development-synthesis.md) | Evolutionary Development — DeepMind Synthesis (source-grounded) |
| [15-dynamic-churn-note.md](15-dynamic-churn-note.md) | Dynamic Churn Note: verdict reasons, not just verdict counts |
| [16-prereg-e3.md](16-prereg-e3.md) | Slice E3 Preregistration: Learned Composition |
| [17-evidence-e3.md](17-evidence-e3.md) | Slice E3 Evidence: Learned Composition (developmental) |
| [18-prereg-e4.md](18-prereg-e4.md) | Slice E4 Preregistration: Peer Teaching by Distillation |
| [19-evidence-e4.md](19-evidence-e4.md) | Slice E4 Evidence: Peer Teaching by Distillation |
| [20-intent-0-proposal.md](20-intent-0-proposal.md) | Intent-0: goal-to-action loop (proposal) |
| [21-prereg-intent0.md](21-prereg-intent0.md) | Intent-0 preregistration (frozen) |
| [22-prereg-intent01.md](22-prereg-intent01.md) | Intent-0.1 preregistration (frozen): developmental attribution |
| [23-minimal-origin-hypothesis.md](23-minimal-origin-hypothesis.md) | Minimal-origin development (hypothesis, for review — NOT approved) |
| [24-minimal-origin-design.md](24-minimal-origin-design.md) | Minimal-origin experimental specification (DESIGN — not frozen) |
| [25-minimal-origin-cold-start.md](25-minimal-origin-cold-start.md) | Cold-start pressure test (design review v2 — not frozen) |
| [26-minimal-origin-v3.md](26-minimal-origin-v3.md) | Minimal-origin design v3 (pressure-test response — not frozen) |
| [27-prereg-m1-candidate.md](27-prereg-m1-candidate.md) | M1 preregistration CANDIDATE (for review — not frozen) |
| [28-analytical-foundations.md](28-analytical-foundations.md) | Analytical foundations for M1 (doc 28 — derivation round) |
| [29-correctness-objective-pass.md](29-correctness-objective-pass.md) | Correctness and objective-adequacy pass (doc 29) |
| [30-m1-execution.md](30-m1-execution.md) | M1 engineering closure: measurements, bounds, boundary (doc 30) |
| [31-demand-driven-synthesis.md](31-demand-driven-synthesis.md) | Demand-driven cognitive development: research synthesis |
| [32-hierarchical-motivation.md](32-hierarchical-motivation.md) | Hierarchical Motivational Development (working hypothesis) |
| [33-motivation-hierarchy-extension.md](33-motivation-hierarchy-extension.md) | Motivational hierarchies and endogenous goals: extension to doc 31 |
| [34-unified-synthesis.md](34-unified-synthesis.md) | Unified developmental intelligence: consolidated synthesis |
| [35-goal-zero-design.md](35-goal-zero-design.md) | Goal-0: endogenous goal formation (design + preregistration candidate) |
| [36-goal-zero-pressure-test.md](36-goal-zero-pressure-test.md) | Goal-0 pressure test: representation, scoring, identifiability |
| [37-goal-zero-protocol.md](37-goal-zero-protocol.md) | Goal-0 frozen protocol v1 |
| [38-relational-learning-track.md](38-relational-learning-track.md) | Relational Learning Track: Information Economics and Emergent Cooperation (Research Only) |
| [40-module-map.md](40-module-map.md) | Module Map — src/brainos and demo/ |
| [41-results-catalog.md](41-results-catalog.md) | Results Catalog — every artifact in results/ |
| [42-demo-observatory-guide.md](42-demo-observatory-guide.md) | Demo & Observatory Guide |
| [43-glossary-conventions.md](43-glossary-conventions.md) | Glossary & Conventions |
| [44-developer-guide.md](44-developer-guide.md) | Developer Guide |
| [45-research-frontier.md](45-research-frontier.md) | Research Frontier — literature vs BrainOS gaps |
| [46-goal-zero-amendment-v1.1.md](46-goal-zero-amendment-v1.1.md) | Goal-0 Protocol Amendment v1.1 (versioned, re-frozen) |
| [47-goal-zero-amendment-v1.2.md](47-goal-zero-amendment-v1.2.md) | Goal-0 Protocol Amendment v1.2 (narrow, re-frozen) |
| [48-evidence-goal0.md](48-evidence-goal0.md) | Goal-0 Evidence (first run, v1.1+v1.2) |
| [49-goal0-source-audit-correction.md](49-goal0-source-audit-correction.md) | Goal-0 Source-Audit Correction (doc 49) |
| [50-goal0-traceability.md](50-goal0-traceability.md) | Goal-0 Implementation-to-Protocol Traceability (doc 50) |
| [51-cyber-economics-investigation.md](51-cyber-economics-investigation.md) | Cyber Economics Investigation (doc 51) |
| [52-unified-core-roadmap.md](52-unified-core-roadmap.md) | BrainOS Unified Core Development & Integration Roadmap |
| [53-gate-a-audit.md](53-gate-a-audit.md) | Gate A: Trusted Foundation Audit (authorized, bounded) |
| [54-gate-a-closure-certification.md](54-gate-a-closure-certification.md) | Gate A Closure & Goal-0 Certification (Tracks A+B+C) |
| [55-goal0-readiness-manifest.md](55-goal0-readiness-manifest.md) | Goal-0 Scientific Readiness & Freeze Manifest (Track 1) |
| [56-evidence-goal0-science.md](56-evidence-goal0-science.md) | Goal-0 Scientific Evidence (fresh streams 200–279, frozen manifest doc 55) |
| [57-package-organization.md](57-package-organization.md) | Package Organization (refactor record) |
| [58-operational-intent-autonomous-niches.md](58-operational-intent-autonomous-niches.md) | Operational Intent & Autonomous Niches (doc 58) |
| [59-consolidation-hypothesis.md](59-consolidation-hypothesis.md) | Developmental Consolidation Hypothesis (doc 59) |
| [60-coordinated-development-results.md](60-coordinated-development-results.md) | Coordinated Development Results (doc 60) |
| [61-cyber-ecosystem-demo.md](61-cyber-ecosystem-demo.md) | Cyber Ecosystem Demo (doc 61; was 50) |
| [62-developmental-regulation-milestone.md](62-developmental-regulation-milestone.md) | Developmental Regulation — First Integrated Core Milestone (doc 62; was 52) |
| [63-core-audit-additions.md](63-core-audit-additions.md) | Core Audit Additions (doc 63; was 54) |
| [64-stem-cell-differentiation.md](64-stem-cell-differentiation.md) | Stem-Cell Differentiation: Audit, Synthesis, Integration (doc 64; was 55) |
| [65-differentiation-fixture-results.md](65-differentiation-fixture-results.md) | Differentiation Fixture Results (doc 65; was 56) |
| [66-separability-fixture-results.md](66-separability-fixture-results.md) | Separability Fixture Results (doc 66; was 57) |
| [67-endogenous-fission-results.md](67-endogenous-fission-results.md) | Endogenous Functional Fission Results (doc 67) |
| [68-prereg-cumulative-development.md](68-prereg-cumulative-development.md) | Prereg: Cumulative Development (doc 68) |
| [69-evidence-cumulative-development.md](69-evidence-cumulative-development.md) | Evidence: Cumulative Development (doc 69) |
| [70-epistemic-development.md](70-epistemic-development.md) | Demand-Driven Epistemic Development (doc 70) |
| [71-integration-research-plan.md](71-integration-research-plan.md) | Integration and Research Plan: Next Developmental Phase (doc 71) |
| [72-operational-record.md](72-operational-record.md) | Per-Cell Operational Record (doc 72) |
| [73-emergent-organization-cyber.md](73-emergent-organization-cyber.md) | Emergent Organization in the Cyber Ecosystem (doc 73) |
| [74-prereg-cyber1a-emergence.md](74-prereg-cyber1a-emergence.md) | Preregistration: Cyber-1a Emergent Organization (doc 74) |
| [75-evidence-cyber1a-emergence.md](75-evidence-cyber1a-emergence.md) | Evidence: Cyber-1a Emergent Organization (doc 75) |
| [76-live-run-review.md](76-live-run-review.md) | Live Run Review: Fresh Cyber Run, Cycles 368–498 (doc 76) |
| [77-disagreement-regulation.md](77-disagreement-regulation.md) | Disagreement as Developmental Pressure (doc 77) |
| [78-prereg-collective-hallucination.md](78-prereg-collective-hallucination.md) | Prereg: Collective Hallucination (doc 78) |
| [79-evidence-collective-hallucination.md](79-evidence-collective-hallucination.md) | Evidence: Collective Hallucination (doc 79) |
| [80-developmental-operations.md](80-developmental-operations.md) | Every Way Cells Change: Generalized Developmental Operations (doc 80) |
| [81-rev3-rearchitecture-spec.md](81-rev3-rearchitecture-spec.md) | Historical Rev2 derived build plan |
| [82-rev3-proposal-skill-contracts.md](82-rev3-proposal-skill-contracts.md) | Current proposal and skill contract references |
| [83-prereg-development1.md](83-prereg-development1.md) | Preregistration: Development-1, the General Developmental Loop (doc 83) |
| [84-prereg-critical-inheritance.md](84-prereg-critical-inheritance.md) | Prereg: Critical Inheritance (doc 84) |
| [85-evidence-critical-inheritance.md](85-evidence-critical-inheritance.md) | Evidence: Critical Inheritance (doc 85) |
| [86-evidence-development1.md](86-evidence-development1.md) | Evidence: Development-1, the General Developmental Loop (doc 86; drafted as 84, renumbered: 84 was taken by the critical-inheritance prereg) |
| [87-prereg-development2.md](87-prereg-development2.md) | Preregistration: Development-2 (doc 87) |
| [88-spiral-primitive-design.md](88-spiral-primitive-design.md) | 88 — Adaptive spiral primitive: mathematical design and plan |
| [89-evidence-development2.md](89-evidence-development2.md) | Evidence: Development-2 (doc 89) |
| [89-spiral-continuation.md](89-spiral-continuation.md) | Spiral Phase 3 continuation: split exhaustion and learnability |
| [90-responsibility-routing.md](90-responsibility-routing.md) | Responsibility Routing (doc 90) |
| [91-contextual-developmental-memory.md](91-contextual-developmental-memory.md) | Contextual Developmental Memory (doc 91) |
| [92-observatory-integration-audit.md](92-observatory-integration-audit.md) | Observatory source integration audit (2026-12-01) |
| [93-endogenous-epistemic-development.md](93-endogenous-epistemic-development.md) | Endogenous Epistemic Development: first environment |
| [94-control-progress-contracts.md](94-control-progress-contracts.md) | Control progress and observational purity |
| [95-rev3-execution-consolidation.md](95-rev3-execution-consolidation.md) | Rev3 architecture reconciliation and execution consolidation |
| [96-rev3-primary-research-gap-review.md](96-rev3-primary-research-gap-review.md) | Rev3 primary-source gap review |
| [97-cross-system-correctness-audit.md](97-cross-system-correctness-audit.md) | Cross-system correctness and liveness audit |
| [98-src-demo-integration-audit.md](98-src-demo-integration-audit.md) | Source-first, then demo integration audit |
| [99-discovery-competence-mentored-fission.md](99-discovery-competence-mentored-fission.md) | BrainOS: Discovery, Competence and Mentored Functional Fission |
| [100-evidence-doc99-d0-d1.md](100-evidence-doc99-d0-d1.md) | 100 Evidence: doc 99 gates D0 and D1 on the label-free Estate |
| [101-communication-rev2-audit-and-review.md](101-communication-rev2-audit-and-review.md) | 101 Communication Rev2: G0 audit, source review and slice contract |
| [102-evidence-communication-slice-g1-g4.md](102-evidence-communication-slice-g1-g4.md) | 102 Evidence: Communication Rev2 slice, gates G1-G4 |
| [103-evidence-communication-freshness-directory-live.md](103-evidence-communication-freshness-directory-live.md) | 103 Evidence: freshness, learned whom-to-ask (G5), live wiring (G6) |
| [104-platos-key-source-notes.md](104-platos-key-source-notes.md) | 104 Source notes: "Plato's Key" (Hazy Research, 2026-11-25) |
| [105-platos-key-application.md](105-platos-key-application.md) | 105 Plato's Key for BrainOS: latent key exchange between cells |
| [106-platos-key-final-report.md](106-platos-key-final-report.md) | 106 Plato's Key final engineering report |
| [107-brainos3-architectural-audit.md](107-brainos3-architectural-audit.md) | 107 BrainOS 3 architectural reconciliation audit |
| [108-brainos3-research-traceability.md](108-brainos3-research-traceability.md) | 108 BrainOS 3 research to architecture traceability |
| [109-brainos3-unified-architecture.md](109-brainos3-unified-architecture.md) | 109 Proposed unified BrainOS 3 architecture |
| [110-brainos3-ownership-and-dependencies.md](110-brainos3-ownership-and-dependencies.md) | 110 BrainOS 3 module ownership and dependency map |
| [111-brainos3-migration-plan.md](111-brainos3-migration-plan.md) | 111 BrainOS 3 staged migration plan |
| [112-brainos3-mechanism-disposition.md](112-brainos3-mechanism-disposition.md) | 112 BrainOS 3 mechanism disposition |
| [113-brainos3-lifetime-benchmark.md](113-brainos3-lifetime-benchmark.md) | 113 BrainOS 3 integrated lifetime benchmark specification |
| [114-brainos3-decision-criteria.md](114-brainos3-decision-criteria.md) | 114 BrainOS 3 consolidation decision criteria |
| [115-procedural-specialization-and-concurrency.md](115-procedural-specialization-and-concurrency.md) | Procedural specialization and bounded concurrent learning |
| [116-m0-m1-contract-repairs.md](116-m0-m1-contract-repairs.md) | 116 M0 baseline preservation and M1 contract repairs |
| [117-live-cyber-breadth-assessment.md](117-live-cyber-breadth-assessment.md) | Live cyber breadth assessment |
| [118-research-drivers-and-discovery-start.md](118-research-drivers-and-discovery-start.md) | Research drivers and discovery: consolidated |
| [119-integrated-developmental-inquiry-research.md](119-integrated-developmental-inquiry-research.md) | Integrated developmental inquiry: consolidated |
| [120-aeod-standalone-engineering-check.md](120-aeod-standalone-engineering-check.md) | AEOD standalone engineering check |
| [121-integrated-epistemic-transfer.md](121-integrated-epistemic-transfer.md) | Integrated observation, research and retention pilot |
| [121-migration-phase-execution.md](121-migration-phase-execution.md) | 121 Incremental migration execution and remaining gates |
| [122-developmental-control-and-inquiry.md](122-developmental-control-and-inquiry.md) | Developmental control and inquiry: consolidated AEOD reference |
| [123-engine-foundation-refactor.md](123-engine-foundation-refactor.md) | 123 Engine foundation refactor: state ownership, continuation and cost |
| [124-arbitrary-interruption-recovery.md](124-arbitrary-interruption-recovery.md) | 124 Recovery from arbitrary interruption |
| [125-scaffolding-audit.md](125-scaffolding-audit.md) | 125 Scaffolding audit (draft, merged from agent/scaffold) |
| [126-discovery-to-competence.md](126-discovery-to-competence.md) | 126 Discovery to Forest competence: staged adapter and raw comparison |
| [127-doc122-implementation-plan.md](127-doc122-implementation-plan.md) | 127 Implementation plan for doc 122 (developmental control and inquiry) |
| [128-main-consolidation.md](128-main-consolidation.md) | 128 — Main consolidation and correctness (phase tracker) |
| [129-traceability-matrix.md](129-traceability-matrix.md) | 129 Main-branch mechanism traceability and consolidation decisions |
| [130-development-valuation.md](130-development-valuation.md) | 130 Opt-in developmental valuation and dormancy |
| [131-competence-fallback.md](131-competence-fallback.md) | 131 — Evidence-qualified raw fallback for competence routing |
| [132-finite-inquiry.md](132-finite-inquiry.md) | Finite inquiry valuation and AEOD conformance (S0/S1) |
| [133-finite-trajectory-admission.md](133-finite-trajectory-admission.md) | Finite trajectory viability and common-policy admission (S2) |
| [134-bounded-error-model-sets.md](134-bounded-error-model-sets.md) | Exact bounded-error model tracking and S2 adapter (S3) |
| [135-semantic-contract-conformance.md](135-semantic-contract-conformance.md) | Standalone Semantic Contracts conformance and remaining gates |
| [136-authorized-purpose-and-evidence.md](136-authorized-purpose-and-evidence.md) | Authorized purpose versions, guarded jobs and observation timing (S4) |
| [136-emergent-shared-layer.md](136-emergent-shared-layer.md) | Consensus shared layer as integrated state: rejected (harmonic line, start) |
| [137-harmonic-coupling.md](137-harmonic-coupling.md) | Phase-gated coupling (C1-C3): only uniform exchange supported |
| [138-distributed-compositional-integration.md](138-distributed-compositional-integration.md) | H1-H4, H3.1: collective computation, transferable organization and organizational memory supported; oscillation rejected and closed |
| [138-adaptive-instrumentation.md](138-adaptive-instrumentation.md) | S5 governed instruments and matched-cost result, with null-case regression |
| [139-unfamiliar-capability-development.md](139-unfamiliar-capability-development.md) | S6 requirements, actual SQLite substrate and resolved semantic runtime choice |
| [140-governed-semantic-proposals.md](140-governed-semantic-proposals.md) | Optional governed proposal capability, verified local model pin and engineering pilot |
| [141-organizational-knowledge-integration.md](141-organizational-knowledge-integration.md) | Gate 3 preparation: consultation, coalition, recall and signals in Directory/DevelopmentalMemory (opt-in, not qualified) |
| [142-concurrent-staged-activities.md](142-concurrent-staged-activities.md) | Opt-in concurrent staged execution, cell capacity and nested semantic recovery |
| [143-relational-capability-acquisition.md](143-relational-capability-acquisition.md) | Bounded S6 acquisition, independent SQLite qualification, retained recipient skill and local semantic pilot |
| [145-purpose-drives-goals-and-intentions.md](145-purpose-drives-goals-and-intentions.md) | Canonical motivational vocabulary, BDI relationship and explicit commitment readouts |
| [146-observatory-overhaul.md](146-observatory-overhaul.md) | Live-data audit, committed-state workbench and scoped resource projections |
| [147-purpose-directed-development-integration.md](147-purpose-directed-development-integration.md) | Source-derived developmental integration gaps and fixture-assistance isolation |
| [148-live-agenda-audit-and-bounded-activation.md](148-live-agenda-audit-and-bounded-activation.md) | Running-system evidence, bounded activation criteria and serial learning admission repair |
| [149-minimal-origin-application.md](149-minimal-origin-application.md) | Minimal-origin design: one founder, hidden-frontier estate, purpose-driven agenda, phases O1-O4 |

## Deferred collective cognition research

| Document | Scope |
| --- | --- |
| [152-developmental-reentrant-cognitive-field.md](152-developmental-reentrant-cognitive-field.md) | DRCF synthesis, mathematical framing, existing-owner mapping and deferred matched-control experiments; ADR 0029 |
| [153-live-review-and-objective-prerequisite-repair.md](153-live-review-and-objective-prerequisite-repair.md) | Read-only live observations, prerequisite revision/cycle repair and accurate health denominators |
| [154-post-reboot-developmental-audit.md](154-post-reboot-developmental-audit.md) | Verified run/resource/communication findings, pending-handoff repair and developmental need/opportunity framing |
| [155-integrated-developmental-implementation.md](155-integrated-developmental-implementation.md) | Dependency-ordered implementation ledger, comparative-owner consolidation and executed integration checks |

## Archive policy

Objective development: [151](151-endogenous-objective-graph-development.md)
records the core/demo audit, Activities-owned graph design and O1-O4 delivery
and qualification requirements. Activities-owned graph records and bound research
admission are implemented; autonomous objective policy and O1-O4 qualification
remain incomplete. Current delivery and evidence are tracked in [155](155-integrated-developmental-implementation.md).

Superseded drafts are preserved in docs/archive/YYYY-MM-DD-reason; short
stubs at their former paths preserve citations. Accepted ADRs live in docs/adr
and remain authoritative within their accepted scopes. Old pass counts and
branch-specific timings remain historical evidence, not verification of a
later worktree. STATUS is updated with each accepted integration result.
