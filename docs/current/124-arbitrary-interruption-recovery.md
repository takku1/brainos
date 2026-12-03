# 124 Recovery from arbitrary interruption

Current status (2026-12-03): recovery implementation merged into `main`;
`7a50d83` is an ancestor of inspected HEAD `ed62f6d`. The historical crash
results below retain their original scope. Doc 128 requires requalification
after the current governance/population repairs; global lifecycle qualification
is not established by this merged status.

Date: 2026-12-02. Originally branch `agent/recovery`, from `99950fb`. This closes the
"arbitrary interruption" item that doc 123 left open in doc 121 package 1.
Research callback queues across a cut are still open (see the end).

## The defect

The Observatory wrote a JSON checkpoint every 25 cycles. The store commits
about 72 times per cycle under `synchronous=FULL` (measured: 72.5 commits
and 155 record writes per cycle at cycle 100, fresh engine). After a crash,
restore loaded cycle N into memory over a ledger at cycle N + k.

Negative control on the baseline code: 20 trials, each saving `latest` at
cycle 10, crashing at a random record write 0 to 8 cycles later, restoring
`latest` and running 10 more cycles.

| Defect after restore | Trials |
| --- | --- |
| Non-money records differ from the checkpoint's store (14 to 103 records) | 20 / 20 |
| Runtime clock behind a value the lost work already used | 20 / 20 |
| Cycles funded a second time (2 to 10 per trial) | 20 / 20 |
| Reservation left HELD for good (stranded available) | 5 / 20 |

## Options weighed

1. **Checkpoint every cycle, in or out of the store.** Rejected on cost and
   because it is not enough on its own. The live checkpoint is 16.6 MB at
   cycle 17,175 and takes 512 ms to write as JSON. A crash inside a cycle
   still leaves that cycle's commits beyond the cut, so the tail problem
   remains.
2. **One transaction per cycle (a true common cut).** Forbidden: doc 121
   says a metadata transaction must not erase attempted expenditure, and a
   crash would roll the cycle's spend back.
3. **A SQLite backup per cut (`app/continuation.py` capture).** The live
   database is 934 MB, so a backup per cut is out of reach.
   `Continuation.restore_committed` refuses a ledger that moved past the
   cut. That is correct for its contract but does not recover anything.
4. **Store watermark plus undo-to-cut (chosen).** The cut goes in the store
   and the store logs before-images. Recovery rewinds everything after the
   cut except money and history. It reduces an arbitrary interruption to
   the clean-cut restore that doc 123 already qualified, with the
   expenditure kept.

## Design

**Kernel (`src/brainos/kernel/recovery.py`, `RecoveryLog`).**

- `commit_cut(payload, meta)` runs one transaction. It journals a
  `recovery-cut` event carrying the payload's sha256, stores the payload,
  and empties `recovery_undo`.
- While a cut exists, `BEFORE INSERT/UPDATE/DELETE` triggers on `records`
  save each key's first image since the cut. NULL means the record did not
  exist at the cut.
- The first-image guard is an explicit `NOT EXISTS`. SQLite replaces a
  trigger statement's `OR IGNORE` with the conflict policy of the statement
  that fired it, and `Store.put` is `INSERT OR REPLACE`. The first build
  got this wrong; `test_first_image_wins_under_insert_or_replace` pins it.
- `recover(budgets)` runs in one transaction and is repeatable after a
  crash during recovery:
  - Every logged record goes back to its image at the cut.
  - Money moves forward only. Budget capacity, available and spent keep
    their current values, while budget metadata (for example `retired`)
    rewinds.
  - A budget created after the cut is retired with its figures kept.
  - A reservation opened after the cut and still HELD is charged its full
    remainder once. This matches doc 121's interrupted-job rule: the
    attempt's outcome is unknown, so it is neither refunded nor replayed.
  - Journal events are never removed. One `recovery-rewound` event names
    the abandoned span.
- `load()` refuses a payload whose hash does not match both the stored
  hash and the one the journal recorded.
- `note_progress()` writes a table outside `records`, so it is never
  rewound.

**Observatory (`demo/observatory/recovery.py`, `Recovery`).**

- `commit()` publishes `_checkpoint_data()` (the same owner set as the JSON
  checkpoint) as the cut.
- `begin_step()` runs inside the sunlight transaction, once per step in
  both the forest and intent modes. It records the step index, the clock
  and an income cursor. A step whose income a lost step already collected
  is not funded again; it journals `operator-sunlight-withheld` instead.
- `recover()` is `rewind()` followed by `restore_cut()`. The clock resumes
  at the larger of the cut's clock and the last recorded step's clock + 1,
  so time is never re-used, just as spend is never refunded.
- `main()` recovers from the cut when one exists, otherwise imports a
  legacy `latest.json`. In every case it commits a cut before the first
  step. `run_loop` and shutdown commit the cut where they used to write
  `latest.json`.
