"""Live Runtime/Scheduler/Medium/Lifecycle/Cell bridge for the observatory.

Connects the running Forest population to BrainOS's real composition root
(``brainos.app.runtime.Runtime``) without modifying frozen ``src/``
experiment semantics:

- ``Runtime`` owns Store, Authority, Budgets (scheduler tick pool),
  Scheduler, Medium (two planes: semantic topics + regulatory
  gain/pressure), and Lifecycle.
- ``Runtime.open_forest`` opens the Forest inside the same governance
  root with a separate flops budget.
- Every live ``TinyNet`` has a paired ``Cell`` in ``Scheduler.cells``;
  each cycle steps ``Scheduler.step``, publishes semantic + regulatory
  signals on ``Medium``, and records real ``Lifecycle.assess``
  observations.
- ``Lifecycle.dorm`` / ``wake`` / ``retire`` run under operation-bound
  permits when DevOps suspends, reactivates, or retires a cell.
"""
from contextlib import suppress
import sqlite3

from brainos.ecology.cell import Cell
from brainos.ecology.edges import EdgeAdapter
from brainos.kernel.contracts import Refused


def _cell_step(state, params, msgs):
    """Non-blocking Cell tick: absorb delivered peer topics and advance state."""
    seen = list(state.get("recent_from") or [])
    for m in msgs:
        src = m.get("from")
        if src:
            if src in seen:
                seen.remove(src)   # most recent sender moves to the end
            seen.append(src)
    new_state = dict(state)
    new_state["recent_from"] = seen[-8:]
    new_state["inbox_processed"] = state.get("inbox_processed", 0) + len(msgs)
    topic = "cell:" + str(state.get("id", "?"))
    out = [{"topic": topic, "value": {
        "mse": state.get("mse"),
        "status": state.get("status"),
        "slots": state.get("slots", 0),
    }}]
    return new_state, out


class ForestCell(Cell):
    """Runtime mirror of one Forest net. Its competence version is the
    net's own (ADR 0021 S2); ``params`` stays a display descriptor."""
    __slots__ = ("net",)

    def competence_version(self):
        return self.net.competence_version()


def _make_cell(net, cycle):
    cell = ForestCell(
        net.id, period=1.0, step_fn=_cell_step, kind="tinynet",
        state={"id": net.id, "mse": None, "status": "idle",
               "slots": 0, "born": getattr(net, "born_cycle", cycle),
               "inbox_processed": 0, "recent_from": []},
        params={"n_hidden": net.n_hidden, "n_params": net.n_params()},
    )
    cell.net = net
    return cell


def sync_runtime(runtime, forest, statuses=None):
    """Synchronize live Forest nets and edges with Runtime.scheduler."""
    sch = runtime.scheduler
    live_ids = {n.id for n in forest.nets}
    # Detach cells removed permanently (dormant cells were already detached
    # by Lifecycle.dorm; only prune/remove leaves them here).
    for cid in list(sch.cells):
        if cid not in live_ids:
            sch.detach(cid)
    with runtime.store.transaction():   # one commit for the whole sync
        for n in forest.nets:
            cell = sch.cells.get(n.id)
            if cell is None:
                cell = _make_cell(n, forest.cycle)
                sch.add_cell(cell)
            try:
                rec = runtime.store.get("cell", n.id)
            except Refused:
                rec = {"id": n.id}
            if "observations" not in rec or "net" not in rec \
                    or "state" not in rec:
                rec["observations"] = cell.state.get("lc_obs", 0)
                rec["net"] = cell.state.get("lc_net", 0.0)
                rec.setdefault("state", "active")
                runtime.store.put("cell", n.id, rec)
            else:
                cell.state["lc_obs"] = rec["observations"]
                cell.state["lc_net"] = rec["net"]
            # Retired peers can never send again: drop them from the
            # recent-sender readout instead of listing dead cells.
            if cell.state.get("recent_from"):
                cell.state["recent_from"] = [
                    c for c in cell.state["recent_from"] if c in live_ids]
    for n in forest.nets:
        cell = sch.cells[n.id]
        mse = forest.probe.get(n.id)
        cell.state["mse"] = (mse if isinstance(mse, (int, float))
                              and mse == mse and mse != float("inf")
                              else None)
        cell.state["status"] = (statuses or {}).get(n.id, "idle")
        cell.state["slots"] = forest.slot_counts.get(n.id, 0)
        cell.params["n_hidden"] = n.n_hidden
        cell.params["n_params"] = n.n_params()
        if isinstance(cell, ForestCell):
            cell.net = n   # another object under this id is another version
    # Mirror active Forest edges into Scheduler.edges for message routing.
    active_keys = {(e.source, e.target): e for e in forest.edges.values()
                   if e.state == "active"
                   and e.source in live_ids and e.target in live_ids}
    for k in list(sch.edges):
        if k not in active_keys:
            del sch.edges[k]
    for k, e in active_keys.items():
        if k not in sch.edges:
            sch.edges[k] = e


