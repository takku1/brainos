# BrainOS — Status

Single source of truth for project state. The previous long-form status
(findings, milestones, Rev3 and Spiral detail) is archived verbatim at
[archive/2026-12-02-status-v1](archive/2026-12-02-status-v1/STATUS.md).
Start reading at [00 Index](current/00-index.md).

## Current Phase

Research program in resource-bounded developmental intelligence, moving
from harness evidence to a live demo that runs on `src` end to end. The
forest, intent and minimal-origin lines are measured and closed; Goal-0
reached formation-only (doc 56). Doc 99 (discovery, competence and
mentored fission) is the active framework: D0 passed, D1 partial
(doc 100), D2 next.

## Active Focus

- **Engine foundation refactor (branch `refactor/engine`, not merged).**
  [123](current/123-engine-foundation-refactor.md): decisions read the
  committed cycle record instead of the operator snapshot. Budgets keep one
  identity, orphaned pools are retired, and clock, budgets and caches survive
  restore. Clean-cut continuation now matches an uninterrupted run cycle for
  cycle. On a copy of the live store a cycle went from 1.7 s to 75 ms and a
  restore from 33 s to 0.5 s. The parity fingerprint is unchanged. The
  Engine class is split into owned services (server module 1,259 -> 650
  lines).
  Crash recovery at any point now rewinds to the last in-store cut with
  spend kept ([124](current/124-arbitrary-interruption-recovery.md)).
- **Discovery to Forest competence (on `refactor/engine`, not live).**
  [126](current/126-discovery-to-competence.md): an opt-in staged adapter
  (`ecology/competence_adapter.py`, off by default) feeds ConceptRefiner
  distinctions into Forest training and routing under governance. In a
  preregistered 10-seed comparison on unseen composite keys at matched
  compute it beat every raw control, but only narrowly beat the strongest:
  0.0325 vs 0.0416 MSE, d [-0.0154, -0.0029]. On known keys there was no
  advantage, which matches doc 121. In an interaction-only world discovery
  fails and the adapter is far worse than raw tabular learning on known
  keys. Not wired live.
- **Epistemic theory and AEOD mathematics consolidated.**
  [122](current/122-developmental-control-and-inquiry.md) combines causal
  identification and constrained control with instrumental and organizational
  development. It clarifies probe value, common-policy robust continuation,
  model-set inconsistency and deterministic authority. Prior drafts are
  archived; engineering evidence in 120/121 retains its original limits.
  This is proposed research, not a new implementation or validation result.

- **Procedural cyber exposure and bounded training waves implemented.**
  New measured cyber populations generate anonymous contexts instead of
  rotating the fixed campaign catalog; observed attention is not restricted
  to two pairs. Private-copy learning overlaps in bounded worker waves while
  governance remains owner-controlled. Old checkpoints and comparison fixtures
  preserve their semantics. [115](current/115-procedural-specialization-and-concurrency.md)
  records research, contracts, checks and remaining discovery limitations.
  This is an engineering change, not new evidence of emergent intelligence.

- **Incremental consolidation executing; later phases gated.** [Current implemented design](current/01-architecture.md)
  is the architecture entry point. [Docs 107-114](current/107-brainos3-architectural-audit.md)
  provide the audit, research traceability, proposed unified design,
  ownership map, staged migration, mechanism disposition, draft lifetime
  benchmark and acceptance criteria. [ADR 0009](adr/0009-proposed-cognitive-economy-consolidation.md)
  records the accepted working direction. [M0/M1 execution](current/116-m0-m1-contract-repairs.md)
  preserves the baseline and repairs callable failure-cost settlement and
  joint feasible-alternative selection. [Phase execution](current/121-migration-phase-execution.md)
  adds opt-in common-cut recovery and population transitions, versioned
  candidate/artifact contracts and an isolated paid cognitive slice. The slice
  changes actual competence and actions, but matches the raw tabular control
  rather than outperforming it. Whole-Observatory continuation and global
  lifecycle qualification remain open; no live migration is authorized.
  Historical architecture material is [archived](archive/2026-12-02-architecture-reconciliation/README.md).
  Scientific evidence, frozen protocols and accepted ADRs are preserved.
- **Live demo on src (ADR 0008).** Cyber runs develop through
  `ecology.forest_development` by default (legacy controllers are an
  explicit `--development legacy` arm), with window compute metered and
  charged as its own burn category. The doc 99 concept learner runs live
  beside the forest on a governed "units" budget; its DISCOVERY view
  shows concepts per source with provenance and an operator-side ARI.
  The front end is split into `demo/web/` with views grouped Purpose /
  Organization / Evidence.
