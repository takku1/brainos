# 155 Integrated developmental implementation

Date: 2026-12-05. Working implementation ledger; baseline 2aa84c4 and doc 154.
The user's integrated-development directive is the acceptance scope. Existing
architecture, ADRs, inventory and evidence remain authoritative within scope.

## Dependency-ordered increments

| ID | Observable outcome | Owner / scope | Deciding checks | Dependency |
| --- | --- | --- | --- | --- |
| I1 | Measured capacity requests use existing comparative trials, with need/hypothesis/opportunity/outcome records | DevelopmentLoop, ForestDevelopment; Observatory adapter only | direct-bypass regression, trial continuation, checkpoint and budget/refusal tests | doc 154 audit |
| I2 | Objective admission/reconsideration and research queue remain consistent across failure/retry | Activities objective records, ResearchService; existing domain adapter | transactional retry, scope/version and result-driven follow-up integration | I1 stable checkpoint |
| I3 | O1 environment expansion and retained decisions execute through one generalist under an authorized profile | existing inquiry, instruments, knowledge, competence owners | isolated composed application, recovery, random/no-research controls | I2 |
| I4 | O2 learning publishes actual Forest competence with independent assessment | Forest, Activities, existing acquisition bindings | neural-versus-procedural attribution and matched learning controls | I3 |
| I5 | O3/O4 organization and cumulative effectiveness qualify under finite resources | DevelopmentLoop, Directory, DevelopmentalMemory, lifecycle | independent lifetime controls and negative cases | I4 |

One inline implementation owner controls coupled changes; no parallel source
writers. Existing mechanisms are ADOPT/EXTEND; the direct measured widening
actuator is REPLACE; DRCF is DEFER. No phase is qualified by this ledger.

## Repository implementation reconciliation

Source inventory at this artifact: 76 modules (49 active-core, five integration
candidates, seven optional capabilities, 15 experimental controls); demo inventory
100 modules (39 environment, 13 integration candidates, 42 experimental controls,
two optional capabilities, four rejected). `tools/architecture.py reach --json`
is retained in `results/module-reachability.json`; it is import reachability,
not evidence of execution. Full classification and boundary checks are enforced
by `tests/test_architecture.py`. Historical findings in doc 129 and accepted
ADRs are not rewritten as contemporary execution evidence.

