"""Viewers: the one owner of live-viewer delivery.

Subscribed SSE queues and the cached operator view of the last
committed cycle. With nobody subscribed the presentation is never built:
the live loop pays for presentation only when someone is watching, and
nothing here feeds a decision (doc 110: polling cannot change decisions).
"""
import json
import queue


class Viewers:
    def __init__(self, engine):
        self.e = engine
        self.subs = []        # SSE queues of connected viewers
        self._last = None     # (cycle record, operator view) built for it

    def subscribe(self, q):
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
        """Send one message to every viewer; a full queue drops it."""
        raw = json.dumps(msg)
        for q in list(self.subs):
            try:
                q.put_nowait(raw)
            except queue.Full:
                pass
