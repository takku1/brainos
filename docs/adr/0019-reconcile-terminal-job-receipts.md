# 0019 Reconcile terminal governed receipts into interrupted activity state

Status: accepted; applies to legacy and concurrent activity recovery.

A fault-injection test reproduces process interruption after governed_job has
durably failed and charged an attempt, but before Activities updates its own
frontend record. Reconciliation previously visited only running governed jobs,
leaving this frontend permanently running. Both dispatch profiles exhibit it.

Use the existing governed receipt as the settlement authority. Reconciliation
aligns nonterminal frontend state with a failed or unknown governed outcome,
without executing work, charging again or rewriting a terminal frontend result.
Running orphan attempts still use the existing reconcile_job mechanism. Live
concurrent leases remain distinguishable from orphans; explicit fencing retains
its physical lease until the callback exits.

Reject reconstructing successful competence from an unrelated cached value:
successful frontend promotion and its governed receipt must already be in the
same Store transaction. Do not leave paid failed work stuck in running state,
refund it or resubmit it. Normal legacy dispatch/parity remains unchanged.

Qualify both profiles at the settlement/frontend cut, repeat reconciliation and
check zero remaining holds and preserved expenditure. The optional semantic
adapter links its already governed child receipt so interruption between parent
and child recovery can also be reconciled through existing owners, without a
model call or a new recovery controller.
