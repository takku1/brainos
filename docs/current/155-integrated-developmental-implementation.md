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
