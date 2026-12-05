# Rev3 architecture reconciliation and execution consolidation

The architecture input is the root
`BrainOS_Cumulative_Cognitive_Architecture_Rev3.html`, particularly sections
04, 13 and 16. It supersedes the destination architecture inferred from Rev2
in doc 81; that older document remains a historical implementation plan.
No frozen research protocol or evidence runner is superseded by this note.

## Drift and acceptance contracts

| Boundary | Current gap | Required correction |
| --- | --- | --- |
| Runtime / Scheduler | Periodic cells have no activity-local binding identity | Reuse Scheduler.cells, add opt-in intention/activity/binding/job records |
| Governance | Legacy idempotency key is journal metadata | Durable scoped admission and terminal receipt for new jobs |
| Learning | Legacy mutable parameters are not versioned commits | Immutable job inputs and staged compare-and-swap promotion |
| Restart | Runtime construction normally issues a fresh budget | Explicitly reattach an existing owner-checked budget |
| Lifecycle | A removed participant can leave dependent work waiting | Reconcile availability and propagate invalidation before dispatch |
| Observation | Polling previously advanced controllers (doc 94) | Activity snapshots remain pure store projections |
| Population development | Forest and Organization still have separate policies | Keep this explicit; do not claim that an activity adapter unifies them |

Decision: [ADR 0004](../adr/0004-rev3-activity-execution.md). One existing
Scheduler owns dispatch; the activity registry owns dependency transitions
and local working state. The kernel owns durable admission and settlement.
Handlers are trusted staged computations, not external-effect executors.

## Transition contract

An intention references purpose and specifies a resolution criterion; its
record does not itself grant authority. Current vocabulary and the distinction
between pressures, goals and commitments are in
[145](145-purpose-drives-goals-and-intentions.md). An
activity is one attempt with created/ready/running/waiting/suspended/terminal
state; its intention can outlive cancellation. A binding references an
existing scheduled cell and owns independent working state. A job has a
stable key, registered operation, explicit resource vector, prerequisites,
optional deadline and terminal receipt. Dependencies may share one producer
result without asserting independent evidence or causal savings.

Dispatch is fair across a fixed finite ready activity set on one worker;
blocked/suspended activities are excluded. A newly ready urgent activity can
interleave between bounded background steps. This is cooperative concurrency,
not preemption inside a callback or a hard real-time guarantee. No second
cell population or scheduler instance is created.

Before execution, persist authorization and a reservation with running status.
After computation, atomically promote staged state, settle resources and
persist the terminal receipt. A failed or stale computation pays its declared
attempt cap. An interrupted attempt remains unknown until reconciliation;
reconciliation charges that cap conservatively and does not invoke the
callback again. This reserves uncertainty rather than claiming exactly-once
external effects. Side effects outside the staged contract are unsupported.

## Evidence boundary

The final targeted suite passed 54 tests in activity execution, Runtime, governance,
lifecycle and control contracts. `tests/test_activities.py` covers 22 distinct
execution cases plus an 18-case workload/observer matrix. This is bounded
regression evidence, not a formal proof of arbitrary interleavings.

The original lifecycle restart fixture expected an edge to an unavailable
peer. It now restores that peer before asserting relationship restoration,
preserving the current no-ghost-edge contract rather than removing it.
Three new regressions first reproduced the admission/frontend crash gap,
blocked-participant zombie and stale-competence binding overwrite; all passed
after their corrections. Logs: `results/rev3-boundary-regressions.log` and
`results/rev3-core-tests.log`.

The full repository run passed 524 tests in 232.926 seconds with the declared
Hypothesis test extra installed (`results/rev3-full-tests.log`). The execution
module and harness hashes remained unchanged during that run, as recorded in
`results/rev3-input-manifest.json`. Two stronger test assertions were then run
in the final 54-test suite (`results/rev3-final-contracts.log`): a refused job
never invokes its callback, and cancelling one shared consumer leaves the
explicit producer and other consumer able to complete. No production code
changed after the full-suite run. Socket cleanup ResourceWarnings were emitted;
the suite exit status was zero. Other sessions' ongoing changes are outside
this execution slice's ownership.

## Run and inspect

```powershell
.venv\Scripts\python -m pip install -e '.[test]' --no-build-isolation
.venv\Scripts\python -m unittest tests.test_activities -q
.venv\Scripts\python demo\rev3_execution.py --out results\rev3-execution-new
```

The runner refuses an existing output directory. It saves each case's database,
public state, semantic event trace and a summary. Opaque kernel UUIDs are
normalized while preserving references when comparing independent runs;
same-run observation tests compare the exact journal bytes. The simulator's
private disturbance state is excluded from handler inputs and public receipts;
only the trusted query/execute adapters can access it. Store-only simulator
changes publish inside the job's commit transaction. This is not an external
connector or a Python sandbox. Scripted setup supplies the operation costs.
Final artifacts: `results/rev3-execution-v2/summary.json` and 18 case databases
and JSON traces. All cases balanced their finite budget and each observer
triplet had equal semantic hashes. Do not charge an already-metered
`PrimitiveExecutor.perform` again as the same job cost: use a staged adapter
or declare dispatch overhead in a separate resource unit.

Independent serial/interleaved controls both achieve total improvement 2 at
11 declared units. The conflicting interleaved case rejects its stale second
intervention and still charges the attempt, also totaling 11 units. Shared
evidence uses an explicit producer activity. There is no automatic coalescing
algorithm or causal saved-query estimate in this harness.

Gates 0A–0F from the supplied architecture are engineering acceptance targets.
Tests and a deterministic harness will record the subset actually exercised.
The broader lifetime A–F comparison, autonomous research procedures, phase
binding, learned retention valuation and unified developmental trial ownership
remain research/integration work. Scripted arrivals and fixed competence in
the harness are controls, not autonomous intent formation.