| Operational mechanism | Authoritative owner / evidence boundary | Current integration and remaining consolidation |
| --- | --- | --- |
| Purpose / authority | Purposes, Authority; versioned authorization | Domain acquisition binds the existing authorized purpose; Observatory mission text alone is not authority. No descendant grants itself purpose revision. |
| Resource admission / settlement | Budgets; governed, governed_job, spending | Existing source owners admit and settle attempts. R7 interruption checks remain required on each composed path; diagnostic loss does not convert different resource units into utility. |
| Cells / competence | Forest weights; ForestCell version bridge | Actual weights/version guard Activities; mirror descriptions are display metadata. S3 private waves remain native Forest execution. |
| Jobs / dispatch | Activities, Scheduler | Serial reference and explicit concurrent profile coexist as different strategies. No new dispatcher was added. Cancellation and commit fencing remain in Activities. |
| Objectives / commitments | Activities with ObjectiveRecords | Exact revisions now bind ResearchService admission, pre-acquisition and publication. Dependencies gate resolution. Broader autonomous proposal policy remains incomplete. |
| Research / retained knowledge | ResearchService, KnowledgeBase | Existing queue, evidence epochs and retained results stay authoritative. Bound consumers invalidate independently. Domain adapter admission now commits atomically; validation summaries remain labeled observations. |
| Instruments / procedural capabilities | Instruments, SkillRegistry, SkillExecutor and qualified S6 owners | Opt-in acquisition uses governed observations and retained skill bindings. Unsupported representations stay explicit. The current estate is a bounded simulation, not realistic semantic cyber competence. |
| Research-informed neural learning | Forest; receipt-backed LearnedContexts data adapter | Verified samples can rehearse actual weights, with separate held-out inputs and competence versions. Current fixed rehearsal allocation and unknown agenda value are not a qualified purpose optimizer. |
| Developmental diagnosis / opportunities | DevelopmentLoop | Integrated records separate observations, unresolved hypotheses and trial evidence. Fixed library controls keep their original records. Full compatible cost/horizon utility remains open. |
| Structural evaluation / adoption | Organization trial, ForestDevelopment promotion | Trained continuation survives rejected interventions; attempts are paid. Measured router direct widening is retired. Trial acceptance does not imply publication. |
| Responsibility routing | core ResponsibilityRouter; ForestWorld adapter | Routes exposure and records demand-related observations. Pending outgoing trials are protected. Eligible-opportunity fairness and recurring responsibility discovery still need qualification. |
| Consultation / transport | Directory, Exchange, Medium, EdgeAdapter | Transport and evidence independence are distinct from interpretation and learning. Directory remains an integration candidate; no forced relationship activation or retired-ID reuse was added. |
| Retention / recall | DevelopmentalMemory and typed knowledge/competence owners | Versioned evidence remains with its owners. H4/recall evidence does not establish live qualification; one universal knowledge store is rejected. |
| Lifecycle / persistence | Forest population, Lifecycle, Store recovery and existing Observatory cut | Existing checkpoint ownership remains. New need observations and research bindings use those snapshots, not a second recovery layer. Plain historical mirror counters are not lifetime neural experience. |
| Concepts / inquiry / model selection | ConceptRefiner, inquiry/modelset owners | Existing capability mechanisms remain available; not all execute on the live path. The observation/reference heuristic is not proof of learned conceptual agenda formation. |
| Plato's Key / DRCF | existing latent/semantic mechanisms; deferred DRCF framework | No central identity node, oscillator or consensus hub added. Existing experimental classification and negative evidence stand. |
| Observatory | readouts/workbench and existing JavaScript views | Pure committed-state projections; new diagnostics display blocked and unmeasured states. Environment-specific adapters still contain logic to move into existing core owners in later O1 slices. |

The preserved run's actual enabled/executing evidence remains doc 154's dated
capture. An opt-in composed test does not silently upgrade that run's status.
Remaining experimental controls, rejected directions and compatibility paths
remain in the inventory until their named parity/qualification removal gates
are met; they are not bulk-deleted based on superficial code similarity.

## I1 design and boundaries

ADR 0030 retires the measured-profile direct widening branch after regression
coverage. Router requests are observations, not adopted interventions. The core
trial already compares against trained continuation. Expose actual before/after
loss and attempted compute while retaining unknown calibrated net value.

Need observations and diagnostic results are bounded and checkpointed through
ForestDevelopment. They neither create cells nor grant execution authority.
Fresh core measurements determine which hypotheses have evaluable candidates.
An exhausted diagnostic/trial reserve must expose its stage and refusal rather
than imply that no opportunities exist. Preserve existing reserve and acceptance
rules; unknown costs/benefits are never filled with fabricated zeros.

Cold review: direct router growth cannot certify capacity; equal training epochs
are not necessarily equal FLOPs for unequal models. Report actual costs and
retain scientific matching as a separate gate. Do not advertise current loss
screening as full purpose/horizon economic qualification. Domain-independent
records and decisions belong in src; the app reports observations and outcomes.

## Operational deployment

Implementation commits do not deploy. Preserve the current run; incompatible
experiments use isolated state. A later deployment requires explicit operator
authorization, a verified committed checkpoint and rollback target, then checks
of run identity, conservation, pending terminal progress and loaded behavior.
No restart or experimental activation is authorized merely by this ledger.

## I2 admission and revision contract

Extend ResearchService with objective-bound admission using its existing queue
and Activities' exact goal revision/intention records. Admission must roll back
queue policy state if intention creation fails. Before acquisition and before
publication, revalidate each bound waiter separately; one obsolete objective
must not cancel a coalesced valid waiter. Old unbound validation research keeps
its existing semantics. Rebind the Activities owner when reconstructing the
existing FrameworkServices composition, never persist Python owner objects.

