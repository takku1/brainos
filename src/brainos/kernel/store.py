"""Durable records + hash-linked journal + effect reconciliation.

Load-bearing port of the 1.x storage core: local filesystem only,
exclusive ownership via lock file, every mutation inside a
transaction, every event hash-chained. An effect journaled but never
acknowledged reconciles exactly once on restart.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import threading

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
            """)
            self.verify()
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

    def verify(self):
        prev = "genesis"
        for seq, body, previous, checksum in self.db.execute(
                "SELECT seq, body, previous, checksum FROM events ORDER BY seq"):
            if previous != prev:
                raise Refused("journal chain broken")
            if digest({"seq": seq, "body": body, "previous": previous}) != checksum:
                raise Refused("journal checksum mismatch")
            prev = checksum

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

    def put(self, kind, key, record):
        body = encode(record)
        self.db.execute("INSERT OR REPLACE INTO records(kind,id,body,checksum) VALUES(?,?,?,?)",
                        (kind, key, body, digest(record)))

    def get(self, kind, key):
        row = self.db.execute("SELECT body,checksum FROM records WHERE kind=? AND id=?",
                              (kind, key)).fetchone()
        if row is None:
            raise Refused(f"no such record: {kind}/{key}")
        import json
        record = json.loads(row[0])
        if digest(record) != row[1]:
            raise Refused("record checksum mismatch")
        return record

    def find(self, kind):
        import json
        return [json.loads(b) for (b,) in
                self.db.execute("SELECT body FROM records WHERE kind=?", (kind,))]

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
        """Apply each PENDING effect once; returns operation ids applied."""
        applied = []
        with self.transaction():
            rows = self.db.execute(
                "SELECT operation_id,body FROM effects WHERE state='PENDING'").fetchall()
            for op_id, body in rows:
                import json
                apply(op_id, json.loads(body))
                self.db.execute("UPDATE effects SET state='ACKED' WHERE operation_id=?", (op_id,))
                self._event_tx("effect-reconciled", operation=op_id)
                applied.append(op_id)
        return applied
