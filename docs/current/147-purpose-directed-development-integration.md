# Purpose-directed development: source assessment and integration

Status: incremental refactor in progress, 2026-12-04. Inspected HEAD:
`768a84fb78ffbd8f31807df79b88c3aad0bd8f1b`, with concurrent uncommitted work.
This report does not qualify that work or replace the architecture contract.

## Target

One initial generalist develops an investigation agenda, retained knowledge,
independently demonstrated neural and procedural competence, and useful
organization under an externally authorized purpose and finite resources.
No domain taxonomy, desired organization, subject curriculum or specialist
reward enters this process. Public documentation can legitimately teach domain
concepts; record that provenance. Source selection and semantic proposal are
initial capabilities, not evidence of learned independent understanding.

Breadth is a revisable allocation preference. Concepts can overlap; they need
not form a tree or correspond to cells. Consolidation and coordination can
become proposed responsibilities, but neither merits a new cell automatically.
Remaining a single generalist and abstaining are valid outcomes.

## Source-derived dependency and gap assessment

| Process | Existing owner / source | Actual boundary and remaining work |
| --- | --- | --- |
| Authorized purpose | `kernel/purposes.py:Purposes`, proposal v2 | Versioned operator-owned records exist; a configured description in Observatory is not purpose admission. Bind proposed intentions to authorized versions. |
| Observations and investigation | `capabilities/primitives.py`, instruments, `cognition/epistemic.py:ResearchService` | Governed bounded capabilities exist. `observatory/framework.py:request/_investigate` accepts supplied regime keys and measures neural errors; it does not search external documentation or generate an agenda. |
| Acquisition policy | `cognition/acquisition.py:AcquisitionLearner` | Learns measured returns over supplied sources/actions. It neither invents semantic questions nor establishes coverage of an open domain. |
| Concepts | `cognition/concepts.py:ConceptRefiner` | Outcome-driven refinements within supplied scopes exist. Not unrestricted ontology or causal mechanism discovery. |
| Retention | `cognition/epistemic.py:KnowledgeBase` | Provenance, dependency groups, contradictions, epochs and utility exist. Deciding to consolidate recurring investigations and measuring its retrieval/maintenance benefit remain integration work. |
| Semantic proposals | `capabilities/semantic.py`, local provider | Untrusted proposal capability exists. A provider response is not verified knowledge or neural competence; general question formation and applicability qualification remain necessary. |
| Goal adoption and execution | `cognition/activities.py`, Scheduler, proposals/valuation | Intentions and jobs exist. Live validation intention is constructed by the adapter. No qualified autonomous agenda-to-intention selector. |
| Neural competence | `ecology/forest.py`, `nets.py`, `competence_adapter.py` | Actual neural learning exists. Forest initializes four-input models and trains supplied target blocks. Concept adapter is opt-in. No integrated conversion of autonomous research into qualified Forest learning experiences. |
| Procedural acquisition | S6 behavioral/relational paths, doc 143 | Bounded rule/procedure acquisition evidence; not arbitrary research or neural acquisition. V1 negative results remain authoritative; V2 files are concurrently changing. |
| Execution identity | ADR 0021, `Activities.bind/_execute_staged`, `observatory/runtime_bridge.py` | Activity competence checks companion `Cell.params` descriptors, not trained Forest weights. S2 is a prerequisite for truthful neural-version admission; S3 follows. |
| Development | `cognition/development.py:DevelopmentLoop`, `ecology/forest_development.py`, Organization | Governed isolated structural trials exist. Live pressure/data and responsibility maps still use supplied context boundaries; comparative open-ended developmental response is not qualified. |
| Cooperation and memory | Exchange, Medium, EdgeAdapter, `cognition/directory.py`, `devmemory.py` | Transport, learned relations, opt-in consultation and recall exist. Agenda delegation, mentored responsibility transfer and recursive coordination need integration and matched controls. |
| Observatory | readouts, Viewers, workbench; doc 146 | Observational projections must distinguish candidate, adopted, attempted, qualified, unknown and unavailable. UI visibility never establishes integration or scientific qualification. |

