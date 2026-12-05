# 145 Purpose, drives, goals and intentions

Status: accepted vocabulary and bounded readout correction, 2026-12-03.
Decision: [ADR 0022](../adr/0022-intentions-are-explicit-commitments.md).
This clarifies existing owners; it does not add a motivational controller or
claim that the complete process below is implemented.

## Canonical meanings

| Term | Meaning | Example |
| --- | --- | --- |
| Purpose | Enduring, externally authorized mission, operationalized through versioned objectives and constraints | Protect the authorized environment |
| Drive | Contextual pressure or opportunity motivating consideration of cognitive work | An unfamiliar interface, disputed claim or uncovered relationship |
| Goal | Desired environmental or internal state with an evaluable outcome criterion | Obtain a verified explanation of permission inheritance |
| Intention | A selected, adopted commitment to pursue a goal; persists until resolved, withdrawn, superseded or invalidated | Commit to investigating inheritance within an agreed scope |
| Activity | An attempt to fulfill an intention, potentially involving several participants and jobs | Conduct the investigation and compare explanations |
| Action | A concrete operation within an attempt | Read a permission record or run an authorized probe |
| Competence | Acquired ability demonstrated under stated contexts, versions and qualification conditions | Reliably identify excessive access on unseen cases |
| Developmental objective | A goal concerning improvement of abilities, methods or organization | Acquire a reusable permission-analysis procedure |

`Objective` remains the existing general wording for a desired outcome. A
developmental objective is a kind of goal, not another permanent entity.
Historical `intent` fields retain their documented storage contracts.

Purpose supplies direction and constraints, not an unrestricted command to
pursue inferred benefits. Kernel `Purposes` records operator-authorized versions,
evaluation units, horizon and constraints; learners cannot authorize or revise
them. Enduring mission does not imply an immutable policy or infinite horizon.

A drive is not yet a goal; a goal is not yet an intention. Novelty and available
tools can motivate inquiry without an anomaly or known deficiency. Pressure
does not automatically justify expenditure: authority, feasibility, relevant
value and bounded exploration remain separate. Curiosity is not universal utility.

An intention need not originate inside a cell. An externally requested goal
becomes its intention when adopted. Conversely, selecting an action does not
demonstrate a persistent commitment. Record origin, adoption and action
allocation separately where known; leave missing provenance unknown.

## The broader process

**Endogenous Motivational Dynamics** names BrainOS's proposed synthesis for how
circumstances, retained understanding, capability affordances and purpose
generate and revise pursuits. It is not an established unified scientific
theory, a new software owner or a completed mechanism.

1. Observe entities, capabilities, relationships, outcomes and limitations.
2. Recognize pressures and opportunities with evidence and scope.
3. Form candidate goals and possible ways of pursuing them.
4. Arbitrate among feasible pursuits, including waiting, continuing or conserving.
5. Adopt selected commitments as intentions, with resolution/reconsideration
   conditions and selection provenance where actually known.
6. Conduct activities and actions through existing governed execution.
7. Evaluate outcomes and revise understanding, competence, goals and commitments.

**Endogenous goal formation** names step 3. **Motivational arbitration** names
the deliberation and commitment choice in steps 4–5. **Developmental drives**
are persistent pressures concerning improvement. **Purpose-directed developmental
cognition** describes the larger process. Candidate goals precede commitment;
generating candidates does not already establish intentions.

These responsibilities can be distributed without a global optimizer or a
total ranking of incomparable goals. Scheduler dispatch allocates execution;
choosing a runnable job is not itself motivational arbitration. A blocked job
does not prove withdrawal of its intention. Ending an activity does not prove
goal achievement.

Epistemic, instrumental, developmental, cooperative, organizational, maintenance
and regulatory are illustrative descriptions of commitments, not permanent
cell types, a fixed drive enum or a prescribed taxonomy.

Observing an IP inspection tool, for example, can raise questions about
addressing, reachability and who else can use it. A selected investigation can
become an intention; reading interface state is an action. Only verified
reusable performance establishes competence. Tool availability neither grants
permission to probe other machines nor requires a preassigned networking node.

## BDI and planning theory

BDI distinguishes beliefs about reality, desirable outcomes and intentions
that guide committed pursuit. Its commitment/reconsideration questions apply
here: an intention stabilizes subsequent reasoning rather than merely renaming
a desire or instantaneous choice. See [Rao and Georgeff, BDI Agents: From Theory
to Practice (1995)](https://cdn.aaai.org/ICMAS/1995/ICMAS95-042.pdf) and
[Bratman's Intention, Plans, and Practical Reason](https://web.stanford.edu/group/cslipublications/cslipublications/site/1575861925.shtml).

This is a partial lens, not a claim that BrainOS implements BDI or that
BDI-based systems cannot incorporate learning. BrainOS also aims to develop
representations, competencies and computational organization; that combined
objective requires implementation and experimental evidence beyond naming it.

## Actual code and compatibility

| Existing surface | Interpretation and limit |
| --- | --- |
| `kernel/purposes.py:Purposes` | Authorized operational purpose versions; a learner's goal cannot authorize itself |
| `cognition/development.py:DevelopmentLoop.measure` | Measures some developmental pressures; not a complete endogenous goal generator |
| `kernel/proposals.py:Proposal` | Candidate operation and requested resources; construction/validation is neither commitment nor execution |
| `cognition/activities.py:Activities.intention` | Existing commitment record with purpose/resolution wording; caller creation alone does not establish endogenous formation or complete adoption provenance |
| Activities, bindings and jobs | Attempts, participation and bounded operations with distinct lifetimes |
| `ecology/operational.py:record` | Descriptive projection; explicit `intention_id` links a commitment, never grants authority |
| `demo/observatory/intent.py:self.intent` | Legacy service-objective/allocation state; its name does not establish cell-level motivational autonomy |
| Goal-0 experiments | Scoped evidence for frozen tasks, not proof of this whole process |

The corrected operational readout no longer infers `intent` from
`selected_by="cell"`. Supplying an explicit bounded `intention_id` adds that
reference and populates the legacy textual `intent` projection, regardless of
who selected the current action. Without it, the existing default record shape
is preserved with `intent=None`: no commitment is evidenced by this projection.

This API does not resolve/authenticate references. Trusted callers obtain them
from the actual owner; an asserted ID is not proof of adoption, achievement,
competence, authorization or endogenous development. The demo does not invent
IDs from operator objective strings.

Saved `self.intent`, proposal schemas, Activities records and frozen experiments
are not renamed. Activities/Scheduler and the parallel execution/recovery work
are untouched. Future selection, adoption, reconsideration and outcome contracts
belong with existing owners; the glossary does not silently implement them.

## Verification

Regressions cover action choice without commitment, explicit commitment under
each action selector, malformed references and the unchanged default projection.
The prior automatic inference failed the new contract before correction.
The operational, consolidation-contract and compatibility-contract bundle
passed **46 tests in 1.768s**, exit 0. Correctness lint passed for both changed
source modules and the operational tests. Existing HTTP fixture socket
ResourceWarnings remain. No full-suite or motivational-intelligence qualification
is claimed by this terminology correction.
