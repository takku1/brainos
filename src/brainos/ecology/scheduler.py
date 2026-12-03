"""Async scheduler: many clocks, one budget, no blocking.

Improvement over the 1.x runners: instead of dispatching tasks through
a process boundary, cells are heap-scheduled by next-due time
(`heapq`, O(log N) per tick), each tick charged against a budget
holding, and contended slots allocated by Thompson sampling over
marginal usefulness — so a young cell that never ran still draws a
canopy-gap slot instead of starving forever (the old greedy M-arm
deadlock). Queues are bounded; overflow is counted, never grown.
"""
import heapq
import time
import threading
from functools import wraps

from ..kernel.contracts import Refused  # noqa: F401  (re-exported for callers)
from ..kernel.development import spending
from .valuation import ThompsonSunlight

__all__ = ["Scheduler"]


def _unjournaled():
    """Ticks journal ``cell-ticked`` themselves; no separate spent event."""


def _activity_boundary(method):
    """Only the opt-in profile extends the shared state boundary."""
    @wraps(method)
    def call(self, *args, **kwargs):
        if self.activities is not None and self.activities.concurrent:
            with self.store.mutex:
                self.activities._profile_guard()
                return method(self, *args, **kwargs)
        return method(self, *args, **kwargs)
    return call


class Scheduler:
    def __init__(self, store, budgets, budget_id, principal,
                 clock=time.time, sunlight=None):
        self.store = store
        self.budgets = budgets
        self.budget_id = budget_id
        self.principal = principal
        self.clock = clock
        self.cells = {}
        self.edges = {}          # (source, target) -> Edge
        self._heap = []          # (due, seq, cell_id)
        self._seq = 0
        self.sunlight = sunlight or ThompsonSunlight()
        self.medium = None
        self.activities = None      # opt-in Rev3 dependency/state registry
        self._job_wave_lock = threading.Lock()

    def step_jobs(self, slots=1):
        """Dispatch bounded staged jobs without creating another scheduler.

        Least-recently-dispatched activity first; deadlines break ties.
        Fairness assumes a finite fixed ready set and terminating callbacks.
        Periodic step() remains unchanged for legacy/frozen workloads.
        """
        if type(slots) is not int or slots < 1:
            raise Refused("positive job slot count required")
        if self.activities is None:
            return []
        if self.activities.concurrent:
            return self._concurrent_jobs(slots)
        out = []
        for _ in range(slots):
            self.activities.reconcile()
            ready = self.activities.ready_jobs()
            if not ready:
                break
            selected = min(ready, key=lambda j: (
                j["last_dispatch"],
                float("inf") if j["deadline"] is None else j["deadline"],
                j["order"]))
            out.append(self.activities.execute(selected["id"]))
        return out

    def _concurrent_jobs(self, slots):
        # One bounded dispatcher in the existing Scheduler. Direct execute()
        # calls still obey the same per-cell/binding leases in Activities.
        if not self._job_wave_lock.acquire(blocking=False):
            return []
        try:
            from concurrent.futures import ThreadPoolExecutor
            out = []
            while len(out) < slots:
                self.activities.reconcile()
                ready = sorted(self.activities.ready_jobs(), key=lambda j: (
                    j["last_dispatch"],
                    float("inf") if j["deadline"] is None else j["deadline"], j["order"]))
                wave = self.activities.fit_jobs(ready, min(slots - len(out), self.activities.workers))
                if not wave:
                    break
                if len(wave) == 1:
                    results = [self.activities.execute(wave[0]["id"])]
                else:
                    with ThreadPoolExecutor(max_workers=len(wave)) as pool:
                        futures = [pool.submit(self.activities.execute, j["id"]) for j in wave]
                        results = [future.result() for future in futures]
                out.extend(results)
                if all(r["status"] in {"ready", "waiting", "running"} for r in results):
                    break  # contended/deferred work is not a reason to spin
            return out
        finally:
            self._job_wave_lock.release()

    @_activity_boundary
    def add_cell(self, cell):
        if cell.id in self.cells:
            raise Refused("cell already scheduled")
        try:
            retired = self.store.get("cell", cell.id).get("state") == "retired"
        except Refused:
            retired = False
        if retired:
            raise Refused("retired identity cannot be reused")
        self.cells[cell.id] = cell
        self.sunlight.register(cell.id)
        now = self.clock()
        self._push(cell.id, now + cell.period)
        self.store.event("cell-added", cell=cell.id, cell_kind=cell.kind)

    @_activity_boundary
    def add_edge(self, edge):
        self.edges[(edge.source, edge.target)] = edge
        self.store.event("edge-added", source=edge.source, target=edge.target)

    @_activity_boundary
    def detach(self, cell_id):
        """Remove a cell with its heap entries and incident edges.

        Returns {"edges": {(s, t): edge}} for archival. Heap entries
        are purged so dormant cells leave no stale deadlines.
        """
        import heapq
        cell = self.cells.pop(cell_id, None)
        if cell is None:
            from ..kernel.contracts import Refused
            raise Refused("no such scheduled cell")
        kept = [(d, s, c) for d, s, c in self._heap if c != cell_id]
        dropped = len(self._heap) - len(kept)
        self._heap = kept
        heapq.heapify(self._heap)
        incident = {k: e for k, e in self.edges.items()
                    if k[0] == cell_id or k[1] == cell_id}
        for k in incident:
            del self.edges[k]
        if self.activities is not None:
            self.activities.invalidate_cell(cell_id)
        self.store.event("cell-detached", cell=cell_id,
                         heap_dropped=dropped,
                         edges=[list(k) for k in incident])
        return {"cell": cell, "edges": incident,
                "heap_dropped": dropped}

    @_activity_boundary
    def attach(self, cell, edges=None):
        """Re-schedule a cell with its incident edges. Inverse of detach."""
        self.add_cell(cell)
        for key, edge in (edges or {}).items():
            self.edges[key] = edge
            self.store.event("edge-added", source=key[0], target=key[1],
                             restored=True)

    def _push(self, cell_id, due):
        self._seq += 1
        heapq.heappush(self._heap, (due, self._seq, cell_id))

    @_activity_boundary
    def step(self, slots=1, cost_per_tick=None):
        """Advance execution; failure leaves every live cell retryable."""
        deadlines = {cid: due for due, _, cid in self._heap}
        try:
            return self._step(slots, cost_per_tick)
        except BaseException:
            queued = {entry[2] for entry in self._heap}
            for cid, cell in self.cells.items():
                if cid not in queued:
                    self._push(cid, deadlines.get(cid, self.clock() + cell.period))
            raise

    def _step(self, slots=1, cost_per_tick=None):
        """Run up to `slots` due cells. Returns ids that ran.

        Deadline-preserving: a cell that loses contention or is
        skipped for lack of budget keeps its ORIGINAL due time, so
        contention never rewrites deadlines into systematic drift.
        Ran cells advance by period from their due time (catching up
        at most one period per tick; further overrun is counted as
        lateness in the journal). Overdue work is never dropped
        silently: skips are journaled with their lateness.
        """
        now = self.clock()
        due = []
        while self._heap and self._heap[0][0] <= now and len(due) < slots * 3:
            orig_due, _, cid = heapq.heappop(self._heap)
            if cid in self.cells:
                due.append((orig_due, cid))
        if not due:
            return []
        busy = []
        if self.activities is not None and self.activities.concurrent:
            busy = [(d, cid) for d, cid in due if self.activities.cell_busy(cid)]
            due = [(d, cid) for d, cid in due if not self.activities.cell_busy(cid)]
        if len(due) > slots:
            # Contention: sunlight sampling, not FIFO. Idle arms keep a
            # nonzero chance of light (exploration heuristic, no
            # guarantee); magnitude-per-cost ranking lives in
            # GainPerCost, not in this binary allocator.
            ids = [cid for _, cid in due]
            winners = set(self.sunlight.allocate(ids, slots))
            losers = busy + [(d, cid) for d, cid in due if cid not in winners]
            due = [(d, cid) for d, cid in due if cid in winners]
        else:
            losers = busy
        ran = []
        for orig_due, cid in due:
            cell = self.cells[cid]
            hold = None
            if cost_per_tick:
                try:
                    hold = self.budgets.hold(
                        self.budget_id, self.principal, cost_per_tick)
                except Refused:
                    # Unfunded tick: keep the original deadline, journal
                    # the skip with its lateness, run nothing.
                    self._push(cid, orig_due)
                    self.store.event("cell-skipped-budget", cell=cid,
                                     due=orig_due, now=now,
                                     late=max(0.0, now - orig_due))
                    continue
            before_tick = cell.checkpoint()
            if hold is None:
                emitted = cell.run(now)
            else:
                # Kernel settlement contract (ADR 0021): started before the
                # tick runs; a failed tick still pays its cost.
                try:
                    with spending(self.budgets, hold, cost_per_tick,
                                  _unjournaled, fail_cost=cost_per_tick):
                        emitted = cell.run(now)
                except BaseException:
                    # An unpaid tick (refused charge) leaves no state behind.
                    if self.store.get("holding", hold)["state"] != "SPENT":
                        cell.restore(before_tick)
                    raise
            for msg in emitted:
                self._route(msg, now)
            if self.medium is not None:
                self.medium.report_pressure(cid, cell.dropped)
            # Next deadline advances from the original due time, not
            # from now: preserves phase, no drift under contention.
            nxt = orig_due + cell.period
            while nxt <= now:
                nxt += cell.period
            self._push(cid, nxt)
            ran.append(cid)
            self.store.event("cell-ticked", cell=cid, tick=cell.ticks,
                             late=max(0.0, now - orig_due))
        # Cells that lost contention keep their original deadlines.
        queued = {h[2] for h in self._heap}
        for orig_due, cid in losers:
            if cid not in queued:
                self._push(cid, orig_due)
                queued.add(cid)
        queued = {h[2] for h in self._heap}
        ran_set = set(ran)
        for cid in self.cells:
            if cid not in ran_set and cid not in queued:
                self._push(cid, now + self.cells[cid].period)
        return ran

    def _route(self, msg, now):
        # Transport only: delivery with a timestamp. Any adaptation of
        # the payload lives in EdgeAdapter (forest layer), never here —
        # one edge concept, not two.
        body = msg.get("body")
        for (src, tgt) in self.edges:
            if src == msg.get("from") and tgt in self.cells:
                self.cells[tgt].offer({"from": src, "t": now, "body": body})
        if self.medium is not None and isinstance(body, dict) and "topic" in body:
            self.medium.publish(body["topic"], body.get("value"), now)
