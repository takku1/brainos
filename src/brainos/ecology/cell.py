"""Developmental cell: the single execution primitive.

A cell is persistent state + trainable params + a native period. It
reads timestamped messages, updates state, emits outputs. It never
blocks on another cell; missed inputs simply mean running on the last
known state. Subclass or supply `step_fn` — the runtime only sees this
protocol, never the internals (tiny net, controller, or algorithm).
"""
from collections import deque
from copy import deepcopy
import math

from ..kernel.contracts import Refused

__all__ = ["Cell"]


class Cell:
    __slots__ = ("id", "period", "state", "params", "inbox",
                 "ticks", "dropped", "kind", "_step")

    def __init__(self, cell_id, period, step_fn=None, kind="generic",
                 state=None, params=None, inbox_max=64):
        self._validate_clock(period, inbox_max)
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
        before = self.checkpoint()
        msgs = list(self.inbox)
        self.inbox.clear()
        try:
            state, out = self._step(self.state, self.params, msgs)
            emitted = [{"from": self.id, "t": now, "body": b} for b in out]
        except BaseException:
            self.restore(before)
            raise
        self.state = state
        self.ticks += 1
        return emitted

    @staticmethod
    def _validate_clock(period, inbox_max):
        try:
            valid = (isinstance(period, (int, float)) and not isinstance(period, bool)
                     and math.isfinite(period) and period > 0)
        except OverflowError:
            valid = False
        if not valid:
            raise Refused("native period must be finite and positive")
        if type(inbox_max) is not int or inbox_max < 0:
            raise Refused("inbox capacity must be a nonnegative integer")

    def checkpoint(self):
        return deepcopy({"state": self.state, "params": self.params,
                         "ticks": self.ticks, "inbox": list(self.inbox),
                         "inbox_max": self.inbox.maxlen, "dropped": self.dropped,
                         "period": self.period, "kind": self.kind})

    def restore(self, snap):
        self._validate_clock(snap.get("period", self.period),
                             snap.get("inbox_max", self.inbox.maxlen))
        self.state = deepcopy(snap["state"])
        self.params = deepcopy(snap["params"])
        self.ticks = snap.get("ticks", 0)
        self.inbox = deque(deepcopy(snap.get("inbox", [])),
                           maxlen=snap.get("inbox_max", self.inbox.maxlen))
        self.dropped = snap.get("dropped", 0)
        self.period = snap.get("period", self.period)
        self.kind = snap.get("kind", self.kind)
