"""Undo-to-cut recovery: a crash at any point returns to one consistent cut.

A composition that keeps in-memory owners beside the Store (the
Observatory engine) commits a *cut*: its owner payload, written in the
same SQLite transaction that empties the undo log and journals the
payload's hash. From then on, SQLite triggers save the before-image of
every record the first time it is inserted, replaced, updated or deleted.

A crash anywhere (inside a transaction, between commits, during the cut
itself) leaves exactly three durable things: the last committed cut, the
append-only journal and the undo log of everything touched since. Recovery
rewinds those records to their image at the cut, so the payload and the
records describe one organism again, with two exceptions that never
rewind:

- **money**: budget capacity, available and spent move forward only.
  Spend made by the lost work stays spent and income it received stays
  received (doc 121: a metadata transaction must not erase attempted
  expenditure). Budget metadata (retirement) rewinds; a budget the lost
  work created is retired with its figures kept. A reservation the lost
  work left HELD is settled once, in full, as spent: the attempt's
  outcome is unknown, so it is never silently refunded or replayed.
- **history**: journal events are never removed. Recovery appends one
  ``recovery-rewound`` event that names the abandoned span.

Logical time is the composition's concern: it keeps a high-water mark
with :meth:`note_progress`, which lives outside ``records`` and so is
never rewound.
"""
import hashlib
import json

from .contracts import Refused, encode
from .resources import KERNEL

SCHEMA = 1
MONEY_KINDS = frozenset({"budget", "holding"})
_MONEY_FIELDS = ("capacity", "available", "spent")

_DDL = (
    """CREATE TABLE IF NOT EXISTS recovery_cut (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        schema INTEGER NOT NULL, seq INTEGER NOT NULL, meta TEXT NOT NULL,
        payload TEXT NOT NULL, sha256 TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS recovery_progress (
        id INTEGER PRIMARY KEY CHECK (id = 1), body TEXT NOT NULL)""",
    # body NULL = the record did not exist at the cut.
    """CREATE TABLE IF NOT EXISTS recovery_undo (
        kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT, checksum TEXT,
        PRIMARY KEY (kind, id))""",
    # Armed while a cut exists. The first image per key is the state at the
    # cut, so later writes must never replace it. The guard is an explicit
    # NOT EXISTS, not OR IGNORE: SQLite overrides a trigger statement's
    # conflict clause with the firing statement's, and Store.put is
    # INSERT OR REPLACE. BEFORE INSERT also covers that REPLACE: the row
    # being replaced is still visible when the trigger fires.
    """CREATE TRIGGER IF NOT EXISTS recovery_undo_insert
        BEFORE INSERT ON records WHEN EXISTS (SELECT 1 FROM recovery_cut)
        AND NOT EXISTS (SELECT 1 FROM recovery_undo
                        WHERE kind = NEW.kind AND id = NEW.id)
        BEGIN
          INSERT INTO recovery_undo(kind, id, body, checksum)
          SELECT NEW.kind, NEW.id, r.body, r.checksum
          FROM (SELECT 1) LEFT JOIN records r
            ON r.kind = NEW.kind AND r.id = NEW.id;
        END""",
    """CREATE TRIGGER IF NOT EXISTS recovery_undo_update
        BEFORE UPDATE ON records WHEN EXISTS (SELECT 1 FROM recovery_cut)
        BEGIN
          INSERT INTO recovery_undo(kind, id, body, checksum)
          SELECT OLD.kind, OLD.id, OLD.body, OLD.checksum
          WHERE NOT EXISTS (SELECT 1 FROM recovery_undo
                            WHERE kind = OLD.kind AND id = OLD.id);
          INSERT INTO recovery_undo(kind, id, body, checksum)
          SELECT NEW.kind, NEW.id, NULL, NULL
          WHERE (NEW.kind IS NOT OLD.kind OR NEW.id IS NOT OLD.id)
            AND NOT EXISTS (SELECT 1 FROM recovery_undo
                            WHERE kind = NEW.kind AND id = NEW.id);
        END""",
    """CREATE TRIGGER IF NOT EXISTS recovery_undo_delete
        BEFORE DELETE ON records WHEN EXISTS (SELECT 1 FROM recovery_cut)
        AND NOT EXISTS (SELECT 1 FROM recovery_undo
                        WHERE kind = OLD.kind AND id = OLD.id)
        BEGIN
          INSERT INTO recovery_undo(kind, id, body, checksum)
          VALUES (OLD.kind, OLD.id, OLD.body, OLD.checksum);
        END""",
)