- `Treasury.checkpoint_ids` includes the cut's pools. Without this, the
  orphan sweep that runs when the engine opens on a crashed store would
  retire the very pools recovery resumes, and they would be refilled.
- Named JSON checkpoints (`save` / `restore`, legacy `latest`) still
  restore. They make no recovery claim, but now resume the clock at the
  store's high-water mark and fund like a new run.

## Evidence

**Parity.** The digest is `d563c22e8301725a` on the committed tree, both
plain and with a cut committed every 25 cycles. Cuts and armed triggers do
not change behaviour.

**Crash drills** (`tools/recovery_drill.py run --trials 60 --seed 124`,
40 steps, cut every 10, 6 continued steps). Each child process is killed
by `os._exit` at a random point:

- inside a transaction (record write or journal event);
- right after a COMMIT;
- inside a cut transaction;
- right after a cut;
- twice (a second kill during recovery or re-execution).

Configurations: live cyber, legacy division arm, intent.

| Result | Value |
| --- | --- |
| Trials checked / failed | 57 / 0 |
| Skipped | 3, all killed inside the startup cut before any step ran: no cut existed, so startup is a fresh run as before |
| Journal events abandoned per recovery | median 238, max 1,392 |
| Records rewound | median 36, max 241 |
| Reservations settled | in 12 trials, at most 2 per trial |
| Rewind / restore time (fresh scale) | median 2.0 / 12.1 ms |

The drill checks nine invariants on every trial, and all hold:

- I1: every root budget's audit is balanced, after recovery and after each
  continued step.
- I2: every budget keeps its exact capacity and available, and spent rises
  by exactly the settled reservations. No resurrected spend, no refill.
- I3: no reservation is left HELD.
- I4: pool identity is kept (no pool reissued).
- I5: the clock resumes at max(cut clock, last step clock + 1).
- I6: a full hash-chain verify passes, and the journal never shrinks.
- I7: right after the rewind, every non-money record equals the store at
  the cut, checksum for checksum.
- I8: no step is funded twice.
- I9: two copies recovered independently continue identically.

`tests/test_recovery.py` holds 17 tests:

- kernel unit tests;
- in-process crashes at three write points, checking I1 to I9;
- recovery from an empty tail reproducing the uninterrupted run, cycle for
  cycle;
- withheld income for exactly the lost steps;
- the named JSON path;
- a real-process drill (kill inside a transaction, after a COMMIT and
  inside a cut).

Disabling the income cursor, or the clock floor, makes 7 checks fail
(subtests counted), so the tests catch both.

**Cost on a fresh engine.**

- Trigger overhead is 1.8 µs per record write (micro-benchmark), about
  0.3 ms per cycle at 155 writes. That figure is derived, not measured
  directly.
- Merging sunlight's two commits with the progress mark removes one commit
  per cycle (72.46 to 71.46).
- Paired armed and disarmed blocks in one engine (cycles 100 to 340, three
  runs) differ by +4.0, +2.4 and -2.0 ms at p50. That is inside the noise.
- A cut takes 13 to 17 ms (585 KB). The baseline JSON write took 13.5 to
  14.4 ms at the same cadence.

**Cost on the live-state copy** (cycle 17,175, 934 MB store).

| Measure | Value |
| --- | --- |
| Cut (16.6 MB payload) | 609 to 658 ms, against 512 ms for the old JSON write: about +5 ms per cycle amortized over 25 cycles |
| Cycle p50, armed vs disarmed | 64.3 vs 62.5 ms (n = 32 each) |
| Crash, then recovery | 0.54 s engine open + 1.03 s recovery; audit balanced; continued 3 cycles |

## Limits and open items

- **Lost work is bounded by the cut interval.** That is 25 cycles today.
  Recovery returns to the cut, and the lost cycles' spend stays spent.
  Cutting more often trades cut cost for less lost work.
- **The cut payload is dominated by a leak.** 14.2 of the 16.6 MB is
  `Forest._stale`, which holds 4,752 entries for about 50 live edges.
  Entries for retired edges are never evicted. Fixing it would make both
  the cut and the JSON checkpoint about 85% cheaper, but it touches
  `src/brainos/ecology/forest.py` restore semantics, so it is not in this
  change. `prev_snaps` and `verdicts` also keep dead entities.
- **Holdings HELD at a cut** would be owned by in-memory code. Recovery
  leaves them alone and reports any the lost work finished as
  `holding_conflicts`. The Observatory holds none at step boundaries
  (measured in all three configurations), and the drills saw none.
- **The intent `effects` table** is outside `records` and is not rewound.
  A PENDING effect from lost work stays pending, because the Observatory
  never calls `Runtime.recover`. This was already the case.
- **Operator controls** (`restore`, `replay`) between periodic cuts are
  lost if the process dies before the next cut, like any other uncut work.
- **Research callback queues across a cut** remain open in package 1, as
  doc 123 stated.
- This qualifies the Observatory composition under one writer. It does not
  certify arbitrary external side effects (ADR 0011).
