# 0004: Rev3 activities execute through the existing Scheduler and kernel

Date: 2026-12-01. Status: accepted for the Phase 0 engineering slice.

Context: the supplied `BrainOS_Cumulative_Cognitive_Architecture_Rev3.html`
sections 04, 13 and 16 require distinct intentions, activities, bindings and
jobs. Doc 81 called an earlier Rev2-derived build plan "Rev3". Existing
Forest/Organization policies and periodic Cell ticks do not implement the
new concurrency object model. The current Scheduler.cells remains the sole
live worker registry. Frozen scientific runners must remain unchanged.

Decision: add a store-backed activity registry to Runtime as an opt-in path,
and bounded job dispatch to the existing Scheduler. Bindings own local working
state; cells own persistent competence. Handler inputs are immutable copies.
Staged parameter updates compare their base content version and commit in
the same transaction as binding state, job result and budget settlement.
Durable job admission/settlement belongs in the kernel governance module.
Restart can attach to an existing budget without issuing another allocation.

Only trusted registered staged-computation handlers are supported. No code
is loaded from job arguments and no hidden evaluator labels are passed in.
Interrupted running attempts become explicitly unknown and are conservatively
charged their reserved cap on reconciliation; they are never blindly retried.
Exactly-once receipts cover committed owned state, not arbitrary external
effects. Fresh execution requires an operation-bound permit and finite hold.

Alternatives: create another scheduler/population (duplicates authority);
turn each activity into a permanent cell (confuses competence with attempts);
replace Forest immediately (invalidates evidence before parity is established);
use the existing Scheduler with an opt-in activity contract (chosen).

Threat boundary: trusted setup registers callbacks; untrusted observations
are JSON data only. Principal, scope, deadline, operation identity, input
version and resource cap are checked before execution and promotion. Changed
idempotency arguments are refused. Reads are projections and never dispatch.
Stale commits fail and still pay for attempted compute. Callback isolation is
a programming contract, not a Python sandbox. No external connector is added.

Verification: independent activities interleave on one worker; local state
does not leak; stale updates reject; cancellation/retirement invalidate waiting
dependencies; budget refusals do no work; repeated jobs do not spend twice;
crashes before/after reserve and commit preserve ledger balance; interrupted
work stays unknown; observer count does not alter semantic state or events.
Use a deterministic standalone harness and serial/interleaved controls.

Scope boundary: no Forest migration, learned intent formation, phase routing,
homeostatic stability proof, or comparative intelligence benefit is implied.
Revisit after the engineering gates pass and a matched task-stream protocol
specifies the next developmental adapter. Rollback is disabling the opt-in
path; existing periodic scheduling and checkpoint formats remain supported.
