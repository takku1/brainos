"""Viewers: the one owner of live-viewer delivery.

Subscribed SSE queues and the cached operator view of the last
committed cycle. With nobody subscribed the presentation is never built:
the live loop pays for presentation only when someone is watching, and
nothing here feeds a decision (doc 110: polling cannot change decisions).
"""
import json
import queue
from copy import deepcopy
import weakref


class Viewers:
    def __init__(self, engine):
        self.e = engine
        self.subs = []        # SSE queues of connected viewers
        self._last = None     # (cycle record, operator view) built for it
        self._committed = None
        self._owner = None
        self._budget = None

    def remember(self, core):
        """Retain one disposable read model, never another execution owner."""
        self._committed = deepcopy(core)
        self._owner = weakref.ref(self.e.forest)
        self._budget = self.e.runtime.budget_id
        self.invalidate()

    def committed(self):
        if (self._owner is None or self._owner() is not self.e.forest
                or self._budget != self.e.runtime.budget_id):
            return None
        return deepcopy(self._committed)

    def subscribe(self, q):
        if q.maxsize == 0:
            q.maxsize = 2
        self.subs.append(q)

    def unsubscribe(self, q):
        if q in self.subs:
            self.subs.remove(q)

    def view(self, core):
        """The operator snapshot for a committed cycle, built at most
        once (the SSE push and the step's caller share it)."""
        cached = self._last
        if cached is not None and cached[0] is core:
            return cached[1]
        snap = self.e.readouts.present(core)
        self._last = (core, snap)
        return snap

    def invalidate(self):
        """Forget the cached view: a new cycle was committed."""
        self._last = None

    def publish(self, core):
        """Push the cycle to live viewers. With none subscribed the
        presentation is never built."""
        if self.subs:
            self.broadcast({"type": "snapshot", "snapshot": self.view(core)})

    def broadcast(self, msg):
        """A slow viewer loses old snapshots, not its view of current state."""
        raw = json.dumps(msg)
        for q in list(self.subs):
            try:
                q.put_nowait(raw)
            except queue.Full:
                try:
                    q.get_nowait()
                except queue.Empty:
                    pass
                try:
                    q.put_nowait(raw)
                except queue.Full:
                    pass
