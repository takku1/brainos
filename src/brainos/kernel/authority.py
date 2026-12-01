"""Scoped permits plus epoch control. Authority never executes payloads.

A permit binds (principal, operation, target) to the current epoch. Any
epoch cut invalidates outstanding permits, so stale developmental code
cannot act after a topology or manifest change.
"""
import time
from dataclasses import dataclass

from .contracts import Refused, require_owner, uid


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
        if not (0 < ttl <= 3600):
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
        if permit["revoked"] or permit["expires"] <= self.clock():
            raise Refused("permit revoked or expired")
        if permit["epoch"] != self.epoch():
            raise Refused("stale authority epoch")
        return permit

    def revoke(self, token):
        with self.store.transaction():
            record = self.store.get("permit", token)
            record["revoked"] = True
            self.store.put("permit", token, record)
            self.store.event("revoked", permit=token)

    def reclaim(self):
        """Delete dead permits (revoked, or expired past the clock).

        Deletion preserves refusal semantics: check() on a deleted
        token raises Refused ("no such record") exactly as it would
        for a revoked or expired permit, and tokens are unguessable
        uids so removal enables no replay. Live permits are never
        touched. Returns the count removed.
        """
        now = self.clock()
        removed = 0
        with self.store.transaction():   # one commit for the sweep
            for p in self.store.find("permit"):
                if p.get("revoked") or p.get("expires", 0) <= now:
                    self.store.delete("permit", p["id"])
                    removed += 1
        return removed
