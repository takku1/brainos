# 149 Minimal-origin application: one founder discovers what to organize around

Status: **design, accepted for implementation**, 2026-12-05. It follows
[147](147-purpose-directed-development-integration.md) step 3 and
[148](148-live-agenda-audit-and-bounded-activation.md). The execution
foundation (ADR 0021 S1–S3) and S6 V2 acquisition
([143](143-relational-capability-acquisition.md)) are its prerequisites.
It adds no controller, scheduler, registry or ledger.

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
| Recognize a deficiency | S6 deficiency records, AcquisitionLearner outcomes | Wrong or abstained decisions on a component become receipt-backed deficiencies |
| Form candidate goals | ResearchService request plus VOI gate (ADR 0025: unknown value stays unknown, bounded exploration) | "Acquire the write behaviour of component c" with value from observed harm × uncertainty; breadth-first while value is unknown |
| Adopt an intention | Activities (ADR 0022) | A selected goal becomes an explicit intention; its attempts are staged jobs |
| Acquire and verify | S6 V2 acquisition (staged, rival-cover verification, abstention) | Procedural competence: a verified rule or an explicit unsupported-representation deficiency |
| Consolidate | KnowledgeBase (epochs, provenance), ConceptRefiner | Verified rules become knowledge; component signatures group into concepts only when grouping improves held-out prediction |
| Neural learning | Forest `_train_slot` / training waves (ADR 0026, S2) | Receipt-backed probe outcomes become private-candidate training data for components where rules abstain; promotion only on held-out improvement |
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

- **O1, the epistemic loop with a single founder.**
  - What it does: observation → deficiency → goal → intention → S6
    acquisition → retained procedural competence → purpose outcome.
  - Accept if: the frontier expands from founder-visible components to
    components only references revealed; the harmful-write pass rate falls
    over the run; and at a matched budget the value-gated agenda beats a
    random-agenda control and a no-research generalist on purpose outcome.
    Abstentions stay receipt-backed, and nothing passes with the provider
    disconnected at evaluation unless it was retained.
- **O2, research to neural.**
  - What it does: on components where rules abstain, acquired probe
    evidence trains the founder's net through governed private candidates.
  - Accept if: held-out event decisions improve over the O1 founder at a
    matched budget, and over a control trained on the same number of
    unverified samples.
- **O3, responsibility to organization.**
  - What it does: recurring responsibilities drive DevelopmentLoop
    comparative trials.
  - Accept if: adopted structural changes improve net purpose outcome over
    a matched single generalist and over a fixed one-cell-per-component
    organization given the oracle decomposition. Descendants independently
    acquire further components, and inherited competence is measurably
    useful.
- **O4, cumulative qualification.** Lifetime purpose outcome per unit spent
  over a long run, against all controls, with drifting demand and
  component change.

Negative and null results are preserved, as in S6. No phase retunes
against its held-out seeds.

## Not in scope

- Real network access or live security tooling.
- Natural-language threat intelligence (the semantic proposer stays an
  optional verified proposer).
- Changes to the running historical process.
