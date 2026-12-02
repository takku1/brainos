# 0011: Explicit continuation profiles and common committed cuts

Status: accepted, 2026-12-02 (incremental M2 implementation).

## Decision

An opt-in composition declares every in-memory state owner and its schema,
trusted snapshot and restore adapters. Scheduler deadlines, inboxes, allocator
RNG, Medium, lifecycle edge archives and a controlled logical clock are owners,
not derived startup defaults. Activities, Exchange, authority and accounting
remain in the existing Store. Executable callbacks are supplied by trusted
setup; checkpoint files never contain executable code.

Capture a common cut while holding the existing Store mutex and the profile's
single-writer barrier. Publish an immutable directory containing a SQLite online
backup and canonical state manifest with hashes. Restore only onto a disposable
copy, with the exact profile/schema and supplied handlers. Resume existing budget
identities; never issue replacement funding. Existing Observatory JSON imports
remain legacy imports and do not acquire a whole-organism continuation claim.

Metadata transitions use the same barrier and Store transaction, snapshotting
all declared owners before mutation and restoring them on rollback. Their
durable owner frame commits with lifecycle, routing, message and binding records.
This boundary is for reversible bookkeeping; computation or external effects
must not be hidden inside it. Paid attempts retain the governed-job settlement
protocol and require a separately qualified adapter before inclusion.

## Alternatives and limits

Independent JSON plus the current database can rewind competence against newer
spending and pending work. Pickling a runtime would serialize executable and
database objects without trustworthy ownership or compatibility. A new ledger
would duplicate the trusted kernel. Explicit profiles add adapter maintenance
but fail closed when their declared composition changes.

The guarantee covers declared profiles under a single writer. It does not
certify arbitrary hidden Python state, non-idempotent external effects, the
running Observatory or crashes during unqualified paid work. Those remain M2
integration gates. Crash probes must test both sides of the SQLite commit;
ordinary exception rollback alone is insufficient. No live migration or default
adoption follows from accepting this implementation decision.

Revisit when a new owner, clock, callback binding or schema enters a profile,
or when paid-work and full Observatory adapters are qualified.
