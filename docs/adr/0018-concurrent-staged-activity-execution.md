# 0018 Concurrent staged activity execution

Status: accepted for opt-in S6 engineering; legacy dispatch remains the default.

## Context and decision

The standalone probes reproduce Store-wide serialization of separate cells and
activities. Activities also assumes one running job per activity, while Scheduler
reconciles running jobs before each dispatch. Simply removing the Store mutex
would therefore introduce lifecycle and recovery races.

Extend the existing Activities and Scheduler owners with an explicit concurrent
profile. Do not create a separate model worker controller. Use the same
governed_job admission, settlement and promotion path for all staged jobs.
Legacy callers retain their serialized execution and journal behavior.

Trusted setup declares a bounded worker count, cell capacity and operation names
that do not write competence parameters. Persist that immutable configuration
under Activities in the existing Store. Reopening must match it; activating it
over an unresolved legacy job graph refuses. Runtime supplies no new funding.
Store-backed state already belongs to the captured DB; transient execution
leases are not restored as if work were still running after process death.

Leases enforce cell capacity across bindings, one active job per binding and
no duplicate execution of a job. Parameter-writing handlers require exclusive
cell capacity. Declared read-only handlers may overlap across different bindings
up to capacity but cannot promote changed parameters. The Store owns shared
lease bookkeeping for local instances; no lease wait holds the Store mutex.
Capacity counts concurrent handlers, not FLOPs or physical GPU utilization.

Snapshot inputs briefly under the Store mutex, compute outside it, and revalidate
handler identity, binding, cell competence and activity generation before
promotion. All publication remains inside the existing governed transaction.
Suspension/cancellation changes the activity generation and fences stale work.
Multiple cells may contribute to one activity; it becomes terminal only when all
jobs are terminal. Shared dependencies remain immutable and are not duplicated.

The existing Scheduler dispatches bounded waves using its configured worker
limit. Running local leases are not classified as crash orphans. Explicit
fencing may settle a live attempt unknown, but it cannot release its physical
lease before the callback exits or rewrite its terminal outcome later. On restart
there are no live local leases: reconcile admitted orphan jobs once and never
resubmit an unknown model call. Reclamation refuses while a handler still owns
an activity lease.

Concurrent-profile periodic ticks skip leased cells without spending or changing
their original deadlines; other due cells may run. Scheduler registry and native
tick mutations share the Store boundary with staged publication. This does not
make arbitrary host callbacks or externally mutated Python objects a sandbox.

## Alternatives and limits

Keeping global serialization preserves correctness but prevents useful overlap.
Removing only the mutex leaves unsafe activity/recovery assumptions intact.
A second LLM scheduler duplicates ownership and funding; reject it. Unbounded
threads and optimistic concurrent parameter writers are also excluded.

This profile does not guarantee identical fresh thread interleavings under
resource contention. Preserve recorded evidence, per-job causal versions and
replayable inputs. Deterministic fixtures must compare resulting values and
expenditure, rather than relabeling wall-clock/journal interleaving as identical.
No live Observatory profile is migrated or enabled by this change.

## Qualification

Before integration, test independent and shared-activity overlap, per-cell and
per-binding limits, duplicate dispatch, dependency joins, unfunded work,
read-only violations, handler replacement, suspension/retirement races, explicit
fencing, restart/profile mismatch, physical process death and preserved charges.
Verify legacy tests and the 120-cycle default parity digest. S6 capability
acquisition and whole model-disconnected evaluation remain separate gates.