The principal missing connection is **purpose/observation → proposed question →
governed investigation → qualified evidence → learning experience → Forest
update → independent outcome → retained application**. Spawning before this
works would distribute an incomplete process.

## Concrete leakage found

`cyber_env.py:ProceduralCyber` already removes named campaign scheduling, but
anonymous supplied context handles remain. That alone does not satisfy the
target. `observatory_server.py:_open_run` still installs the fixed `tasks.TASKS`
learner in every cyber run. `observatory/discovery.py:_discovery_step` supplies
an evaluator-taught task every fourth step, even in procedural mode. Discovery
runs beside the Forest, not through its neural learning owner. These are
separate deficiencies; removing fixture assistance must not be reported as
completion of autonomous epistemic development.

## Implementation order and evidence gates

1. Isolate fixed scenario tasks and evaluator teaching to explicit fixture
   controls; preserve their reproducibility. Regression-test procedural
   execution against accidental registration or invocation of those aids.
2. Complete ADR 0021 S2 with owner-held identity, availability generation,
   monotonic revision and content digest, including restoration/ABA and all
   neural mutation paths. Then S3 and recovery qualification. Do not substitute
   a weight hash alone for the accepted version contract.
3. Add an opt-in minimal-origin application through the existing composition
   root. Use a disposable authorized estate, legitimate documents and unknown
   entities. Neither evaluation labels nor semantic decomposition may enter
   agenda generation. A single supplied purpose does not make it zero-prior:
   disclose pretrained semantic and engineered capability contributions.
4. Qualify agenda formation and neural learning before organizational growth:
   compare with documentation reader, cache, supplied-question learner and
   tuned continual generalist under matched resources. Disconnect proposal
   providers during retained competence evaluation. Include insufficient
   representation, obsolete knowledge and documentation-sufficient cases.
5. Connect measured contention/demand to bounded alternatives through existing
   development contracts. Then qualify inheritance, delegation, recall,
   recursive differentiation and cumulative lifetime value.

Keep unknown values unknown. Reserve bounded exploration rather than inventing
future utility. Charge failed research, verification, training and rejected
trials. Count transition costs once alongside ongoing maintenance. A generated
question is not necessarily useful; its value needs independent downstream
evidence, with retained negative and null results.

## Data and collaboration

No inspected gap requires replacing Store or the resource ledger. A new
application should use a new run scope or separate disposable database first.
Before any migration/reset, produce and verify a recoverable backup and record
the source schema/run identity. Existing frozen protocols and evidence remain
unchanged. Do not modify or terminate the current live process as a shortcut.
Concurrent behavioral S6 edits remain outside this refactor's write scope.

Full autonomous neural development and recursive organization are **not yet
implemented or qualified**. This document tracks the original objective rather
than substituting procedural-context prediction as its completion criterion.

## Computational approach: bounded decisions, not global optimality

