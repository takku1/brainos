"""Durable records + hash-linked journal + effect reconciliation.

Load-bearing port of the 1.x storage core: local filesystem only,
exclusive ownership via lock file, every mutation inside a
transaction, every event hash-chained. An effect journaled but never
acknowledged reconciles exactly once on restart.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
import threading
import uuid

from .contracts import Refused, digest, encode


class Store:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.mutex = threading.RLock()
        self.closed = False
        self.lock = open(str(self.path) + ".lock", "a+b")
        self.lock.seek(0, os.SEEK_END)
        if self.lock.tell() == 0:
            self.lock.write(b"0")
            self.lock.flush()
        self.lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.lock.close()
            raise Refused("database already has an owner") from exc
        # Execution-session identity (ADR 0021): minted per open, never an OS
        # process id. While this Store holds the exclusive lock, a record
        # carrying any other session has no live owner.
        self.session = uuid.uuid4().hex
        try:
            self.db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
            # WAL + FULL: every COMMIT is still durable and atomic, with one
            # log fsync instead of a rollback-journal create/sync/delete
            # per transaction (~3x faster live cycles; ADR 0007). Requires
            # a local filesystem, which the single-owner lock assumes too.
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA busy_timeout=2000")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS records (
                    kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL,
                    checksum TEXT NOT NULL, PRIMARY KEY(kind,id));
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY, body TEXT NOT NULL,
                    previous TEXT NOT NULL, checksum TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS effects (
                    operation_id TEXT PRIMARY KEY, body TEXT NOT NULL,
                    state TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_records_kind ON records(kind);
                CREATE INDEX IF NOT EXISTS idx_effects_state ON effects(state);
                CREATE TABLE IF NOT EXISTS journal_marks (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    seq INTEGER NOT NULL, checksum TEXT NOT NULL);
            """)
            self.verify(full=False)
        except BaseException:
            self.close()
            raise

    def close(self):
        with self.mutex:
            if self.closed:
                return
            self.closed = True
            try:
                self.db.close()
            finally:
                self.lock.close()

    @contextmanager
    def transaction(self):
        with self.mutex:
            if self.closed:
                raise Refused("store is closed")
            if self.db.in_transaction:
                # Nested unit: a SAVEPOINT inside the outermost scope,
                # which alone owns durability (one COMMIT). A failure
                # that escapes the inner scope first undoes the inner
                # unit's writes; if the caller catches it, the outer
                # unit commits without them, never half of them.
                self._depth = getattr(self, "_depth", 0) + 1
                name = "sp%d" % self._depth
                self.db.execute("SAVEPOINT " + name)
                try:
                    yield self
                    self.db.execute("RELEASE " + name)
                except BaseException:
                    if self.db.in_transaction:
                        self.db.execute("ROLLBACK TO " + name)
                        self.db.execute("RELEASE " + name)
                    raise
                finally:
                    self._depth -= 1
                return
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self
                self.db.execute("COMMIT")
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise

    def verify(self, full=True):
        """Check the journal's hash chain; raise Refused on any break.

        ``full=True`` (the default for explicit calls) re-hashes every
        event. Opening a store uses ``full=False``: it re-checks the
        event recorded as the last verified tip, both its own hash and
        that it still carries the recorded checksum, then verifies only
        the events appended since. Rewriting the chain to a different
        tip, or altering the marked event, is still caught on open; an
        in-place edit of an older event is caught only by a full
        verify. Returns the number of events hashed.
        """
        with self.mutex:
            start, prev = 0, "genesis"
            if not full:
                mark = self.db.execute(
                    "SELECT seq, checksum FROM journal_marks WHERE id=1").fetchone()
                if mark is not None:
                    row = self.db.execute(
                        "SELECT seq, body, previous, checksum FROM events WHERE seq=?",
                        (mark[0],)).fetchone()
                    if row is None or row[3] != mark[1] or digest(
                            {"seq": row[0], "body": row[1], "previous": row[2]}) != row[3]:
                        raise Refused("journal diverged from its verified tip")
                    start, prev = mark[0], mark[1]
            hashed, tip = 0, None
            for seq, body, previous, checksum in self.db.execute(
                    "SELECT seq, body, previous, checksum FROM events"
                    " WHERE seq > ? ORDER BY seq", (start,)):
                if previous != prev:
                    raise Refused("journal chain broken")
                if digest({"seq": seq, "body": body, "previous": previous}) != checksum:
                    raise Refused("journal checksum mismatch")
                prev, tip, hashed = checksum, seq, hashed + 1
            if tip is not None and not self.db.in_transaction:
                self.db.execute(
                    "INSERT OR REPLACE INTO journal_marks(id, seq, checksum)"
                    " VALUES (1, ?, ?)", (tip, prev))
            return hashed

    def _event_tx(self, event_kind, **fields):
        row = self.db.execute("SELECT checksum FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        prev = row[0] if row else "genesis"
        body = encode(dict(kind=event_kind, **fields))
        seq = self.db.execute("INSERT INTO events(body, previous, checksum) VALUES(?,?,?)",
                              (body, prev, "tmp")).lastrowid
        checksum = digest({"seq": seq, "body": body, "previous": prev})
        self.db.execute("UPDATE events SET checksum=? WHERE seq=?", (checksum, seq))
        return seq

    def event(self, event_kind, **fields):
        with self.mutex:
            if self.store_closed():
                raise Refused("store is closed")
            if self.db.in_transaction:
                return self._event_tx(event_kind, **fields)
            with self.transaction():
                return self._event_tx(event_kind, **fields)

    def store_closed(self):
        return self.closed

    def read_one(self, sql, parameters=()):
        """Materialize an owner query under the shared connection mutex.

        Callers needing several reads/writes in one snapshot must also hold
        transaction() or mutex around the whole operation. Never return a live
        cursor that could be stepped after releasing the connection lock.
        """
        with self.mutex:
            return self.db.execute(sql, parameters).fetchone()

    def read_rows(self, sql, parameters=()):
        """Materialize every result row before releasing the connection lock."""
        with self.mutex:
            return self.db.execute(sql, parameters).fetchall()

    def put(self, kind, key, record):
        with self.mutex:
            body = encode(record)
            self.db.execute("INSERT OR REPLACE INTO records(kind,id,body,checksum) VALUES(?,?,?,?)",
                            (kind, key, body, digest(record)))

    def get(self, kind, key):
        with self.mutex:
            row = self.db.execute("SELECT body,checksum FROM records WHERE kind=? AND id=?",
                                  (kind, key)).fetchone()
            if row is None:
                raise Refused(f"no such record: {kind}/{key}")
            record = json.loads(row[0])
            if digest(record) != row[1]:
                raise Refused("record checksum mismatch")
            return record

    def find(self, kind, **equals):
        """Records of one kind, optionally filtered on top-level fields.

        Filters run inside SQLite (JSON1), so callers that need a few
        records of a large kind no longer decode every body in Python.
        Booleans compare as SQLite integers, matching json_extract.
        None is not a filter value (SQL equality never matches NULL).
        """
        with self.mutex:
            sql, args = "SELECT body FROM records WHERE kind=?", [kind]
            for field, value in equals.items():
                if value is None:
                    raise Refused("record filters cannot match None")
                # Path inlined (identifier-checked) so expression indexes on
                # json_extract(body, '$.field') can serve the filter.
                sql += f" AND json_extract(body, '$.{_field(field)}') = ?"
                args.append(int(value) if isinstance(value, bool) else value)
            return [json.loads(b) for (b,) in self.db.execute(sql, args)]

    def count(self, kind=None):
        """Record count for one kind, or {kind: count} for every kind."""
        with self.mutex:
            if kind is not None:
                return self.db.execute("SELECT COUNT(*) FROM records WHERE kind=?",
                                       (kind,)).fetchone()[0]
            return dict(self.db.execute(
                "SELECT kind, COUNT(*) FROM records GROUP BY kind").fetchall())

    def event_count(self):
        """Journal length. Events are append-only and never deleted, so the
        highest sequence number equals the count without a table scan."""
        with self.mutex:
            return self.db.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]

    def effect_counts(self):
        """Effect reconciliation backlog: {"pending": journaled but not yet
        acknowledged, "total": every journaled effect}. Counted in SQLite."""
        with self.mutex:
            pending, total = self.db.execute(
                "SELECT COALESCE(SUM(state = 'PENDING'), 0), COUNT(*)"
                " FROM effects").fetchone()
            return {"pending": pending, "total": total}

    def delete(self, kind, key):
        """Remove one record. Callers must ensure the record is terminal:
        nothing live may reference it. Journaled events are never
        deleted here, so history survives reclamation."""
        with self.transaction():
            self.db.execute("DELETE FROM records WHERE kind=? AND id=?",
                            (kind, key))

    # --- effects: journal first, reconcile exactly once ---
    def journal_effect(self, operation_id, payload):
        with self.transaction():
            self.db.execute("INSERT OR IGNORE INTO effects(operation_id,body,state) VALUES(?,?,?)",
                            (operation_id, encode(payload), "PENDING"))
            self._event_tx("effect-journaled", operation=operation_id)

    def acknowledge_effect(self, operation_id):
        with self.transaction():
            self.db.execute("UPDATE effects SET state='ACKED' WHERE operation_id=?", (operation_id,))
            self._event_tx("effect-acked", operation=operation_id)

    def reconcile_effects(self, apply):
        """Redeliver journaled-but-unacknowledged effects.

        A crash between `journal_effect` and `acknowledge_effect` leaves a
        PENDING effect; this replays `apply(op, body)` for each, then marks
        it ACKED. Redelivery is at-least-once: `apply` MUST be idempotent,
        because an effect whose external action completed before the crash
        runs again. Exactly-once external execution is NOT established;
        non-idempotent external actions are an unsupported recovery case.
        Returns the redelivered operation ids.
        """
        applied = []
        with self.transaction():
            rows = self.db.execute(
                "SELECT operation_id,body FROM effects WHERE state='PENDING'").fetchall()
            for op_id, body in rows:
                apply(op_id, json.loads(body))
                self.db.execute("UPDATE effects SET state='ACKED' WHERE operation_id=?", (op_id,))
                self._event_tx("effect-reconciled", operation=op_id)
                applied.append(op_id)
        return applied


def _field(name):
    if not name.isidentifier():
        raise Refused("record filter field must be an identifier")
    return name