The domain adapter must transact objective creation, queued request, descriptor
and its checkpointed policy state together, restoring in-memory owners on
failure. Paid retrieval must not run inside a rollbackable admission transaction.
Cached retrieval remains an explicit governed operation. Resolving an objective
must obey its hard prerequisites just as pursuing it does (doc 151); a matching
outcome string cannot bypass blocked dependencies. These are extensions of ADR
0028, not a new objective controller or research service.

## I1 executed result

Measured operation now enables the integrated record path in DevelopmentLoop;
historical/default library callers retain their old entry shape and policy.
Router requests create bounded, idempotent, checkpointed need observations in
ForestDevelopment and do not mutate Forest capacity. Fresh core diagnosis
reproduces or dismisses the observation. Reserve refusal records admission,
diagnosis, comparative-evaluation or promotion stage and preserves the need.
The Observatory projects these actual records. Capacity-only trials no longer
consume population slots, while persistence and reserve checks remain binding.

Forty-six development-loop, valuation, ForestDevelopment, measured-demo and
architecture checks pass through the project environment, including the three
new regressions that failed before implementation. Ruff and diff checks pass.
No live deployment or full lifetime utility qualification is claimed. Current
trial screening still uses independent diagnostic loss against trained
continuation; full-cost purpose/horizon net value is explicitly unknown.

## I2 executed result

ResearchService now admits objective-bound questions through the existing
Activities owner, adopts exact-revision intentions and checkpoints bindings in
its existing queue state. Waiters are individually revalidated before paid
acquisition and publication. Stale waiters terminate without cancelling a valid
coalesced requester; spent acquisition remains charged if all commitments become
stale during work. Retries preserve one commitment. Cached retrieval is refused
inside rollbackable admission transactions and remains governed outside them.

The domain adapter transacts objective admission, descriptors and saved policy
state, restoring its in-memory owners on failure. It no longer separately
queues research before adoption. Goal resolution now checks hard prerequisites.
The composed live-domain, epistemic, temporal, Activities, objective and
architecture bundle passes 82 tests; the final core bundle passes 17 tests,
including added cached-retrieval/idempotent-restore cases. Ruff passes.
The existing subprocess entry check serves the original UI in isolated state.
No live historical run was changed. This improves O1 integration, not autonomous
agenda/value qualification or O2-O4 scientific acceptance.

## Committed-state diagnostics and Population fix

The existing Development view now renders the core need observations,
hypotheses, opportunities, measured control/candidate loss, attempted compute
and unknown lifetime value. Windows show their stage and actual refusal reason.
An exhausted diagnosis is not described as absence of need. Trial acceptance
and trusted publication are separate statuses; refused publication clears the
adopted-change display and retains the trial evidence.

Eight shipped-JavaScript behavior checks pass, and a 36-test isolated bundle
covers ForestDevelopment, measured composition, objective research, architecture
and the JavaScript wrapper. Browser visual inspection was unavailable because
the browser access host is unavailable. No visual acceptance is asserted.

The Population specialization selector bug is separately reproduced and fixed:
the view hid `canvaswrap`, which also owns its mode selector and legend. Only
the graph canvas is now hidden in specialization mode. A regression executes
three round trips through the actual handlers. The default server serves the
corrected static script; a browser refresh suffices without server restart.
The small Population fix is also committed on main as 8664f04.

Concurrent residual-depth edits appeared in the shared checkout during this
increment. Final verification uses `codex/integrated-development` in
`results/integrated-development-worktree`, based on 4a08316. Only this
consolidation change set was transferred; concurrent neural/topology edits were
preserved in the original checkout and are outside this artifact's evidence.
The first two consolidation commits are already on main (4da1828, 4a08316).
Merging the remaining diagnostics requires reconciliation with the other active
writer, not overwriting or staging that writer's uncommitted files.

## Combined consolidation verification

Artifact: `0c6c89266f15b119edc9d523e3613cc98d157c7a` on
`codex/integrated-development`. Python source, shipped JavaScript and tests
remained unchanged throughout the deciding run; subsequent edits are this
evidence record and reconciliation of stale architecture prose.

