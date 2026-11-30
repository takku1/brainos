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

from .contracts import Refused
from .valuation import ThompsonSunlight

__all__ = ["Scheduler"]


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

    def add_cell(self, cell):
        if cell.id in self.cells:
            raise Refused("cell already scheduled")
        self.cells[cell.id] = cell
        self.sunlight.register(cell.id)
        now = self.clock()
        self._push(cell.id, now + cell.period)
        self.store.event("cell-added", cell=cell.id, cell_kind=cell.kind)

    def add_edge(self, edge):
        self.edges[(edge.source, edge.target)] = edge
        self.store.event("edge-added", source=edge.source, target=edge.target)

    def _push(self, cell_id, due):
        self._seq += 1
        heapq.heappush(self._heap, (due, self._seq, cell_id))

    def step(self, slots=1, cost_per_tick=None):
        """Run up to `slots` due cells. Returns ids that ran."""
        now = self.clock()
        due = []
        while self._heap and self._heap[0][0] <= now and len(due) < slots * 3:
            _, _, cid = heapq.heappop(self._heap)
            if cid in self.cells:
                due.append(cid)
        if not due:
            return []
        if len(due) > slots:
            # Contention: sunlight, not FIFO. Guarantees exploration.
            due = self.sunlight.allocate(due, slots)
        ran = []
        for cid in due:
            cell = self.cells[cid]
            hold = None
            if cost_per_tick:
                hold = self.budgets.hold(self.budget_id, self.principal, cost_per_tick)
            try:
                emitted = cell.run(now)
            finally:
                if hold is not None:
                    # Spend what running cost; holding model keeps it simple.
                    self.budgets.charge(hold, cost_per_tick)
            for msg in emitted:
                self._route(msg, now)
            if self.medium is not None:
                self.medium.report_pressure(cid, cell.dropped)
            self._push(cid, now + cell.period)
            ran.append(cid)
            self.store.event("cell-ticked", cell=cid, tick=cell.ticks)
        # Cells that lost contention keep their place: requeue next tick.
        for cid in self.cells:
            if cid not in ran and not any(h[2] == cid for h in self._heap):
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
