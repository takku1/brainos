"""Governed structural operations: spawn and retire cells.

Selection policy lives with the caller (demo division, future
developmental regulation); THIS module owns only the governance
boundary. Every structural mutation runs: operation-bound permit
-> reserve -> mutate registries atomically -> charge -> durable
journal. Refusal prevents the mutation; partial failure rolls
registries back; expenditure is kept either way.

Creation compute (training a child, evaluating candidates) is
NOT included: it is charged separately by whoever performs it.
The `cost` here covers registration, lineage recording, and
journal writes. If creation compute cannot yet be estimated,
callers must say so explicitly instead of hiding it in this
number.
"""
from ..kernel.contracts import Refused
from ..kernel.governance import governed

__all__ = ["spawn_cell", "retire_cell", "SPAWN_OP", "RETIRE_OP"]

SPAWN_OP = "spawn-cell"
RETIRE_OP = "retire-cell"


def spawn_cell(store, budgets, authority, principal, budget_id,
               forest, child, parent_id, born_cycle, reason,
               evidence=None, cost=0):
    """Register a caller-built child on every Forest registry.

    The child network itself is built by caller policy (it must
    already exist); governance covers registration only. All
    registry writes (nets, by_id, rho, last_trained, probe,
    slot_counts) plus the durable lineage record land in one
    store transaction; in-memory appends roll back if the
    transaction fails. Returns the lineage record.
    """
    rec = {"child": child.id, "parent": parent_id, "born": born_cycle,
           "reason": reason, "evidence": evidence or {}}

    def register():
        if child.id in forest.by_id:
            raise Refused("cell id already registered")
        with store.transaction():
            store.put("lineage", child.id, dict(rec))
            store.event("cell-spawned", cell=child.id,
                        parent=parent_id, born=born_cycle,
                        reason=reason)
        forest.nets.append(child)
        forest.by_id[child.id] = child
        try:
            forest.rho[child.id] = 0.0
            forest.last_trained[child.id] = born_cycle
            forest.probe[child.id] = float("inf")
            forest.slot_counts[child.id] = 0
        except BaseException:
            del forest.by_id[child.id]
            forest.nets.remove(child)
            raise
        return rec

    cost = int(cost)
    return governed(store, budgets, authority, principal, budget_id,
                    kind="lifecycle", target=child.id,
                    operation=SPAWN_OP, cap=cost, do=register,
                    journal=("spent", {"what": "cell-spawn"})
                    if cost > 0 else None)


def retire_cell(store, budgets, authority, principal, budget_id,
                forest, cell_id, reason, cost=0):
    """Remove a cell from every registry after durable archival.

    Persistence precedes unscheduling (same ordering as
    Lifecycle.dorm): the snapshot + lineage land in the store
    first; only then do registry entries move. Returns the
    archived record.
    """
    def retire():
        cell = forest.by_id.get(cell_id)
        if cell is None:
            raise Refused("no such registered cell")
        snap = cell.snapshot() if hasattr(cell, "snapshot") else None
        edges = [e.snapshot() for e in forest.edges.values()
                 if e.source == cell_id or e.target == cell_id]
        with store.transaction():
            store.put("archive", cell_id, {"id": cell_id,
                                           "snapshot": snap,
                                           "edges": edges,
                                           "reason": reason})
            store.event("cell-retired", cell=cell_id, reason=reason)
        removed_edges = [eid for eid, e in forest.edges.items()
                         if e.source == cell_id or e.target == cell_id]
        for eid in removed_edges:
            del forest.edges[eid]
        forest.nets.remove(cell)
        del forest.by_id[cell_id]
        for table in (forest.rho, forest.last_trained, forest.probe,
                      forest.slot_counts):
            table.pop(cell_id, None)
        return {"id": cell_id, "reason": reason,
                "edges_removed": len(edges)}

    cost = int(cost)
    return governed(store, budgets, authority, principal, budget_id,
                    kind="lifecycle", target=cell_id,
                    operation=RETIRE_OP, cap=cost, do=retire,
                    journal=("spent", {"what": "cell-retire"})
                    if cost > 0 else None)