With the existing project environment and `PYTHONPATH` explicitly selecting
this worktree's `src` and repository root:

```text
Z:\brainos\.venv\Scripts\python.exe -m unittest discover -s tests -q
Ran 1199 tests in 748.436s
OK
exit 0
```

Log: `results/consolidation-full-suite.log` inside this worktree. No skipped
tests or import failures are reported. ResourceWarnings for socket/file cleanup
remain visible; this scope does not claim those warnings were repaired.
Ruff and diff checks pass. The suite includes the existing recovery/concurrency,
ownership, semantic contract and architecture checks plus the new integration
and UI regressions. Test success establishes this engineering artifact, not
O1-O4 scientific qualification, physical-compute accuracy or layer-two neural
compatibility. That second agent's changing source is outside this artifact.

The operator stopped `py demo/observatory_server.py` during verification. It
was left stopped; its saved state was not reset or migrated. Restart and
cognitive-profile activation remain separate from these source commits.

## Bounded diagnosis and health integration increment

ADR 0034 addresses the post-consolidation diagnosis-budget failure. Integrated
DevelopmentLoop evaluates one fresh cell, pair or removal unit per window,
persists scan position through ForestDevelopment, and advances past interrupted
units. Unexamined needs are not marked absent. Private removal investigations
restore state even on interruption; costs remain spent. The existing reserve,
publication and comparison boundaries remain in force. An individually expensive
unit may still be unaffordable: interruption is explicitly inconclusive.

Population-growth deferral no longer shuts down all development. It restricts
the population cap to the current live count while bounded diagnosis and other
operations remain subject to ordinary budget admission and comparative trials.

The existing organism regulation loop hands committed campaign-stagnation and
idle-owner observations to ForestDevelopment at the development cadence.
Health shows those actual need records, including pending and blocked states.
This is a recognition-to-diagnosis handoff, not a completed corrective-objective
or homeostasis qualification. Objective formation, research-backed alternative
selection, retention management and communication rediscovery still require
their dependency-ordered integration and independent evaluation.

Recent refusal warnings now use events within the displayed observation window;
lifetime skip totals are separate. Input-mask variance no longer certifies
functional redundancy. Reserve-depletion outcome text states its units and
downward direction; before/after regulatory outcomes are explicitly observational,
with causal benefit unknown. Missing subsequent observations cannot certify
recovery. Historical controls and frozen evidence are preserved.

Verification in isolated state: 60 combined health/development/Observatory
regressions and a separate 32-test development/memory/recovery bundle passed
(overlapping scopes, not an additive suite count). Node's eight shipped-script
behavior tests passed. Full isolated regression: **1,206 tests OK in 715.122s**,
exit 0, log `results/health-integration-full-suite.log`. Existing socket/file
ResourceWarnings remain; they are not test failures or repaired by this scope.
No live restart, funding change or state migration is included.

A bounded reproduction meters prediction and training with the same native
parameter-sample convention: eight 4-128-1 cells, four responsibilities per
cell, ten probe rows, 44 windows with a 400,000-unit ceiling each, identical
initial weights and observations. Exhaustive diagnosis completes 0/44 passes
and spends 17,346,120 units; rotating diagnosis completes 44/44 units and spends
7,420,800. These are different diagnostic scopes: a completed unit is not a
completed population pass. The result verifies progress within the same budget
envelope, not improved purpose utility, live recovery or scientific homeostasis.
Local output: `results/bounded-diagnosis-reproduction.json`.

Chili Crisp local preflight succeeds; Linux/cgroup enforcement is unavailable
on this Windows host. A separate protected benchmark and correctness contract
were pinned before proposing a CPU-only mean-hoisting candidate. Baseline
source hash `c0dec7f7892bdddffe67fe7adc1b58cbda2814b7fa832cff7fd05bef62a74c03`;
three-run median wall time 3.704s, sampled CPU 3.578125s, sampled peak RSS
26,222,592 bytes. The one-generation session stopped at its declared 300-second
wall budget before candidate submission ran. No candidate was measured, accepted
or integrated; baseline retention is unchanged. This is an inconclusive
optimization attempt, not evidence of a speedup. Local plan, pinned source,
research and STOPPED record are under `results/chili-diagnosis/`; lineage
`63d4ffb5e38446ffb490b4634c38b95b`. BrainOS operating budgets were untouched.

