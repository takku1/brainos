# 0007: Savepoint nesting and WAL durability in the Store

Status: accepted, 2026-12-02

## Context

`Store.transaction()` nested by joining the outer transaction. A failure that
escaped an inner scope and was caught by its caller left the inner unit's
partial writes to commit with the outer unit. Batching more work into one
outer transaction was therefore unsafe.

Profiling 40 live cyber cycles showed 63% of cycle time in SQLite `execute`:
about 30 top-level transactions per cycle, each paying a rollback-journal
create, fsync and delete under `journal_mode=DELETE`, `synchronous=FULL`.

## Decision

1. Nested scopes use `SAVEPOINT`. An inner failure undoes exactly the inner
   unit. If the caller catches it, the outer unit commits without those writes;
   if it propagates, the whole outer unit rolls back. Only the outermost scope
   commits.
2. The Store uses `journal_mode=WAL` with `synchronous=FULL`. Every COMMIT
   remains durable and atomic; recovery after a kill keeps the hash-chained
   journal intact (CrashRecoveryTest).

Rejected: wrapping a whole Observatory cycle in one transaction. A mid-cycle
fault would roll back budget charges for training already done in memory,
leaving unpaid compute.

## Consequences

- Live cycles: 242 ms to 81 ms (60-cycle cyber benchmark, nets=3).
- WAL needs a local filesystem; the single-owner lock already assumes one.
- The database is now `live.db` plus `live.db-wal`/`live.db-shm` while open.
  Copy it with the SQLite backup API, never by copying `live.db` alone. Fresh
  store resets delete the side files.
- `test_caught_inner_failure_is_explicit` now asserts savepoint semantics.
