"""Lifecycle: contribution-aware development, not survival of the fittest.

A cell is retained for what it adds — solo solves, teaching gains,
redundancy, failure detection, rare knowledge — measured as marginal
gain minus cost, with Thompson observations so quiet contributors are
not pruned on thin samples. Dormancy archives to the journal; nothing
learned is ever deleted, only woken or retired.

Ordering guarantee: persistence ALWAYS precedes unscheduling. dorm()
writes the archive in one transaction and only then detaches the cell
from the scheduler. wake() validates, rebuilds, schedules, and marks
active, rolling the schedule back if the final transaction fails.
Authority is mandatory: every transition needs an operation-bound
permit (dorm-cell, wake-cell, retire-cell). There is no unenforced
mode — the integrated runtime always supplies authority.

Transition rules (explicit, enforced):
- dorm: active -> dormant. Refuses unknown cells.
- wake: dormant -> active only. Refuses active ("already active"),
  retired ("retired cells cannot wake"), and never-archived cells.
- retire: dormant -> retired only. Archive existence alone is not
  enough; the cell must be CURRENTLY dormant.

Edge relationships persist through dormancy: the archive stores each
incident edge's key plus its snapshot (adapter parameters and
history), and wake reattaches them — from the in-process sidecar
when available, otherwise rebuilt via edge_factory, so a process
restart loses nothing the archive records. Unrestorable edges are
journaled explicitly, never dropped silently.
"""
import time

from ..kernel.contracts import Refused
from .valuation import lifecycle_costs, marginal_gain

__all__ = ["Lifecycle"]


def _edge_snapshot(edge):
    snap = edge.snapshot() if hasattr(edge, "snapshot") else None
    return {"key": [edge.source, edge.target], "snapshot": snap}