## Combined topology and health integration

The closed-out topology agent's source was captured with file hashes, committed
as `9c82529`, reconciled with `f783bfa`, and merged into the same history at
`d05892b`. The combined source preserves bounded diagnostic rotation and health
handoffs alongside dense second hidden layers, residual/parallel paths, native
prediction metering, matched candidate envelopes, independent confirmation,
governed architecture transitions, delegation expiry, checkpoint validation
and actual-layer Observatory rendering.

The integration found and reproduced a moved global guard that again deferred
all development under growth deferral. The merged path expires delegations
first, then allows admitted bounded development with the population cap held at
the live count. The delegation regression now checks that combined contract,
including owner restoration and resource conservation, per ADR 0034.

The combined focused bundle passes 77 Python tests; all ten shipped-script UI
fixtures pass, including comparison tables and dense/parallel/skip rendering.
Changed Python files pass Ruff and diff checks. The deterministic nine-case
runner produces seven comparisons, zero structural adoptions and balanced
budgets throughout (`results/holistic-topology-comparison.json`). Continuation
winning is retained evidence, not a failure requiring forced development.
This verifies engineering wiring, not lifetime value or greater-depth advantage.

Full combined regression at `d05892b`: **1,231 tests OK in 591.144s**, exit 0,
using the repository virtual environment and isolated source path. Log:
`results/holistic-full-suite.log`; source-tree identities and individual checks:
`results/holistic-verification.json`. No failures or skips are reported. Existing
socket/file ResourceWarnings remain outside this repair scope. Final ledger
updates change documentation only; the checked source is unchanged.
Source integration does not restart the historical demo, alter its database or
grant new live authority. Earlier counts retain their original artifact scope.

An additional isolated application check follows the server's authoritative
in-store recovery-cut sequence with domain research enabled: 80 cycles, close,
cold open/recover, then 16 more cycles. Model digests/competence versions,
diagnostic cursor, comparison policy, health-need identities and retained domain
knowledge survive recovery; continued operation remains fault-free and budget
balanced. Output: `results/holistic-recovery-check.json`. An initial harness that
saved only a named JSON checkpoint and reopened domain instruments before any
authoritative cut was refused by the instrument funding-identity guard; it is
not counted as a successful server recovery or an implementation repair.

## Unified backlog and minimal-origin composition

ADR 0035 extends the existing application composition, not the architecture.
The consolidated dependency order retains the existing acceptance contracts:

| Stage | Existing roadmap | Current delivery boundary / next acceptance |
| --- | --- | --- |
| Converge execution and configuration | R1-R8, I1-I2 | Combined source verified; explicit named profile and compatibility/recovery checks added. Broader ownership guarantees remain governed by the architecture contract. |
| Developmental homeostasis | I1-I3, O1 | Health observations reach bounded diagnosis. Corrective objectives and independently measured recovery remain incomplete. |
| Autonomous epistemic development | I3, O1 | Receipt-backed acquisition and research-derived follow-ups execute. Same-application random/no-research controls now exist. Purpose-value agenda superiority remains unqualified. |
| Research-informed neural learning | I4, O2 | Forest rehearses verified samples; topology alternatives share the existing owner. Neural/procedural attribution, retention and matched O2 qualification remain. |
| Consultation and organizational knowledge | I5, H2/H4 | Compose Directory/Exchange/DevelopmentalMemory with independently credited purpose outcomes; no forced relationships. |
| Recursive organization | I5, O3 | Compare internal adaptation, continuation and external differentiation; independently developing descendants and negative/null cases remain acceptance requirements. |
| Lifetime effectiveness | I5, O4 | Freeze controls and held-out protocol before cumulative utility, retention/reacquisition and changing-demand evaluation. |
| Collective identity | deferred DRCF | O1-O4 prerequisites and existing negative findings remain binding. |