def tick_runtime(runtime, forest, regime, statuses=None, lift=None,
                 prev_probe=None):
    """Step Scheduler + publish Medium signals + record Lifecycle.assess."""
    sync_runtime(runtime, forest, statuses=statuses)
    sch = runtime.scheduler
    med = sch.medium
    now = runtime.clock()
    if med is not None:
        med.publish("regime", regime, now)
        med.publish("cycle", forest.cycle, now)
        finite = [v for v in (forest.probe.get(n.id) for n in forest.nets)
                  if isinstance(v, (int, float)) and v == v
                  and v != float("inf")]
        if finite:
            med.publish("avg_mse", sum(finite) / len(finite), now)
        for n in forest.nets:
            mse = forest.probe.get(n.id)
            if isinstance(mse, (int, float)) and mse == mse \
                    and mse != float("inf"):
                med.set_gain(n.id, 1.0 / (1.0 + max(0.0, mse)))
            else:
                med.set_gain(n.id, 0.5)
    ran = sch.step(slots=max(1, len(forest.nets)), cost_per_tick={"ticks": 1})
    # Lifecycle contribution assessment from real measured deltas only
    # (consultation lift or probe improvement vs prior cycle).
    for n in forest.nets:
        mse = forest.probe.get(n.id)
        if not (isinstance(mse, (int, float)) and mse == mse
                and mse != float("inf")):
            continue
        if lift and n.id in lift and lift[n.id] != 0.0:
            # lift = stripped - full (>0 means edges helped this cell)
            delta = runtime.lifecycle.assess(
                n.id, value_with=-mse,
                value_without=-(mse + lift[n.id]), transfer_cost=0.0)
            c = sch.cells.get(n.id)
            if c is not None:
                c.state["lc_obs"] = c.state.get("lc_obs", 0) + 1
                c.state["lc_net"] = c.state.get("lc_net", 0.0) + delta
        elif prev_probe and n.id in prev_probe:
            pm = prev_probe[n.id]
            if isinstance(pm, (int, float)) and pm == pm \
                    and pm != float("inf"):
                delta = runtime.lifecycle.assess(
                    n.id, value_with=-mse, value_without=-pm,
                    transfer_cost=0.0)
                c = sch.cells.get(n.id)
                if c is not None:
                    c.state["lc_obs"] = c.state.get("lc_obs", 0) + 1
                    c.state["lc_net"] = c.state.get("lc_net", 0.0) + delta
    return ran


def dorm_cell(runtime, net_id):
    """Invoke Lifecycle.dorm under an operation-bound permit."""
    if net_id not in runtime.scheduler.cells:
        return False
    tok = runtime.permit("lifecycle", net_id, "dorm-cell")
    runtime.lifecycle.dorm(net_id, tok)
    return True


def wake_cell(runtime, net, forest):
    """Invoke Lifecycle.wake for a suspended net, rebuilding its Cell."""
    tok = runtime.permit("lifecycle", net.id, "wake-cell")
    try:
        runtime.lifecycle.wake(
            net.id, lambda _arch: _make_cell(net, forest.cycle), tok,
            edge_factory=lambda key, snap: _restore_edge(key, snap))
        return True
    except Refused:
        return False


def _restore_edge(key, snap):
    e = EdgeAdapter("e%s->%s" % (key[0], key[1]), key[0], key[1])
    if snap:
        e.restore(snap)
    return e


def retire_cell(runtime, net_id):
    """Invoke Lifecycle.retire on a currently dormant cell."""
    tok = runtime.permit("lifecycle", net_id, "retire-cell")
    try:
        runtime.lifecycle.retire(net_id, tok)
        return True
    except Refused:
        return False


def runtime_summary(runtime):
    """Read-only summary of live Runtime, Scheduler, Medium, Lifecycle."""
    sch = runtime.scheduler
    med = sch.medium
    try:
        tick_rec = runtime.store.get("budget", runtime.budget_id)
        ticks_spent = (tick_rec.get("spent") or {}).get("ticks", 0)
        ticks_avail = (tick_rec.get("available") or {}).get("ticks", 0)
    except Exception:
        ticks_spent, ticks_avail = 0, 0
    states = {"active": 0, "dormant": 0, "retired": 0}
    assessments = 0
    with suppress(sqlite3.Error):   # monitor only: zeros if unreadable
        db = runtime.store.db
        for st, n in db.execute(
                "SELECT COALESCE(json_extract(body,'$.state'),'active'), COUNT(*)"
                " FROM records WHERE kind='cell' GROUP BY 1"):
            states[st] = states.get(st, 0) + n
        assessments = db.execute(
            "SELECT COALESCE(SUM(COALESCE(json_extract(body,'$.observations'),0)),0)"
            " FROM records WHERE kind='cell'").fetchone()[0]
    topics = {}
    if med is not None:
        for k in med._topics:
            topics[k] = med.latest(k)
    return {
        "scheduler_cells": len(sch.cells),
        "scheduler_edges": len(sch.edges),
        "scheduler_heap_depth": len(sch._heap),
        "scheduler_ticks_total": sum(c.ticks for c in sch.cells.values()),
        "scheduler_dropped_total": sum(c.dropped for c in sch.cells.values()),
        "tick_budget_spent": ticks_spent,
        "tick_budget_available": ticks_avail,
        "cells": {
            cid: {
                "ticks": c.ticks, "dropped": c.dropped,
                "inbox_len": c.inbox_len(), "period": c.period,
                "gain": (med.gain(cid) if med is not None else None),
                "pressure": (med.pressure(cid) if med is not None else 0),
                "inbox_processed": c.state.get("inbox_processed", 0),
                "recent_from": list(c.state.get("recent_from") or []),
            }
            for cid, c in sch.cells.items()
        },
        "medium": {
            "topics": topics,
            "gains": dict(med._gain) if med is not None else {},
            "pressures": dict(med._pressure) if med is not None else {},
        },
        "lifecycle": {
            "states": states,
            "dormant_cached": len(runtime.lifecycle._dormant_edges),
            "assessments": assessments,
        },
    }
