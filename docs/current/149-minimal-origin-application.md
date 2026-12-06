# 149 Minimal-origin application: one founder discovers what to organize around

Status: **design, accepted for implementation; reviewer refinements accepted**,
2026-12-05. It follows
[147](147-purpose-directed-development-integration.md) step 3 and
[148](148-live-agenda-audit-and-bounded-activation.md). The execution
foundation (ADR 0021 S1–S3) and S6 V2 acquisition
([143](143-relational-capability-acquisition.md)) are its prerequisites.
It adds no controller, scheduler, registry or ledger.

Current engineering delivery is tracked in [155](155-integrated-developmental-implementation.md):
the explicit `minimal-origin-v1` Observatory composition and same-application
agenda controls are implemented. O1-O4 qualification remains pending; this
design's richer changing-demand and dependency conditions are not yet all
present in the bounded integration estate.

## Why the running Observatory stops developing

The preserved run reached cycle ~47,000 with 5 cells over 6 supplied
contexts. It has 0 active edges and 0 self-selected objectives, 98% of its
reserves unspent, and 100% of its recent discovery queries go to one
source. Development proposes budding and splitting and rejects both. Those
rejections are plausibly correct: nothing in its universe would pay for
another cell. The limit is epistemic, not structural:

- its learning universe is a fixed context stream;
- research only measures existing models;
- no observation can reveal that something new matters.

**That run stays as the historical control.** Thresholds are not lowered to
force growth.

## The application

### Estate: an authorized environment that is larger than anything supplied

A procedurally generated organization estate (`demo/origin_estate.py`,
trusted fixture). It composes the S6 primitives already qualified:

- **Components.** It holds many components (default 24). Each has a write
  path governed by one S6-style relationship family (member, unique,
  ordered, range, quota, registered, conditional, hidden, modulo,
  interacting), along with schema, documents (exact, vague, obsolete,
  misleading or absent), telemetry and a rollback probe.
- **Interdependence is real.** Some rules read another component's state
  (the existing `registered`/interacting primitives). Handling such a
  component well therefore requires competence about the other one. This
  is the only legitimate source of communication value (148).
- **Purpose-relevant events.** A stream of attempted writes across
  components, some harmful (the rule would reject them). The purpose
  outcome is whether the organism lets harmful writes through or blocks
  legitimate ones. Each component has a demand rate and a harm weight that
  drift over time, so responsibilities recur, grow and fade.