### Explicit runnable generalist

`minimal-origin-v1` requires one founder, the procedural cyber environment,
measured development, dynamic relationships, serial Activities and comparative
topology development. It activates receipt-backed domain acquisition through
FrameworkServices; budget fractions, income, reserve cap, trial ceilings and
acceptance criteria are not increased. Actual settings and agenda are visible
in Observatory configuration and the overview. It remains a bounded write-rule
environment with numerical rehearsal, not general semantic cyber understanding.

Example for a **new isolated directory**, not the preserved live run:

```powershell
py demo/observatory_server.py --integration-profile minimal-origin-v1 --work-dir results/minimal-origin-example
```

Optional fresh-run controls: `--research-policy random` or
`--research-policy no-research`. Omitting that flag on resume preserves the
saved control. Established unnamed runs are refused rather than migrated;
incompatible checkpoint composition, missing agenda, or mismatched seeds are
rejected before rebuilding current owners. Legacy reset/replay controls are
explicitly unsupported for named profiles; use a distinct isolated directory.
Old unprofiled checkpoints retain their original semantics.

DomainLearning owns the agenda record inside its existing state. The original
observed-demand/depth heuristic remains labeled a heuristic, with unknown gain.
Named-profile randomization uses a persisted declared seed rather than a random
budget identity. A no-research generalist still pays for observations and reports
abstention separately from correctness. Controls cannot switch after operation
begins. Activities and ResearchService retain admission and objective authority.

### First development baseline

`tools/minimal_origin_compare.py` executes all three arms through the same
Observatory Engine, with equal initial resources, income ceilings and horizons;
actual expenditure can differ. It records purpose outcomes, trace, resources,
verified retention, source hashes and failures. It is development evidence,
not a frozen held-out O1 qualification protocol.

At seed 1001 over 48 cycles, observed-demand and random each form two acquisition
objectives and retain two verified results, spending 1,800,954 native research
units. No-research acquires none. All arms observe eight operational events and
abstain on all eight: **no purpose advantage is established**. All budget audits
balance. Output: `results/minimal-origin-baseline.json`. Retention counts do not
substitute for intelligence or justify declaring O1 complete. A separately
recorded 96-cycle development horizon keeps the same policies and limits;
the short null result is preserved.

At the same development seed over 96 cycles, observed-demand makes two correct
decisions and abstains on fourteen; random makes one correct decision and
abstains on fifteen; no-research abstains on all sixteen. Neither research arm
records a wrong decision in this case. Each retains four verified results and
all budget audits balance. Output: `results/minimal-origin-baseline-96.json`.
This demonstrates that acquisition can reach independently evaluated operational
use within the composed generalist. One seed and sixteen events per arm do not
establish agenda superiority, lifetime value or O1 qualification. Most demand
remains unserved; coverage and useful research selection remain unresolved.

Source inspection and the 48 event traces at the longer horizon expose a
qualification limit: LiveEstate currently samples components uniformly, and
OriginEstate's integration lane uses three exact-declaration rule primitives.
It does not yet implement doc 149's drifting demand/risk or operational
cross-component dependencies. That bounded environment remains a useful
engineering control. Do not infer general research-policy superiority or
economically useful organization from it; environment coverage and independently
evaluated purpose-directed selection are the next O1 qualification dependencies.

Verification of this increment: **1,239 Python tests OK in 804.628s**, exit 0,
and all eleven Observatory JavaScript fixtures pass. The focused profile/domain/
checkpoint/architecture bundle passes 43 tests. Ruff and diff checks pass.
Implementation file hashes in `results/minimal-origin-source-identity.json`
remain unchanged through the full run; log `results/minimal-origin-full-suite.log`.
Existing socket/file ResourceWarnings remain outside this scope. No live
activation, reset, migration or scientific qualification is included. New
untracked ACF research artifacts in the shared checkout are outside this change.
