# Cross-system correctness and liveness audit

Date: 2026-12-01. Track: P0 engineering correctness. **Status: repairs verified
in bounded tests; full-organism continuation certification remains open.**

## Scope and preserved evidence

This is a cross-system, execution-backed audit of the foreground runtime paths,
not a line-by-line certification of every experiment or an independent review.
Frozen experiment runners and preregistrations were not changed. Generic fixes
live in src; cybersecurity measurements and presentation remain demo adapters.

The live process was not restarted, rewound, reclaimed or experimentally
intervened upon. Before repairs, SQLite's online backup preserved a consistent
database copy at `results/correctness-audit-20261201/live-preserved.db`;
`PRAGMA quick_check` returned `ok`. A separate checkpoint, source archive and
working-tree diff are alongside it. The DB and JSON are separately captured
artifacts, not an atomic full-organism checkpoint pair. The initial read-only
GET exposed the existing observer effect; further investigation used captured
files and isolated objects rather than continuing to poll that endpoint.

The cycle-6587 snapshot, cycle-6575 checkpoint, 62 telemetry records covering
6526–6587 and a 100,000-event journal tail are in
`results/stagnation-audit-20261201-195004/`. All 62 budget audits balanced and
no runtime faults were reported. Those facts did not establish developmental
health: no DevOps operation appeared in the preceding 500 cycles.

## Confirmed defects, reproductions and repairs

| ID | Observation and cause | Repair and permanent regression |
| --- | --- | --- |
| C01 | n160 was removed at 6051, then nominated from stale competence at 6053. The saved competition had 522 samples for n0 and two for absent n160; 100 isolated decisions all returned None. | Live candidate filtering and shared `EvidenceTrial` participant invalidation; `test_stagnation_regressions.py`. |
| C02 | The same cached probe was counted repeatedly, and a waiting trial could grow its sample list without bound. | Source evidence identities, bounded quotas, explicit terminal states and optional declared experiment horizons; `test_control_contracts.py`. The demo uses fresh per-context visit identities. |
| C03 | Health/snapshot rendering advanced regulation durations and could act. Five calls at cycle 100 counted as five cycles. | Source `CycleGate`, explicit cycle advancement and cached read-only regulation; `test_stagnation_regressions.py`, `test_observational_contracts.py`. |
| C04 | Rendering also consumed journal events, changed counters and overwrote cell status. A generated polling sequence exposed status divergence. | Event ingestion and status commits moved into cycle execution. Source/native state and semantic journals now match across polling schedules in `test_observer_independence.py`. |
| C05 | The journal reader selected only the newest 60 events, then advanced past older unread events. Ordinary edge verdicts also incremented divergence-by-regime counts. | Ingest every event; bound presentation only. Count actual divergence events. Legacy regime attribution is marked/discarded in favor of an unattributed entity total. A 150-event regression verifies complete ingestion. |
| C06 | n164 and n165 owned no responsibility and were excluded from every explicit trainee list. That bypassed Forest's normal floor; n165 had zero slots. | Shared `admit_fairly` adds a bounded overdue unowned candidate without assigning a permanent role. A real Forest regression verifies the cell receives a governed training slot. |
| C07 | Pending responsibility verification survived the disappearance of its proposed owner. | Source reconciliation invalidates affected comparisons and hands abandoned responsibilities to a live candidate before routing/verification; `test_lifecycle_interleavings.py`. |
| C08 | A failed tick could mutate state/parameters, clear inputs and leave popped cells without deadlines. A refused charge could leave the learning tick committed. | Cell rollback includes inputs, parameters and emissions; scheduler failure restores retryable deadlines and releases remaining holds; fault-injection tests verify conservation. |
| C09 | Cell checkpoints omitted inbox, drops and period, and nested state was shallow-copied. | Independent complete Cell snapshots and restoration; cell-level continuation is tested in example and stateful tests. This does not imply Runtime checkpoint equivalence. |
| C10 | A zero period was accepted even though deadline advancement cannot progress with it. Hypothesis shrank the validation failure to period=0.0. Invalid restoration could partially change a cell. | Finite positive native periods and bounded inbox capacities are validated before construction/restoration; `test_clock_validation.py`. |
| C11 | Wake reattached a cached relationship to a retired/missing peer. | Only relationships with live endpoints are scheduled. Unavailable relationships remain archived and are explicitly reported as unrestored. No automatic resurrection is claimed. |
| C12 | Organization retirement accepted self/missing heirs; a deferred delegation could later restore an archived owner. Duplicate live IDs and retired scheduler identities could also be reused. | Prevalidate all heirs, invalidate obsolete delegation returns, and reject identity replacement/reuse through these APIs; `test_temporal_integrity.py`. |
| C13 | Failed acquisition remained queued for implicit repeated attempts. A context epoch could change during acquisition and the old result would be retained in the new epoch. | Attempted failures terminate and remain charged. Context changes invalidate queued/in-flight results before retention; `test_temporal_integrity.py`. Unfunded admission remains pending without holding resources. |
| C14 | The structural retirement helper bypassed Forest's population API, leaving regime probes, discovery entries and cached incoming edges behind; it could remove the last cell. | Use the central removal API and refuse final-cell removal before archival; `test_structural_integrity.py`. |
| C15 | HEALTH conflated population-average error with useful specialist competence, omitted externally visible starvation from the recognition table, and rewarded lifetime slot counts/survival estimates despite unserved cells. Historical lookup silently substituted a nearby cycle. | Declare the best-owner diagnostic basis, expose population means separately, report blocked/unserved progress, stop cap rewards under starvation, count distinct living children, and return exact historical cycles or absence. These remain diagnostics, not deployment utility. |

