"""Lifecycle: contribution-aware development, not survival of the fittest.

A cell is retained for what it adds — solo solves, teaching gains,
redundancy, failure detection, rare knowledge — measured as marginal
gain minus cost, with Thompson observations so quiet contributors are
not pruned on thin samples. Dormancy archives to the journal; nothing
learned is ever deleted, only woken or retired.
"""
import time

from .valuation import lifecycle_costs, marginal_gain

__all__ = ["Lifecycle"]


class Lifecycle:
    def __init__(self, store, scheduler, clock=time.time):
        self.store = store
        self.scheduler = scheduler
        self.clock = clock

    def assess(self, cell_id, value_with, value_without, transfer_cost=0.0):
        """Record one contribution observation. Returns net gain."""
        net = marginal_gain(value_with, value_without) - transfer_cost
        self.scheduler.sunlight.observe(cell_id, net > 0)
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

    def dorm(self, cell_id):
        """Archive a cell: checkpoint persisted, cell unscheduled."""
        cell = self.scheduler.cells.pop(cell_id, None)
        if cell is None:
            from .contracts import Refused
            raise Refused("no such active cell")
        with self.store.transaction():
            self.store.put("archive", cell_id, {
                "id": cell_id, "kind": cell.kind,
                "snapshot": cell.checkpoint(), "dormant_at": self.clock()})
            try:
                rec = self.store.get("cell", cell_id)
            except Exception:
                rec = {"id": cell_id}
            rec["state"] = "dormant"
            self.store.put("cell", cell_id, rec)
            self.store.event("cell-dormant", cell=cell_id)

    def wake(self, cell_id, cell_factory):
        from .contracts import Refused
        with self.store.transaction():
            try:
                archived = self.store.get("archive", cell_id)
            except Exception:
                raise Refused("no such archived cell")
            cell = cell_factory(archived)
            self.store.event("cell-woken", cell=cell_id)
        self.scheduler.add_cell(cell)
        with self.store.transaction():
            rec = self.store.get("cell", cell_id)
            rec["state"] = "active"
            self.store.put("cell", cell_id, rec)
        return cell

    def retire(self, cell_id):
        """Retire only after dormancy; the archive stays for lineage."""
        with self.store.transaction():
            from .contracts import Refused
            try:
                self.store.get("archive", cell_id)
            except Exception:
                raise Refused("retire only after dormancy")
            rec = self.store.get("cell", cell_id)
            rec["state"] = "retired"
            self.store.put("cell", cell_id, rec)
            self.store.event("cell-retired", cell=cell_id)