The complete problem is not a single defined P/NP decision problem. Exact
finite partially observed planning already has intractable variants
([Papadimitriou and Tsitsiklis, 1987](https://doi.org/10.1287/moor.12.3.441)).
That result does not classify every BrainOS subproblem, prove P != NP, or
make a particular heuristic optimal. Open-world proposal generation adds
model uncertainty outside any fixed planning instance.

Use the following engineering decomposition, subject to measured qualification:

| Work | Efficient candidate approach | Boundary |
| --- | --- | --- |
| Agenda proposals | Bounded frontier from observations, unresolved claims and capability affordances; reuse proposal contracts | Domain-free operations can be engineered; subjects and responsibilities must not be enumerated |
| Retrieval | Existing KB lookup/coalescing first; content/source lineage references and bounded indexes | Cache hit is not evidence that knowledge remains applicable |
| Investigation allocation | Cheap feasibility screening, bounded shortlist, value-of-computation estimates and explicit exploratory allowance | Unknown value is not zero; ranking overhead belongs in cost |
| Small well-specified decision | Exact finite EVSI via existing inquiry code | Only conditional on supplied models and downstream decisions |
| Larger sequential decision | Anytime bounded lookahead, revise after observations; keep a feasible incumbent | No unproved optimality claim or unlimited internal search |
| Evidence selection | Greedy/lazy marginal utility only when a diminishing-returns model is defensible | Complementary evidence can invalidate greedy guarantees; retain bounded joint alternatives |
| Concurrent execution | Existing dependency jobs and capacity-aware Scheduler; parallel independent I/O/qualification work, serialize owner promotion | More workers do not create compute, independent evidence, or CPU speedup under the GIL |
| Developmental alternatives | Bounded comparative trials against continue/wait/conserve, with shared horizon and measured cost | No search over every possible population/coalition; do not score all unknown alternatives as zero |

[Rational metareasoning](https://doi.org/10.1016/0004-3702(91)90015-C)
provides the allocation principle: reasoning is itself an operation whose
effect on later decisions must justify its expense. It does not provide a
free exact oracle for that expense-benefit calculation.

[Adaptive submodularity](https://arxiv.org/abs/1003.3967) provides conditional
approximation guarantees for certain adaptive greedy policies. BrainOS cannot
claim those guarantees for arbitrary research value, causal dependencies or
complementary competencies without establishing the assumptions. In particular,
two observations can be useful jointly while neither is useful alone.

Measure end-to-end useful independently qualified outcomes per resource unit,
acquisition/reacquisition cost, latency, memory and queue growth. Compare with
simple FIFO, cache and fixed/generalist controls before retaining a complex
allocator. Record actual hardware/inference cost separately from declared proxy
FLOPs. These are researched candidate methods, not measured speedups or a
replacement scheduler. Next optimization evidence must profile the integrated
workload rather than optimize an isolated surrogate into the default.

## First refactor evidence

ADR 0024 isolates the fixed task catalogue and evaluator teaching to fixture
mode. A regression first reproduced the procedural catalogue leak. The new
boundary tests check absence of task registration/execution, continued paid
inquiry, and preserved fixture teaching. The initial broader invocation failed
to import `test_1br`; setting the repository's test import path fixed the
invocation. Existing scenario-task adapter tests now explicitly select fixture
mode rather than relying on procedural defaults (their assertions are retained).

Executed focused integration regression: **62 tests passed in 16.308 seconds**,
including fixture/procedural modes, checkpoint compatibility, training waves,
Observatory projections/HTTP/spec/intention, framework adapters and architecture.
ResourceWarnings for test sockets/lock handles remain; this is not a clean
resource-leak qualification. No live reset, schema migration, held-out rerun,
scientific promotion or S2/S3 completion is claimed.

Further foundation repairs in the same working tree:

- `Engine(work_dir=...)` and CLI `--work-dir` isolate Store and checkpoints
  without rebinding module globals. The directory's own checkpoint is used at
  startup. A test keeps two stores open, saves/restores the second, verifies
  the first database bytes remain unchanged, and continues the first owner.
  This enables a disposable integration run; it does not create a new cognitive
  substrate or migrate old learned state.
- ADR 0025 preserves unknown research benefit (`None`) in the existing
  ResearchService, coalescing, valuation and queue persistence. Only an explicitly
  ungated exploratory profile admits it. Known and unknown priorities remain
  distinct, changed profiles are checked before execution, and failed attempts
  still settle expenditure. The live validation adapter no longer substitutes
  zero for its unknown benefit. This fixes a contract boundary; it does not
  generate research objectives or predict lifetime research utility.

Immediate next owner change remains ADR 0021 S2, not additional domain
catalogues: pin Forest-owned competence across training, restoration,
inheritance, growth, replacement and retirement; test ABA and interruption;
then connect Activities without making descriptors a second neural authority.

### S2 hazards confirmed in source

- `ecology/population_state.py:restore` clears and replaces `vars(net)` during
  rollback. Adding a monotonic revision as an ordinary saved network attribute
  would allow rollback to decrease it unless the owner explicitly preserves
  the high-water mark. A content digest alone cannot distinguish A→B→A.
- `ecology/nets.py:restore` is used both for candidate rollback/promotion and
  restoration, while preserving attempted FLOPs. Whole-organism continuation
  and importing older weights into an ongoing run need distinct version
  semantics; the latter must never resurrect stale dispatch rights.
- `ecology/training_wave.py:train_wave` deep-copies private candidates and
  publishes on the owner thread. Candidate metadata must not become a second
  authority or copy executable owner callbacks/locks into workers. Actual
  publication must revalidate the authoritative base revision.
- `cognition/activities.py:_execute_staged` currently constructs handler
  context from companion parameters and attaches its result there. Merely
  changing the displayed version would leave the wrong competence owner in
  charge. Forest-backed neural publication and read-only use require explicit
  owner admission and commit semantics, not descriptor relabeling.

These are implementation hazards, not additional architectural mechanisms.
They explain why wiping stored data or renaming context keys cannot repair
the missing neural execution contract.

## Verification checkpoint

Final full regression on the stable code in this shared working tree:
`$env:PYTHONPATH='tests;src;demo'; .venv\Scripts\python.exe -m unittest discover -s tests -q`
completed with **1,115 tests OK, exit 0, 591.957 seconds**. The first full run
had two failures in tests expecting fixture teaching/tasks from procedural
defaults; those now explicitly select fixture mode while retaining their
assertions. The new unassisted boundary tests cover the opposite behavior.

Focused recovery/hold/development checks: **31 tests OK, 26.922 seconds**.
Focused current research/fixture/UI/architecture integration: **50 tests OK,
11.667 seconds**. The six Node behavior checks also pass independently.
Python lint passes on the changed implementation and tests. Full-suite and
focused tests emitted socket/Store-lock ResourceWarnings; no resource-leak or
browser-rendering qualification follows from these results.

No frozen evidence, live database or running demo process was reset. No commit
or production adoption is claimed. Changes are uncommitted alongside the other
agent's behavioral S6 work. The full developmental objective remains open;
resume at the S2 owner/version/recovery dependency described above, then S3,
before integrating a new purpose-driven application into the default.

## S2 checkpoint (2026-12-05)

The S2 hazards listed above are addressed. The details are in
[ADR 0021](../adr/0021-execution-competence-recovery-foundation.md) § S2 as
implemented.

- **Rollback.** It keeps revision and generation high-water marks.
- **Restore against continuation.** `restore` (rollback, promotion, import)
  always advances the version. Continuation alone brings a saved version back.
- **Training waves.** Wave candidates stay private copies, and publication
  through `restore` moves the live version.
- **Activities.** It checks the owner's version instead of relabelling
  descriptors.

The serial-training admission repair (ADR 0026) and the S2 version contract
landed together after a full regression. S3 is next: the Observatory on the
Activities contract, with parity digest, overhead and 24/24 recovery drills.
After S3 come the minimal-origin application and agenda qualification
(steps 3 and 4 above). These are not done.

## S3 checkpoint (2026-12-05)

S3 is implemented and qualified ([ADR 0021](../adr/0021-execution-competence-recovery-foundation.md)
§ S3 as implemented).

- **Profiles.** The Observatory's staged work runs under a declared, durable
  execution profile, with serial as the reference.
- **Parity.** It is unchanged under both profiles.
- **Recovery drills.** They pass with 0 failures.
- **Concurrency.** It is correct but currently has nothing to do: research
  capacity 1 gives waves of 1.

The execution foundation (S1–S3) is complete. Next in this document's
order is step 3, the minimal-origin generalist application, combined with
replacing the supplied cybersecurity decomposition.