Legacy poll-counted regulation durations are not presented as certified cycle
durations after restore. Their original values remain in preserved evidence.
Historical governance totals from the truncated ingestion path are not repaired
retroactively by this change. New accounting is correct from its new boundary;
old live-run claims require reanalysis against the raw journal.

## Coverage by required domain

| Domain | Executed coverage and limits |
| --- | --- |
| Lifecycle referential integrity | Real scheduler/cell/lifecycle, Forest removal, Organization heirs/delegations, pending router moves and trials. There is still no single atomic dependency transaction spanning every legacy subsystem. |
| Observational purity | Generated polling schedules exercise snapshot, cell detail, entity/cycle history, telemetry export and memory summary. Semantic state includes committed status, allocator state/RNG, Medium and policy state; journals preserve logical times. Only wall-clock intervention timestamps and opaque resource identifiers are normalized. Concurrent HTTP transport stress is not certified. |
| Operation liveness | Missing participants invalidate immediately; evidence cannot be manufactured by polling; declared horizons cancel exhausted experiments. Research failure terminates instead of silently retrying. Unfunded work and non-returning trusted callbacks are not given an unconditional liveness guarantee. |
| Temporal validity | Native clock validation, cycle idempotence, evidence identity, optional trial assumption versions, ownership-change invalidation and research epoch guards. Relevant versions must still be supplied by each adapter; this is not a universal proposal validator. |
| Checkpoint consistency | Cell inputs/state, trial progress/provenance and memory roundtrips are tested at generated boundaries. **Full Observatory continuation fails**, as detailed below. |
| Resource lifecycle | Conservation, zero stranded tick reservations, attempted-failure charging and refusal-before-execution are invariant/fault checks. Economically optimal utilization and all post-commit external-effect failures are not proved. |
| Progress/starvation | Actual unowned-cell training, capped fair admission and progress-relative health are tested. Service under insufficient funding or infeasible work is conditional, not guaranteed. |
| Clock isolation | Environment cycles, scheduler/native periods, fresh evidence identity, explicit experiment horizon and observational wall-clock metadata are distinguished. Every caller is still responsible for supplying its declared clock. |
| Feedback pathologies | The demonstrated routed-allocation exclusion loop is repaired. Memory record/recall/eviction is exercised. Global diversity retention, correlated research and optimal allocation need separate behavioral experiments. |
| Integration | Foreground Forest/Runtime/DevOps/regulation/router/lifecycle boundaries are exercised. The concurrent opt-in Rev3 Activities path has its own staged-job/worker-invalidation/restart tests; legacy Forest execution has not been converted into that protocol. |

## Remaining confirmed blocker: full continuation

An isolated committed-boundary comparison is retained in
`results/correctness-audit-20261201/checkpoint-continuation.json`, with the
executable audit beside it. Restoring a cycle-4 Observatory checkpoint changed:

| State | Before save | After restore |
| --- | --- | --- |
| Logical runtime clock | 5.0 | 1.0 |
| Companion ticks, each of two cells | 4 | 0 |
| Available training reserves | 7,958,672 | 8,000,000 |

Neural learning state matched after two more cycles in this small case. Full
runtime state did not. The existing format is a learning-state recovery format,
not a full-process continuation contract. Exact restoration also needs a
consistent kernel/model boundary, pending reservations/effects, scheduler and
allocator state, RNGs, Medium and clock state. An old checkpoint plus a newer
live database cannot simply be called equivalent; expense and journal history
must not be erased to manufacture equality.

Do not claim arbitrary crash-point continuation, exact whole-organism replay,
or indefinite developmental liveness from the passing tests. This blocker and
cross-subsystem atomic lifecycle reconciliation remain open P0 work.

The legacy regulator's `seek-information` selection is also still an unbound
proposal (`executed=False`), not a completed investigation. Unblocking DevOps
allows its separate developmental policy to act again; that does not establish
a measured diagnosis-to-research feedback loop. Connecting the new framework
execution/acquisition mechanisms requires its own explicit contracts and tests.

## Test strategy and reproduction

Install the development-only dependency with `py -m pip install -e ".[test]"`.
Runtime dependencies remain stdlib-only. Hypothesis 6.170.27 was used for this
audit. The [Hypothesis stateful-testing documentation](https://hypothesis.readthedocs.io/en/latest/stateful.html)
describes the rule/invariant/shrinking API used here.

`test_control_stateful.py` uses real kernel/scheduler/lifecycle/router/memory
objects. It generates spawn, tick/fault, communication, dorm/wake/retire,
invalid wake, routing, competition, observation and local checkpoint sequences.
After each transition it checks active/queued membership, live edge endpoints,
pending references, bounded trial samples, nonnegative cell progress, ledger
conservation, zero stranded tick holds and journal-chain integrity. Its default
budget is 100 generated sequences of up to 50 steps, not a proof over all
possible sequences. No blanket exception catch converts failures to passes.

`test_development_stateful.py` separately drives the real Forest and DevOps
adapter, retaining cached competence while spawning, training, pruning,
evaluating and restoring controller state. Its budget is 100 sequences of up
to 40 steps. It passes on the repaired implementation. Reintroducing the old
unfiltered candidate-selection logic in an isolated mutation challenge was
detected and shrank to initialization followed by one prune with cached
evidence. The executable challenge and shrunk trace are preserved alongside
the backup. This checks the harness against the actual failure class, rather
than merely asserting that the new helpers do not crash.

```powershell
py -m unittest tests.test_control_stateful tests.test_observer_independence -v
py -m unittest tests.test_development_stateful -v
py -m unittest tests.test_clock_validation tests.test_control_contracts -v
py -m unittest tests.test_lifecycle_interleavings tests.test_temporal_integrity -v
py -m unittest tests.test_stagnation_regressions tests.test_structural_integrity -v
py -m unittest tests.test_observational_contracts -v
py -m unittest discover -s tests -q
```

For a larger independent exploration budget set `BRAINOS_STATEFUL_EXAMPLES`
before running the state machine. Increasing it is not a replacement for new
invariants or stronger oracles. Fault tests are local commit-boundary checks;
they do not emulate arbitrary OS/process failures in every instruction.

Final observed checks: the full suite ran 538 tests with no failures and one
skip; the additional Forest/DevOps state machine passed in a separate run.
The clock/stateful/observer checks also passed after the last clock repair.
Ruff passed for the newly added mechanism/test modules and `git diff --check`
passed. Existing HTTP test fixtures emitted socket ResourceWarnings; those
warnings are not a claim of production resource closure.

Three pre-existing tests relied on rendering to ingest measurements or used an
unversioned duration dictionary. They now explicitly perform the instrumentation
action or use the certified cycle-state schema, retaining their original
divergence, persistence and honesty assertions. This is a contract correction
supported by C03–C05, not weakened pass criteria.

## Acceptance decision

The observed defects warrant the shared framework repairs and permanent tests.
The broader claim that the entire organism is temporally correct and can develop
indefinitely is **not accepted**. The current result is an engineering repair
and a reproducible audit baseline, with full continuation and global dependency
transaction work still open. Load these repairs through a normal Observatory
restart; the running pre-repair process has not been hot-patched or reset.
