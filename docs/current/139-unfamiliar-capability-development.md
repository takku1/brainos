# 139 Unfamiliar-capability development (S6 preparation)

Status: requirements and experimental design, now with an executable bounded
engineering loop in [143](143-relational-capability-acquisition.md); **S6
comparative qualification remains incomplete**. The owner prioritizes this over further harmonic work while
allowing isolated collective-computation experiments to continue. Complete
[S5](138-adaptive-instrumentation.md) qualification first. Do not infer S6
success from its positive instrumentation result.

## Required causal transition

The target is a change in what a learner can independently do. A receipt,
retrieved document, correct verbal explanation or successful source lookup does
not establish competence. A retained answer cache is a serious control, not
evidence of conceptual acquisition merely because the cache has a new name.

| Requirement | Evidence to inspect |
| --- | --- |
| Encounter without anomaly or supplied question | Initial raw entity/tool observations, learner state and the generated investigation record |
| Recognize a deficiency | Explicit incompatible explanations or uncovered actions; no reward/truth label supplied to the proposal mechanism |
| Choose investigation | All available observations/sources with costs, scored alternatives, selected probe and applicable authority |
| Acquire information | Actual content/observations, event/configuration versions, receipts, provenance roots and source applicability |
| Form concepts | Learned relational distinctions or a reusable representation, with a raw-observation alternative and an interaction counterexample |
| Acquire competence | A bounded executable policy represented as data over trusted operations; successful later tasks before consulting the source/model again |
| Independently qualify | Unseen structural/compositional cases and an evaluator that does not reuse the learner's prediction function |
| Retain and communicate | Existing knowledge/artifact/Exchange owners; independent recipient outcome with and without delivery, not delivery counts |
| Govern the entire loop | Purpose/authority revalidation, paid failures, S2 witnesses, empty-model handling, recovery and unchanged default parity |

Information, concept formation, borrowed proposals, demonstrated competence and
retained capability must have distinct records and ablations. Report both total
acquisition/retention/retrieval cost and later performance. Access to a semantic
provider must be removed during independent competence qualification. Account
for pretrained knowledge rather than attributing it to BrainOS acquisition.

## Controls and leakage boundaries

Use strong fixed-instrumentation, raw-context, ordinary-cache, no-retention,
supplied-workflow and matched-cost challenge controls. Every arm gets the same
authorized tool/source interface and learning opportunities. A raw control must
retain the full information available to the candidate; do not hide useful
metadata from it or force exact-key matching when a conventional learner can
generalize. Fixed controls may reinvest selection savings. No-retention must
reset all relevant acquired state, not just remove a visible cache while leaving
the policy or model weights intact.

Freeze models, prompts, sources, worlds, splits, prices, failure handling,
endpoints, intervals and the primary control comparison before evaluation.
Specify all states reachable by a learner, including persistent artifacts and
recipient state. Do not use evaluation outcomes to select representations or
questions. Renamed entities alone are insufficient; include interactions,
new combinations and cases where available tools cannot identify a property.

Use existing Activities/Scheduler/Exchange owners for concurrent investigation
and challenge. If overlapping bindings need per-cell capacity, extend Activities
explicitly; a second research controller or unpriced worker pool is excluded.

## Candidate real execution substrate

An isolated SQLite estate is a candidate, rather than another four-channel
prediction fixture. Inspection supplies ordinary entity/column/row data;
controlled probes return actual database outcomes. Opaque generated names must
not encode their function. Candidate relational structure must be inferred from
observations and evidence, not passed as a named security-domain decomposition.
No arbitrary SQL from documents or models may execute. Trusted setup owns a
bounded operation interface and the evaluator's private construction.

The independent oracle should execute SQLite constraints rather than call the
same predicate interpreter that produced a learned policy. Inspect learned
policies on new relational combinations, not just new table/row names. Strong
controls must be allowed any equally authorized catalog information; if ordinary
catalog inspection or a supplied workflow solves the task more economically,
publish that negative result instead of suppressing the baseline.

Primary sources checked for substrate feasibility:
[SQLite foreign keys](https://www.sqlite.org/foreignkeys.html),
[table constraints](https://www.sqlite.org/lang_createtable.html) and
[PRAGMA behavior](https://www.sqlite.org/pragma.html).
Enforcement state must be read back, not inferred from issuing a PRAGMA; unknown
PRAGMAs can be ignored. These sources establish SQLite behavior, not evidence
that BrainOS has acquired a capability. A semantic model already knowing SQL is
borrowed expertise, not discovery of SQLite by BrainOS.

## Open design decisions before freezing

Doc 127 Q1 is now resolved by the owner: a local model-assisted arm alongside
a structural-only arm, with direct-semantic, ordinary semantic-cache,
no-retention and developmental controls. Adaptive consultation is secondary
unless it can be evaluated without confounding the primary experiment.
Provisional runtime: Ollama `qwen3.8:27b`, Q4_K_M, 8192 context, loopback endpoint,
external API cap $0. [ADR 0017](../adr/0017-governed-semantic-proposal-capability.md)
records the capability decision. The checkpoint/runtime and engineering pilot
are now verified in doc 140; that engineering pin is not a completed S6
comparative evaluation. Doc 142 adds the opt-in concurrent activity adapter and
nested-call recovery needed before attaching long semantic investigations.

The current scalar-affine S3 model family must not be mislabeled as a general
relational learner. If the real execution substrate needs a finite relational
consistency adapter, define and test that exact extension alongside existing
model-set semantics. Supplied predicate grammar is an inductive bias and must
be disclosed. It cannot by itself prove open-world semantic concept generation.

Likewise, if adaptive/fixed utilities already include selection expenditure,
subtracting selection cost again in a metacognitive valuation double-counts it.
An eventual activation decision must compare common continuations and net costs
once. S5's null result motivates that experiment; it does not qualify a learned
activation rule.

Next deliverable: an executable authorized environment/control slice and a
frozen protocol that resolves these boundaries before the S6 evaluation.

## Executed substrate checkpoint

`demo/unfamiliar_estate.py` now supplies actual isolated SQLite catalog/schema
observations, rollback probes and version-fenced governed internal writes.
Opaque names and the initial catalog do not encode the fixture mechanism.
Raw schema/configuration is deliberately available to every control as ordinary
data; a full arm cannot claim discovery by withholding that data from baselines.
The independent evaluator uses a separate SQLite connection, not the learner's
prediction code. Failed constraints retain attempted expenditure; concurrent
writes have one revision winner; authority changes prevent commit.

Nine substrate tests plus thirteen S5 source tests passed (22 total). They
exercise pair interactions and SQLite null behavior, unchanged state after
probes, atomic writes/replay, paid failures, concurrent admission, rejected
connection-configuration changes and a 180-case actual-SQL oracle grid.
This original checkpoint qualified the execution substrate. Doc 143 subsequently
connects finite learning, S2 admission, qualification and retained recipient
competence in a bounded engineering composition. The frozen comparative study,
strong controls, documentary evidence and whole-loop recovery remain open.
