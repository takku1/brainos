# 123 Engine foundation refactor: state ownership, continuation and cost

Date: 2026-12-02. Engineering report for branch `refactor/engine`, started
from baseline commit `964714e`. It takes the open items from the Codex
review that followed doc 121 and from doc 121's "Next executable packages",
item 1. Nothing here is new scientific evidence. Every behaviour claim is
backed by a regression test or by the deterministic parity fingerprint
described below.

## Method

- **Parity.** A fresh cyber Observatory runs 120 cycles and records a
  fingerprint: weight hashes, edges, probe readings, statuses, burn,
  reserves and audit. Its digest is `d563c22e8301725a` on the baseline, and
  every commit on the branch reproduces it. No refactor step changed
  behaviour on a fresh run.
- **Live-state profiling.** The profiled store is a read-only backup of the
  running demo's store and `latest.json` checkpoint, taken at cycle 17,175.
  It held 3.67 M journal events, 18.5 k budgets and 25.7 k permits.
- **Continuation equivalence.** A run checkpointed at cycle N and restored
  into a fresh engine must match the same run left uninterrupted, cycle for
  cycle (`tests/test_continuation_equivalence.py`).

## Measured result (live-state copy)

| Measure | Baseline | Now |
| --- | --- | --- |
| Cycle, live loop (`advance`, no viewer) | 1,729 ms | 75 ms p50 |
| Cycle with full operator snapshot | 1,729 ms | 131 ms p50 |
| Restore / open | 33 s | 0.5 s (after the first open) |
| Spendable orphan budgets | 18,536 | 0 (retired, figures kept) |
| Stored permits | 25,694 | 0 live leftovers |

On the baseline the Forest simulation was 3% of cycle time; the rest was
bookkeeping. TinyNet forward and training now lead the profile. The
remaining fixed cost is roughly 240 commits per cycle under
`synchronous=FULL`, which is ADR 0007's durability choice and is unchanged.

## Defects fixed

1. **A budget minted every income cycle.** The demo created a new budget per
   top-up and carried the reserve over, so 18.5 k predecessors still showed
   spendable balances. It now uses `Budgets.fund`, and the training pool
   keeps one identity.
2. **Restore refilled reserves and reset the clock.** Training and
   measurement pools, the runtime clock and the discovery state are now
   checkpointed and resumed. An old checkpoint's clock resumes at
   `max(cycle + 1, saved)`, so permit expiry never moves backward.
3. **Wall-clock permits valid under the logical clock.** 13 k permits stamped
   with `time.time()` would have stayed valid for decades. `Authority.check`
   now refuses an expiry more than `MAX_TTL` ahead, and `reclaim` deletes
   such permits.
4. **Telemetry reported every permit as expired.** It read a field that does
   not exist (`expires_at`).
5. **Recent-sender readout.** It was not ordered by recency and still listed
   retired cells. This was the visible remainder of the old
   dead-node-waiting bug. No edge, route or inbox points at a dead cell.
6. **The population-cap review was inside telemetry's never-fail guard.** A
   telemetry error silently skipped a decision. It now runs in the commit
   path, where a failure reaches the step's fault breaker.
7. **Continuation owners missing from checkpoints.** The equivalence check
   found five. Before these fixes, restored runs diverged on their first
   cycle:
   - the change-gated probe cache (every cell was re-probed, with different
     readings and measurement spend);
   - the Forest candidate-edge queue and the retired-edge set;
   - population order (the rebuild sorted ids, so `n18` came before `n8`,
     which changed training picks);
   - the regulator's per-key growth persistence (`Regulator.streak`);
   - recent per-cell spend, lift and statuses.

## Structure

- **Store queries run inside SQLite.** `Store.find(kind, **equals)` filters
  with JSON1. `count()` and `event_count()` avoid decoding records.
  Field names are identifier-checked, so expression indexes apply.
- **Budget audits are linear in the subtree.** A recursive CTE uses a
  partial index on `parent` (CROSS JOIN fixes the loop order), and live
  holdings come from an index on `state`.
- **Journal verification is incremental on open.** Opening the store
  re-hashes the last verified tip and every event after it.
  `Store.verify()` with no arguments still checks the whole chain.
  Trade-off, accepted by the operator: an in-place edit of an older event is
  caught only by a full verify. A rewritten chain or an altered tip is still
  refused on open.
- **`Budgets.retire`** closes a pool to holds, carves and funding and keeps
  its figures. Retirement is refused while a reservation is live. On open,
  the Observatory retires root pools that no live component or saved
  checkpoint names.
- **Decisions read the cycle record, never the presentation.** `_snapshot`
  is split into two parts:
  - `_cycle_core`: measured facts, with health as the regulator's input;
  - `_present`: operator views.

  `_commit_cycle`, shared by the forest and intent steps, derives statuses,
  regulation, the population-cap review and telemetry from the core record
  only (doc 110). `advance()` is the live loop's entry point. It builds the
  presentation only when a viewer is subscribed. `step_one()` still returns
  the full snapshot for the API and tests.
- **The `Treasury` service** (`demo/observatory/treasury.py`) owns income,
  reserves, pool resume, orphan retirement, reclamation and audits. These
  were previously methods on the Engine class.
- **Consolidated in `src`.**
  - `Forest.run_cycle(regime, seed, trainees=None)` returns its salt, and
    `Forest.next_salt` replaces four demo copies of the salt bookkeeping
    that reached into `_regime_counts`.
  - `Regulator.state()` and `restore()` make growth persistence durable,
    and decision history is bounded.
  - Training waves reuse one thread pool per worker count.

## Continuation qualification (doc 121 package 1)

Clean cuts pass in these configurations, all checked after the last fix:

| Configuration | Cut cycle | Cycles continued |
| --- | --- | --- |
| Live configuration (measured cyber) | 211 | 60 |
| Live configuration (measured cyber) | 411 | 80 |
| Procedural cyber, 2 workers | 300 | 60 |
| Legacy development arm with division | 333 | 80 |
| Seasons with growth | 250 | 60 |
| Intent | 200 | 50 |

The regression test runs three shorter cuts on every suite run. Two of
them failed before the fix.

Still open in package 1:

- An arbitrary interruption between a checkpoint and the store's later
  commits. Restore currently returns to the last checkpoint while the store
  has moved on. The common-cut profile in `app/continuation.py` remains the
  route.
- Research callback queues across a cut.

## Not changed, deliberately

- `synchronous=FULL` (ADR 0007).
- Per-cycle transactions are not merged, because doc 121 forbids a metadata
  transaction erasing attempted expenditure.
- The frozen research fixtures and experiment modules stay as they are,
  even though the live engine does not import them.
- The numeric kernels stay pure Python. NumPy would change float results and
  invalidate frozen evidence, and at 75 ms per cycle it is not yet
  justified.
