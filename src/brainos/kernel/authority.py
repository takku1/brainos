"""Scoped permits plus epoch control. Authority never executes payloads.

A permit binds (principal, operation, target) to the current epoch. Any
epoch cut invalidates outstanding permits, so stale developmental code
cannot act after a topology or manifest change.
"""
import time
from dataclasses import dataclass

from .contracts import Refused, require_owner, uid

# Upper bound on a permit's lifetime. A stored expiry further ahead than
# this cannot have been issued by this clock (issue() enforces the bound),
# so it came from another clock domain, e.g. a wall-clock permit replayed
# under a restarted logical clock. Such permits are refused and reclaimed.
MAX_TTL = 3600


@dataclass(frozen=True)
class Scope:
    kind: str        # "task" | "effect" | "lifecycle"
    target: str
    principal: str
    operation: str


class Authority:
    def __init__(self, store, clock=time.time):
        self.store = store
        self.clock = clock
        with self.store.transaction():
            try:
                self.store.get("control", "current")
            except Refused:
                self.store.put("control", "current", {"epoch": 0})
                self.store.event("epoch-cut", epoch=0)

    def epoch(self):
        return self.store.get("control", "current")["epoch"]

    def cut_epoch(self):
        with self.store.transaction():
            state = self.store.get("control", "current")
            state["epoch"] += 1
            self.store.put("control", "current", state)
            self.store.event("epoch-cut", epoch=state["epoch"])
            return state["epoch"]

    def issue(self, scope: Scope, ttl=300):
        if scope.kind not in ("task", "effect", "lifecycle"):
            raise Refused("typed permit scope required")
        if not (0 < ttl <= MAX_TTL):
            raise Refused("permit lifetime out of bounds")
        token = uid()
        with self.store.transaction():
            self.store.put("permit", token, {
                "id": token, "kind": scope.kind, "target": scope.target,
                "principal": scope.principal, "operation": scope.operation,
                "epoch": self.epoch(), "expires": self.clock() + ttl,
                "revoked": False,
            })
            self.store.event("authorized", permit=token, target=scope.target)
        return token

    def check(self, token, principal, kind, target, operation):
        permit = self.store.get("permit", token)
        require_owner(permit, principal)
        if (permit["kind"] != kind or permit["target"] != target
                or permit["operation"] != operation):
            raise Refused("permit scope mismatch")
        now = self.clock()
        if permit["revoked"] or permit["expires"] <= now:
            raise Refused("permit revoked or expired")
        if permit["expires"] > now + MAX_TTL:
            raise Refused("permit from a foreign clock domain")
        if permit["epoch"] != self.epoch():
            raise Refused("stale authority epoch")
        return permit

    def revoke(self, token):
        with self.store.transaction():
            record = self.store.get("permit", token)
            record["revoked"] = True
            self.store.put("permit", token, record)
            self.store.event("revoked", permit=token)

    def permit_counts(self):
        """Stored permits by standing at the current clock, classified in
        SQLite without decoding bodies:

        - active: unrevoked, expiring within MAX_TTL;
        - revoked;
        - expired: unrevoked, expiry at or before now;
        - foreign: unrevoked, expiry beyond MAX_TTL (another clock domain;
          check() refuses it and reclaim() deletes it).
        """
        now = self.clock()
        active, revoked, expired, foreign = self.store.db.execute(
            "SELECT"
            " COALESCE(SUM(r = 0 AND e > ? AND e <= ?), 0),"
            " COALESCE(SUM(r = 1), 0),"
            " COALESCE(SUM(r = 0 AND e <= ?), 0),"
            " COALESCE(SUM(r = 0 AND e > ?), 0)"
            " FROM (SELECT COALESCE(json_extract(body,'$.revoked'),0) AS r,"
            "              COALESCE(json_extract(body,'$.expires'),0) AS e"
            "       FROM records WHERE kind='permit')",
            (now, now + MAX_TTL, now, now + MAX_TTL)).fetchone()
        return {"active": active, "revoked": revoked, "expired": expired,
                "foreign": foreign}

    def reclaim(self):
        """Delete dead permits: revoked, expired, or from a foreign clock.

        Deletion preserves refusal semantics: check() on a deleted
        token raises Refused ("no such record") exactly as it would
        for a revoked or expired permit, and tokens are unguessable
        uids so removal enables no replay. Live permits are never
        touched. One SQL statement, so the sweep never decodes bodies.
        Returns the count removed.
        """
        now = self.clock()
        with self.store.transaction():   # one commit for the sweep
            return self.store.db.execute(
                "DELETE FROM records WHERE kind='permit' AND ("
                " json_extract(body,'$.revoked') = 1"
                " OR COALESCE(json_extract(body,'$.expires'), 0) <= ?"
                " OR json_extract(body,'$.expires') > ?)",
                (now, now + MAX_TTL)).rowcount