class RecoveryLog:
    """The cut, the undo log and the progress mark of one Store."""

    def __init__(self, store):
        self.store = store
        with store.mutex:
            if store.db.in_transaction:
                # DDL inside a caller's transaction would vanish with its
                # rollback while this object believed the log installed.
                raise Refused("recovery log installs at a committed boundary")
            for statement in _DDL:
                store.db.execute(statement)

    # ---------------- cuts ----------------
    def commit_cut(self, payload, meta):
        """Publish ``payload`` (owner state as text) as the recovery cut.

        One transaction: the payload, its hash, a journal event anchoring
        the hash in the chain, and an empty undo log. Either all of it
        commits or the previous cut and its undo log stay intact.
        Returns the cut's journal sequence number.
        """
        if not isinstance(payload, str) or not isinstance(meta, dict):
            raise Refused("cut payload must be text with a metadata dict")
        sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        meta_text = encode(meta)
        with self.store.transaction():
            seq = self.store.event("recovery-cut", sha256=sha, schema=SCHEMA,
                                   bytes=len(payload))
            self.store.db.execute(
                "INSERT OR REPLACE INTO recovery_cut(id, schema, seq, meta,"
                " payload, sha256) VALUES (1, ?, ?, ?, ?, ?)",
                (SCHEMA, seq, meta_text, payload, sha))
            self.store.db.execute("DELETE FROM recovery_undo")
        return seq

    def cut(self):
        """The committed cut's metadata (``seq``, ``sha256``, ``meta``),
        or None. Never decodes the payload."""
        row = self.store.db.execute(
            "SELECT schema, seq, meta, sha256 FROM recovery_cut WHERE id = 1"
        ).fetchone()
        if row is None:
            return None
        return {"schema": row[0], "seq": row[1], "meta": json.loads(row[2]),
                "sha256": row[3]}

    def load(self):
        """(cut, payload text) after checking the payload against both its
        stored hash and the hash the journal recorded at that sequence."""
        row = self.store.db.execute(
            "SELECT schema, seq, meta, payload, sha256 FROM recovery_cut"
            " WHERE id = 1").fetchone()
        if row is None:
            raise Refused("no recovery cut")
        schema, seq, meta, payload, sha = row
        if schema != SCHEMA:
            raise Refused("recovery cut schema mismatch")
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != sha:
            raise Refused("recovery cut payload checksum mismatch")
        anchor = self.store.db.execute(
            "SELECT body FROM events WHERE seq = ?", (seq,)).fetchone()
        body = json.loads(anchor[0]) if anchor else {}
        if body.get("kind") != "recovery-cut" or body.get("sha256") != sha:
            raise Refused("recovery cut is not anchored in the journal")
        return ({"schema": schema, "seq": seq, "meta": json.loads(meta),
                 "sha256": sha}, payload)

    # ---------------- progress (never rewound) ----------------
    def note_progress(self, body):
        """Record the composition's high-water mark (logical step, clock,
        income cursor). Joins the caller's transaction when there is one."""
        text = encode(body)
        with self.store.transaction():
            self.store.db.execute(
                "INSERT OR REPLACE INTO recovery_progress(id, body)"
                " VALUES (1, ?)", (text,))

    def progress(self):
        row = self.store.db.execute(
            "SELECT body FROM recovery_progress WHERE id = 1").fetchone()
        return json.loads(row[0]) if row else None

    # ---------------- the tail ----------------
    def tail(self):
        """What happened after the cut: journal events and touched records.
        None when there is no cut."""
        cut = self.cut()
        if cut is None:
            return None
        head = self.store.event_count()
        touched = self.store.db.execute(
            "SELECT COUNT(*) FROM recovery_undo").fetchone()[0]
        return {"cut_seq": cut["seq"], "events": head - cut["seq"],
                "records": touched}

    def recover(self, budgets, keep=frozenset()):
        """Rewind every record touched since the cut, settle money, and
        journal what was abandoned. One transaction: a crash during
        recovery leaves the undo log intact and recovery repeatable.

        ``keep`` names further record kinds that move forward only.
        Returns the journaled report.
        """
        if budgets.store is not self.store:
            raise Refused("recovery budgets must use the same store")
        keep = MONEY_KINDS | frozenset(keep)
        with self.store.transaction():
            cut = self.cut()
            if cut is None:
                raise Refused("no recovery cut")
            head = self.store.event_count()
            rows = self.store.db.execute(
                "SELECT kind, id, body, checksum FROM recovery_undo"
                " ORDER BY kind, id").fetchall()
            restored = removed = 0
            before = {}
            for kind, key, body, checksum in rows:
                if kind in keep:
                    before[(kind, key)] = None if body is None else json.loads(body)
                    continue
                if body is None:
                    self.store.db.execute(
                        "DELETE FROM records WHERE kind = ? AND id = ?",
                        (kind, key))
                    removed += 1
                else:
                    self.store.db.execute(
                        "INSERT OR REPLACE INTO records(kind, id, body, checksum)"
                        " VALUES (?, ?, ?, ?)", (kind, key, body, checksum))
                    restored += 1
            settled = self._settle_holdings(budgets, before)
            budget_report = self._settle_budgets(budgets, before)
            self.store.db.execute("DELETE FROM recovery_undo")
            report = {"cut_seq": cut["seq"], "abandoned_to_seq": head,
                      "abandoned_events": head - cut["seq"],
                      "rewound": restored, "removed": removed,
                      "kept": sorted({k for k, _ in before}),
                      "settled_holdings": settled, **budget_report}
            self.store.event("recovery-rewound", **report)
        return report

    def _settle_holdings(self, budgets, before):
        """A reservation opened after the cut and still HELD belongs to
        lost work: settle its full remainder as spent, once."""
        settled = []
        for (kind, key), prior in sorted(before.items()):
            if kind != "holding" or (prior or {}).get("state") == "HELD":
                continue
            try:
                holding = self.store.get("holding", key)
            except Refused:
                continue    # reclaimed after a terminal state: nothing held
            if holding.get("state") != "HELD":
                continue
            remaining = {k: v for k, v in holding["remaining"].items() if v}
            if remaining:
                budgets.charge(key, remaining)
            else:
                budgets.release(key)
            settled.append({"holding": key, "budget": holding["budget"],
                            "charged": remaining})
        return settled

    def _settle_budgets(self, budgets, before):
        """Money forward, metadata back: a budget that existed at the cut
        keeps its current capacity/available/spent but returns to its cut
        metadata (e.g. an orphan sweep run by the lost work is undone). A
        budget created after the cut is retired, figures kept."""
        retired, reverted, conflicts = [], [], []
        for (kind, key), prior in sorted(before.items()):
            if kind != "budget":
                continue
            try:
                current = self.store.get("budget", key)
            except Refused:
                current = None
            if prior is None:
                if current is not None and not current.get("retired"):
                    budgets.retire(key, current.get("principal"),
                                   reason="created by work lost to an"
                                          " interruption", issued_by=KERNEL)
                    retired.append(key)
                continue
            merged = dict(prior)
            if current is not None:
                for field in _MONEY_FIELDS:
                    if field in current:
                        merged[field] = current[field]
            if merged != current:
                self.store.put("budget", key, merged)
                reverted.append(key)
        # Holdings HELD at the cut and finished by the lost work cannot be
        # reopened (that would refund spend): report them for the owner.
        for (kind, key), prior in sorted(before.items()):
            if kind == "holding" and (prior or {}).get("state") == "HELD":
                try:
                    state = self.store.get("holding", key).get("state")
                except Refused:
                    state = "reclaimed"
                if state != "HELD":
                    conflicts.append({"holding": key, "state": state})
        return {"retired_budgets": retired, "reverted_budgets": reverted,
                "holding_conflicts": conflicts}
