# 142 Concurrent staged activities and semantic-call recovery

Date: 2026-12-03. Status: opt-in engineering implementation. The default
execution profile remains serialized. This is Gate 1 preparation for S6,
not an acquired-competence result or live Observatory migration.

## Implementation and ownership

`Runtime.open_activities(..., concurrent=True, workers=4, cell_capacity=1,
read_only=())` configures the existing Activities/Scheduler owners. The
immutable profile is retained in Store and must match on reopen. Unresolved
legacy jobs prevent activation; activate at a quiescent restart. No new
controller, funding pool or persistent worker scheduler is introduced.

Activities snapshots immutable inputs under the Store mutex, runs trusted
handlers outside it, and revalidates competence, handler identity, binding
state and activity generation inside governed promotion. Workers from one
activity can overlap. Capacity applies across bindings and local Activities
instances; a binding has at most one executing job. Parameter writers occupy
the whole cell; declared read-only operations may share its configured
capacity, but cannot publish changed competence parameters. This declaration
does not authorize estate writes or sandbox arbitrary host callbacks.

Scheduler dispatches bounded waves through its existing job interface.
Periodic ticks skip cells holding activity leases without changing their
deadlines or spending their tick cost. Transient leases disappear on process
death; restart restores durable records, not fictional live threads.

`SemanticProposer.activity_handler()` links the admitted parent activity to
its governed semantic child. Its recovery hook settles interrupted child
reservations without model access or output delivery. Restore the trusted
adapter, with access closed, before reconciliation; removing the adapter
does not magically recover its nested liabilities. A terminal parent receipt
and link survive frontend reclamation. No unknown inference is resubmitted.

## Counterexamples and repairs

The baseline probe reproduced Store-wide serialization even across separate
activities. The opt-in probe allows a second cell to finish while the first
handler waits; both retain their charges and balanced ledger. Artifacts:
`results/main-consolidation/activity-independent-serialization-baseline.json`,
`activity-concurrent-independent.json`, and `activity-concurrent-joint.json`.

A nested-call crash originally left the child reservation held after parent
recovery (`semantic-activity-recovery-baseline.json`). Explicit receipt linkage
and owner recovery now settle both. Another injected cut exposed a failed
kernel receipt with a running frontend record. Reconciliation now repairs that
gap in both legacy and concurrent profiles, preserving monotonic terminal
outcomes and expenditure. Decisions: ADRs 0018 and 0019.

## Verification and limits

The focused bundle passed **72 tests in 5.370s**, including capacity/exclusivity,
duplicate dispatch, dependency joins, unavailable funding, stale promotion,
handler replacement, suspension, detach, live reconciliation, restart/profile
mismatch, peer access closure, and four physical process-death scenarios
(two concurrent-activity cuts and two nested-semantic cuts). Semantic bridge
tests use a fake provider and actual SQLite observations, not fresh inference.

Default parity passed **120 cycles**, population **3**, digest
`d563c22e8301725a`. Full unittest discovery passed **1,034 tests in 317.485s**,
exit 0. Observatory recovery passed **24/24** isolated trials, zero skipped or
failed. The latest adjacent organizational/research-fixture checks also passed
**31 tests in 6.045s**. Existing socket ResourceWarnings remain.

Artifacts under `results/main-consolidation/` use the prefix
`concurrent-activities-`: `full-suite.log`, `recovery.json`, `parity.json`,
`adjacent-tests.log`, `source.json`, `source.zip` and `acceptance.json`.
Activity sources were captured during the regression and unchanged through its
completion; this is not a claim of a complete pre-run frozen repository.
Another session changed organizational/research files during qualification;
the separate adjacent check covers their later state. Source changes here
remain working-tree changes, not a committed release or live migration.

Fresh concurrent interleavings are not promised bit-identical. Cell capacity
counts executing handlers, not accelerator utilization or physical FLOPs.
The independent evaluation gate must still close every direct and indirect
provider route. This change does not establish concept acquisition, retained
executable skills, transfer, S6 matched-control success, or complete S9.

## Next ordered gate

Continue doc 139's S6 loop: typed proposals, actual evidence and counterexamples,
independent qualification, retained executable competence and recipient reuse.
Freeze comparative arms before evaluation; preserve structural, direct,
cache, no-retention and developmental controls. Model outputs remain untrusted.
Gate 3 organizational mechanisms in doc 141 remain separate until S6 works.