- **The frontier is hidden.** Only founder-visible components are listed
  at the start. Observations reference components the founder has never
  seen (an event's telemetry names its dependency). Discovering them
  expands the catalogue through governed observation, never through
  configuration.
- **Learner separation.** As in S6: generator parameters, family labels
  and the oracle never reach the learner. There are no category names.

### Founder

One Forest net plus its runtime cell (S2 versioned, S3 Activities), one
`Purposes` version authorized by the operator ("keep harmful writes out of
the authorized estate within budget"), and access to the existing owners
listed below. There are no supplied tasks, curriculum or departments.

### The loop through existing owners

| Step | Owner (unchanged contract) | What it does here |
| --- | --- | --- |
| Observe | Instruments (governed views) | Read events, telemetry and references; the catalogue grows only from these |
| Recognize research pressure | S6 deficiency records, AcquisitionLearner outcomes, KnowledgeBase epochs and provenance | Operational failures, unknown properties, unexplained dependencies, possible vulnerabilities, missing capabilities, uncertainty about coverage and stale knowledge create evidence-backed questions; an incident is not required |
| Form candidate goals | ResearchService request plus VOI gate (ADR 0025: unknown value stays unknown, bounded exploration) | Infer questions from observations and retained research results. Favor useful coverage while uncertainty is high; choose depth from measured usefulness, demand, dependencies and risk. Unknown benefit stays unknown; no fixed breadth-first traversal |
| Adopt an intention | Activities (ADR 0022) | A selected goal becomes an explicit intention; its attempts are staged jobs |
| Acquire and verify | S6 V2 acquisition (staged, rival-cover verification, abstention) | Procedural competence: a verified rule or an explicit unsupported-representation deficiency |
| Consolidate | KnowledgeBase (epochs, provenance), ConceptRefiner | Verified rules become knowledge; component signatures group into concepts only when grouping improves held-out prediction |
| Neural learning | Forest `_train_slot` / training waves (ADR 0026, S2) | Verified research and experience can train private candidates even when procedural rules succeed; promotion requires independently measured held-out value. Targets may include evidence selection, applicability, retrieval, prediction, research, planning and capability selection |
| Act | Purpose evaluation (independent oracle, evaluator only) | Each event is decided by retained rule, neural net or abstain-and-escalate |
| Recognize responsibility | Activities outcome records, DevelopmentalMemory | Recurring demand, maintenance cost and dependence of outcomes on a component's competence |
| Reorganize | DevelopmentLoop / ForestDevelopment comparative trials, inheritance | Keep in the generalist, consolidate, expand capacity, spawn with mentored inheritance, delegate or retire: adopted only on measured net purpose value |

Conceptual discovery, competence acquisition and organizational
differentiation stay three separate processes, each with its own evidence:

- **Discovering 24 components does not create 24 cells.**
- **A cell is justified** only when a recurring responsibility's handling in
  a separate allocation beats keeping it in the generalist, net of
  transition, verification, communication and maintenance costs.
- **Descendants inherit** the whole loop, not a role.

Research outputs are also inputs to agenda formation. A retained relationship,
new concept, contradiction or applicability uncertainty may produce another
question without another external event. A component reference is one initial
way to expand the frontier, not the definition of the long-term frontier.
Research pressure labels describe provenance and motivation; they are not
supplied departments or a checklist that every question must satisfy.

Functional responsibilities can cross component and knowledge boundaries. For
example, evidence may justify evaluating access relationships across several
systems; the application must not allocate one cell per discovered component
or prescribe phishing, ransomware, insider, supply-chain or other threat nodes.
Those may become useful concepts if supported by experience, never supplied
organizational categories. Generalist learning, capacity expansion, procedural
consolidation, delegation, spawning, division, inheritance, cooperation,
competition, merging and retirement remain comparative alternatives through
their existing owners, not mandatory structural actions.

The G1 and E representations are initial experimental conditions. When they
cannot express observed behavior, retain a scoped, receipt-backed developmental
deficiency and abstain. They do not bound the intended domain understanding;
unsupported competence must never be fabricated.

## Developmental diagnostics (operational and developmental health)

These are reported per window and never optimized directly:

- **Frontier.** Known components against referenced-but-uninvestigated
  components.
- **Knowledge and competence.** Verified knowledge items added and retained,
  procedural competences acquired, and neural competence promoted with
  held-out gain.
- **Deficiencies.** Unresolved deficiencies, with their age and the harm
  they cover.
- **Responsibilities.** Discovered recurring responsibilities and their
  current allocation.
- **Interdependence.** Consultations whose answer changed a decision, as a
  share of consultations.
- **Conversions.** Developmental pressure converted into qualified changes:
  proposed, trialled and adopted.
- **Spend.** Resources spent on each of the above against purpose outcome
  per unit spent.

## Phases and acceptance (each frozen before its evaluation, fresh seeds)

Objective development is an O1 requirement in both core and demo, specified in
[151](151-endogenous-objective-graph-development.md) and
[ADR 0028](../adr/0028-objectives-evolve-through-existing-owners.md).
Receipt-backed research questions are an existing starting point, not the full
versioned objective graph. O1 must distinguish goals, relationships and adopted
intentions; O2 couples competence, O3 independently developing responsibilities
and comparative organization, and O4 cumulative revision under change.

- **O1, the epistemic loop with a single founder.**
  - What it does: observation → deficiency → goal → intention → S6
    acquisition → retained procedural competence → purpose outcome.
  - Accept if: the frontier expands from founder-visible components to
    components only references revealed; the harmful-write pass rate falls
    over the run; and at a matched budget the value-gated agenda beats a
    random-agenda control and a no-research generalist on purpose outcome.
    Abstentions stay receipt-backed, and nothing passes with the provider
    disconnected at evaluation unless it was retained.
  - Also require: useful objectives arise before operational failure and
    from research results alone. Audit each generated objective back to the
    originating observations or research receipts; no simulator-supplied
    goal list, family labels or oracle-derived agenda. A reference-following
    demonstration is an engineering slice, not proof of open-ended discovery.
- **O2, research to neural.**
  - What it does: verified research and experience train the founder's net
    through governed private candidates, including cases where rules already
    succeed. Research and capability-selection competence are eligible targets
    when a separately measured objective supports them.
  - Accept if: held-out event decisions improve over the O1 founder at a
    matched budget, and over a control trained on the same number of
    unverified samples.
- **O3, responsibility to organization.**
  - What it does: recurring responsibilities drive DevelopmentLoop
    comparative trials.
  - Accept if: adopted structural changes improve net purpose outcome over
    a matched single generalist and over a fixed one-cell-per-component
    organization given the oracle decomposition. Responsibilities may span
    components. Descendants independently recognize developmental pressures,
    generate research goals, acquire competence, propose delegation or division,
    mentor successors and form useful cooperation across lineages, with
    measurably useful inheritance. The founder must not make every cognitive
    decision. No topology or requirement to grow is prescribed.
  - Negative controls: extra cells have no benefit; consolidation is preferable;
    and a previously useful specialization becomes obsolete. Retaining a
    generalist, merging or retiring must be possible outcomes when evidence
    favors them. These are qualification conditions, not claims that all
    structural operators are already integrated.
- **O4, cumulative qualification.** Lifetime purpose outcome per unit spent
  over a long run, against all controls, with drifting demand and
  component change.

Negative and null results are preserved, as in S6. No phase retunes
against its held-out seeds.

Before relying on the S3 foundation, resolve its suite-load regression with
reproducible synchronization and stress checks. The recorded full-suite failure
was SQLite `InterfaceError` in a shared-connection read, not evidence of a
harmless timeout. Isolated passing reruns do not close that defect.

## Not in scope

- Real network access or live security tooling.
- Natural-language threat intelligence (the semantic proposer stays an
  optional verified proposer).
- Changes to the running historical process.

## Implementation checkpoint (2026-12-05, working tree)

`demo/origin_estate.py` and `demo/origin_development.py` provide an opt-in O1
engineering slice. Start it in a new, isolated directory:

```powershell
.venv\Scripts\python.exe -m demo.origin_development --work-dir results/origin-demo --components 6 --steps 3
```

The output reports the budget identity for explicit `--resume-budget`
continuation, generated objectives with their originating receipt and parent
research question, discovered/researched component counts, spend and cell count.
Changing seed, component count or agenda control on resume is refused.

There is one generalist runtime cell, not one cell per component. Governed
frontier observations reveal one initial component; research inspection reveals
further references. Unknown properties create epistemic research pressure
without an incident. ResearchService admits unknown benefit only in its bounded
exploratory profile (`None`, not a made-up estimate), and each selected question
becomes an Activities intention whose jobs use the unchanged S6 V2 acquisition
algorithm. Verified results retain their catalog, applicability, deficiency and
proposal receipts in KnowledgeBase. Inference uses that retained knowledge and
does not dispatch research or a semantic provider. Revision changes cause
abstention. The runtime can continue with its original budget after restart.

This is deliberately narrower than O1 acceptance above. The first generated
estate uses exact declarations and reference chains with no live intercomponent
constraint or drifting demand. The agenda has a stochastic breadth preference;
it is not yet selected from measured purpose value. `random` and `no-research`
are explicit engineering control profiles, not a completed matched-resource
comparison. This slice does not claim spontaneous concept invention, a Forest
neural founder, all seven pressure sources, neural learning, structural
specialization, or recursive descendants. Those remain required work in O1-O4
at their stated gates. It does not replace or reset the historical Observatory.

A later read-only live check (2026-12-05, cycle about 75,800) qualifies the
opening diagnosis: the current fixture run has six active cells and 30 edges,
with recent births, absorption and retirement. Its latest development windows
are refused because the development reserve is exhausted. The earlier
47,000-cycle observation is historical, not the current population/edge count.
Its configured `cyber_mode` is still `fixture`; replenishing or resetting that
run cannot replace the supplied threat taxonomy with epistemic discovery.
The bounded snapshot is in `results/live-demo-status-20261205.json`. No funding,
reset, process restart or live-state mutation was performed.

Subsequent operator authorization superseded the preserve-running constraint:
archive the fixture and start fresh. The old endpoint had stopped responding
before the attempted pause/checkpoint command. The on-disk database was backed
up using SQLite's consistent backup API to
`demo/preserved/live-run-pre-origin-20261205/live.db`. `PRAGMA quick_check` passed;
the saved recovery payload's SHA-256 matched its stored digest. The manifest
records a 2,208,006,144-byte database and recovery cut at cycle 75,876 / journal
sequence 8,092,803. Both the original directory and the archive are retained.

The fresh single-generalist monitor uses **different state**:

```powershell
.venv\Scripts\python.exe -m demo.origin_server --work-dir demo/.observatory-origin-20261205 --port 8077 --components 24 --interval 20
```

Open `http://localhost:8077` and refresh the old page. The monitor distinguishes
cell count, discovered components, retained competence and research provenance.
It can pause/resume research, persists its budget identity in `run.json`, and
automatically pauses when its bounded observed frontier is exhausted or work
cannot be funded. It does not pretend that an idle finite world has further
useful work. This is the O1 engineering environment above, not the completed
generalized cybersecurity organism or O3 specialization. The archived fixture
can be resumed separately with the existing Observatory server and a copied
archive directory as `--work-dir`; keep the verified archive immutable.

The Store concurrency repair serializes connection access through its existing
mutex, including reads, cursor consumption, verification and close. Owners with
standalone SQL reads use materializing `read_one` / `read_rows` helpers; compound
operations still require their owner transaction. The lifecycle fixture's
request/history lookup now holds the same mutex across both reads. Regression
checks cover dirty reads across rollback, mutex ownership at connection access,
and four-thread read/write/journal-verification stress. These failed before the
repair; the old failure must not be described as a harmless timeout.

Verification on this working tree:

- Full suite: 1,151 tests OK, 690.211 seconds, direct child exit 0
  (`results/final-regression.log`, `results/final-regression-status.json`). This
  run covers the Store/owner repairs and initial O1 application, before the
  monitor was added. Existing socket/Store-lock ResourceWarnings remain; this
  does not establish resource-leak qualification.
- After the monitor was added: 16 HTTP/control, O1 integration and architecture
  tests OK, 20.402 seconds. GETs do not advance the organism; cross-origin
  operator commands and unsupported controls are refused.
- Store and original lifecycle concurrency regression: 50 repetitions / 200
  tests, 0 failures, 16.5 seconds, concurrent with the full suite
  (`results/concurrency-stress.json`).
- Bounded abrupt-exit checks during encounter and proposal: both resume with
  one retained acquisition, a grown frontier, no running orphan job and no
  outstanding hold (`results/origin-recovery.json`). This is not a full O1
  interruption sweep.
- Isolated CLI run: three research cycles, one cell, four known components,
  three acquisitions and 2,680,309 metered FLOPs. Changed Python files pass
  Ruff; `git diff --check` passes. Live HTTP verification confirms the fresh
  monitor advances research with one cell and no reported error. Browser
  visual verification could not run because the browser access host was
  unavailable; no rendered-layout acceptance is claimed.

### Operator correction: keep the existing UI (2026-12-05)

Replacing the Observatory UI with the separate Origin monitor exceeded the
requested data reset. The operator clarified: preserve the UI and launch
`py demo/observatory_server.py` with nodes and training starting from scratch.
The Origin monitor is stopped and remains only an unused prototype. The
temporary `demo/.observatory-fresh-20261205` run is also stopped and retained.

After stopping the verified Observatory processes, the entire old default
`demo/.observatory` directory was moved, without deleting or overwriting files,
to `demo/preserved/live-run-pre-origin-20261205/original-state`. This preserves
the database, SQLite side files, logs and all JSON checkpoints together, in
addition to the earlier verified backup. An empty default directory was
created and the exact command `py demo/observatory_server.py` was launched.
The existing HTML/CSS/JS files have not been changed. This restart uses current
Observatory code (single founder, measured development, procedural context
profile); it does not claim that the separate O1 acquisition loop is integrated
into that engine.