- **Communication Rev2.** Communication Rev2 (root proposal): G0 audit and source review in [doc 101](current/101-communication-rev2-audit-and-review.md); minimal governed transport `src/brainos/ecology/exchange.py` passes G1–G3 and G4 is reported in [doc 102](current/102-evidence-communication-slice-g1-g4.md) (reuse halves cost when stable, is clearly harmful under drift; exchange equals an ordinary cache on quality). [Doc 103](current/103-evidence-communication-freshness-directory-live.md): freshness (age-only re-query is too blunt; a verification probe cuts drift damage from +0.178 to +0.045), a learned expertise directory (G5; held-out: a third less error than random at equal cost, survives expert rotation), and live research deliveries now travel as governed messages with lineage (G6, read-only; training unchanged). Mentorship, archival recall and cell-to-cell requests remain open.
- **Latent channel (engineering, not evidence).** [Doc 104](current/104-platos-key-source-notes.md)
  summarizes Plato's Key; [doc 105](current/105-platos-key-application.md)
  maps it to BrainOS and records the completed eight-seed standalone
  fixture (800-807). Median held-out accuracy: rotation 0.75, random
  0.28, rescaled ridge 0.84; rotation beats random on 93/96 pairs.
  `ecology/latent.py` and 16 focused tests supply the math foundation
  (including 80 generated matrix cases). The SVD layout refactor
  reduced small-fixture time by 12.8% in local paired measurements;
  all eight seeds reproduce exactly before and after the change.
  [Doc 106](current/106-platos-key-final-report.md) consolidates the
  findings and validation; the final repository suite passes 639 tests.
  K1-K6 remain open, including equal-cost keys versus answers,
  staleness and governed wiring. The Exchange is unchanged.
- **P0 correctness** ([doc 97](current/97-cross-system-correctness-audit.md)):
  full Observatory continuation equivalence and global atomic dependency
  reconciliation remain open.
- **Track G (Spiral, separate line):** one-hop gate passed; composition
  gate unpassed (doc 89). Final seeds 500–504 sealed.

## Architecture Summary

One package, `src/brainos`: a trusted kernel (hash-chained journal,
operation-bound authority, atomic hold/charge/release budgets, one
`governed()` primitive), an ecology (cells, evidence-gated edges,
deadline scheduler, organization and development loop, governed
exchange) and a cognition layer (Goal-0, research, concepts,
acquisition, expertise directory). `src` is domain-free; every
application, including the cyber Observatory (`demo/observatory_server.py`
plus `demo/observatory/` mixins and `demo/web/`), lives in `demo/`.
Every effectful operation, structural change and metered primitive goes
through kernel governance, and all evidence is reproducible from frozen
seeds and protocols.

## Key Decisions

- Store open verifies the journal incrementally from the last verified tip;
  `Store.verify()` stays a full check on demand (operator-accepted trade-off,
  doc 123). Abandoned budget pools are retired (`Budgets.retire`), never
  deleted, so lifetime accounting is preserved.
- Observatory decisions (statuses, regulation, population cap) read only the
  committed cycle record; presentation is built for viewers (doc 110, 123).
- One design, not parallel systems; every effectful operation goes
  through `kernel/governance.governed` (permit, hold, execute, charge
  actual, release remainder, journal).
- Evidence code is frozen byte-for-byte (`goal0_seq` hash,
  `experiments/`, `*_fixture.py`, intent runners); spent seeds and QUAL
  seals are never reused or tuned on.
- `src/` stays general; cyber lives only in `demo/`.
- Implemented is not certified; nothing is called emergent without a
  matched control (doc 43). Three costs stay separate: cognitive
  (FLOPs), governance, physical.
- ADRs: [0001](adr/0001-separate-discovery-environment.md) discovery
  environment in demo · [0002](adr/0002-generic-acquisition-in-src.md)
  generic acquisition · [0003](adr/0003-memory-recall-and-credit.md)
  memory recall and credit · [0004](adr/0004-rev3-activity-execution.md)
  Rev3 activity execution · [0005](adr/0005-observatory-framework-adapters.md)
  observatory framework adapters · [0006](adr/0006-bounded-control-progress.md)
  bounded control progress · [0007](adr/0007-savepoint-nesting-and-wal.md)
  savepoints and WAL · [0008](adr/0008-measured-development-in-the-live-demo.md)
  live demo develops and discovers through src.

## Deprecated / Legacy

- `demo/observatory.html` (single-file page): replaced by `demo/web/`.
- Demo-only development policy (`devops`/`division`/`creation` as the
  default): kept only as the `--development legacy` comparison arm.
- `Z:rainos-old` 1.x tree: reference only, never imported.
- 31 flat shim files: removed; one alias finder resolves the old names.
- Rev3 auto-mint and release-all-on-failure, `contracts.positive_time`,
  `valuation.scalar_cost`: deprecated (docs 81/82).
- Fixed capability vectors and task-centric execution: replaced by
  cells, edges and lifecycle.

## Last Updated

2026-12-02