class Lifecycle:
    def __init__(self, store, scheduler, clock=time.time,
                 authority=None, principal="operator"):
        if authority is None:
            raise Refused("lifecycle requires authority: no unenforced mode")
        self.store = store
        self.scheduler = scheduler
        self.clock = clock
        self.authority = authority
        self.principal = principal
        self._dormant_edges = {}  # cell_id -> {(s,t): edge}, live cache

    def _check(self, token, cell_id, operation):
        if token is None:
            raise Refused("operation-bound permit required")
        self.authority.check(token, self.principal, "lifecycle",
                             cell_id, operation)

    def assess(self, cell_id, value_with, value_without, transfer_cost=0.0):
        """Record one contribution observation. Returns net gain."""
        net = marginal_gain(value_with, value_without) - transfer_cost
        self.scheduler.sunlight.observe(cell_id, net > 0)
        self.scheduler.sunlight.observe_gain(cell_id, net, 1.0)
        with self.store.transaction():
            try:
                rec = self.store.get("cell", cell_id)
            except Exception:
                rec = {"id": cell_id, "observations": 0, "net": 0.0, "state": "active"}
            rec["observations"] += 1
            rec["net"] = rec["net"] + net
            self.store.put("cell", cell_id, rec)
            self.store.event("cell-assessed", cell=cell_id, net=net)
        return net

    def dormancy_decision(self, maintain, dormant_maintain, rebuild,
                          prob_reuse, gamma=0.95):
        return lifecycle_costs(maintain, dormant_maintain, rebuild,
                               prob_reuse, gamma)

    def dorm(self, cell_id, token):
        """Archive a cell, then unschedule it. Permit op: dorm-cell."""
        self._check(token, cell_id, "dorm-cell")
        cell = self.scheduler.cells.get(cell_id)
        if cell is None:
            raise Refused("no such active cell")
        snap = cell.checkpoint()
        incident = [self.scheduler.edges[k] for k in self.scheduler.edges
                    if k[0] == cell_id or k[1] == cell_id]
        with self.store.transaction():
            self.store.put("archive", cell_id, {
                "id": cell_id, "kind": cell.kind,
                "snapshot": snap, "dormant_at": self.clock(),
                "edges": [_edge_snapshot(e) for e in incident]})
            try:
                rec = self.store.get("cell", cell_id)
            except Exception:
                rec = {"id": cell_id}
            rec["state"] = "dormant"
            self.store.put("cell", cell_id, rec)
            self.store.event("cell-dormant", cell=cell_id)
        # Only after persistence succeeds does the cell leave the
        # scheduler. A crash before this line leaves a scheduled cell
        # with a dormant archive, which wake() recovers by detaching.
        detached = self.scheduler.detach(cell_id)
        self._dormant_edges[cell_id] = detached["edges"]

    def wake(self, cell_id, cell_factory, token, edge_factory=None):
        """Rebuild, schedule, then mark active. Permit op: wake-cell."""
        self._check(token, cell_id, "wake-cell")
        with self.store.transaction():
            try:
                archived = self.store.get("archive", cell_id)
            except Exception:
                raise Refused("no such archived cell")
        try:
            state = self.store.get("cell", cell_id).get("state")
        except Exception:
            state = None
        if state == "active":
            raise Refused("already active: dorm first")
        if state == "retired":
            raise Refused("retired cells cannot wake")
        if cell_id in self.scheduler.cells:
            if state == "dormant":
                # Crash-recovery path: dorm persisted, detach never
                # ran. Detach the stale schedule entry and proceed.
                self.scheduler.detach(cell_id)
                self.store.event("cell-recovered", cell=cell_id,
                                 reason="dorm-detach-retry")
            else:
                raise Refused("already scheduled: dorm first")
        if state not in ("dormant", None):
            raise Refused("wake requires a dormant cell")
        cell = cell_factory(archived)
        if cell.id != cell_id:
            raise Refused("factory returned the wrong cell")
        self.scheduler.add_cell(cell)
        try:
            with self.store.transaction():
                rec = self.store.get("cell", cell_id)
                rec["state"] = "active"
                self.store.put("cell", cell_id, rec)
                self.store.event("cell-woken", cell=cell_id)
        except Exception:
            self.scheduler.detach(cell_id)
            raise
        # Relationships first: live cache, else archive + factory.
        # A rebuild adopts the archived evidence (relationship
        # history); a rollback keeps the live gate numbers. The two
        # paths are deliberately different: see EdgeAdapter.restore.
        edges = self._dormant_edges.pop(cell_id, None)
        if edges is None:
            edges = {}
            for entry in archived.get("edges", []):
                key = tuple(entry["key"])
                snap = entry.get("snapshot")
                if snap is not None and edge_factory is not None:
                    edge = edge_factory(key, snap)
                    if hasattr(edge, "evidence"):
                        edge.evidence = dict(snap.get("evidence", {}))
                    edges[key] = edge
                else:
                    self.store.event(
                        "edge-unrestored", cell=cell_id,
                        edge=list(key),
                        reason="no live cache and no factory/snapshot")
        for key, edge in edges.items():
            if any(endpoint not in self.scheduler.cells for endpoint in key):
                self.store.event("edge-unrestored", cell=cell_id, edge=list(key),
                                 reason="endpoint-unavailable; relationship remains archived")
                continue
            self.scheduler.edges[key] = edge
            self.store.event("edge-added", source=key[0], target=key[1],
                             restored=True)
        return cell

    def retire(self, cell_id, token):
        """Retire only a currently dormant cell. Permit op: retire-cell."""
        self._check(token, cell_id, "retire-cell")
        with self.store.transaction():
            try:
                self.store.get("archive", cell_id)
            except Exception:
                raise Refused("retire only after dormancy")
            try:
                rec = self.store.get("cell", cell_id)
            except Exception:
                raise Refused("retire only after dormancy")
            if rec.get("state") != "dormant":
                raise Refused("retire only a dormant cell")
            rec["state"] = "retired"
            self.store.put("cell", cell_id, rec)
            self.store.event("cell-retired", cell=cell_id)
        self._dormant_edges.pop(cell_id, None)
