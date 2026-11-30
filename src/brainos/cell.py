"""Developmental cell: the single execution primitive.

A cell is persistent state + trainable params + a native period. It
reads timestamped messages, updates state, emits outputs. It never
blocks on another cell; missed inputs simply mean running on the last
known state. Subclass or supply `step_fn` — the runtime only sees this
protocol, never the internals (tiny net, controller, or algorithm).
"""
from collections import deque

__all__ = ["Cell"]


class Cell:
    __slots__ = ("id", "period", "state", "params", "inbox",
                 "ticks", "dropped", "kind", "_step")

    def __init__(self, cell_id, period, step_fn=None, kind="generic",
                 state=None, params=None, inbox_max=64):
        self.id = cell_id
        self.period = period            # native timescale, seconds
        self.state = dict(state or {})  # h(t): persistent, checkpointable
        self.params = dict(params or {})  # theta: trainable
        self.inbox = deque(maxlen=inbox_max)
        self.ticks = 0
        self.dropped = 0
        self.kind = kind
        self._step = step_fn or (lambda h, p, msgs: (h, []))

    def inbox_len(self):
        return len(self.inbox)

    def offer(self, message):
        """Bounded, non-blocking. Drop-oldest is automatic via maxlen;
        count it so the scheduler can see pressure."""
        if len(self.inbox) == self.inbox.maxlen:
            self.dropped += 1
        self.inbox.append(message)

    def run(self, now):
        """One native tick. Returns emitted messages (possibly [])."""
        msgs = list(self.inbox)
        self.inbox.clear()
        state, out = self._step(self.state, self.params, msgs)
        self.state = state
        self.ticks += 1
        return [{"from": self.id, "t": now, "body": b} for b in out]

    def checkpoint(self):
        return {"state": dict(self.state), "params": dict(self.params),
                "ticks": self.ticks}

    def restore(self, snap):
        self.state = dict(snap["state"])
        self.params = dict(snap["params"])
        self.ticks = snap.get("ticks", 0)
