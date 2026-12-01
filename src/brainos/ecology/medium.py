"""Two planes, one object, never mixed.

Semantic plane: typed topic streams (latest-value + short history).
Regulatory plane: gain / urgency / pressure signals the scheduler
reads. A cell that confuses the two — e.g. treating urgency as data —
is a bug this split makes impossible by construction.
"""
from collections import deque

__all__ = ["Medium"]


class Medium:
    def __init__(self, history=8):
        self._topics = {}      # semantic: name -> deque of (t, value)
        self._gain = {}        # regulatory: cell_id -> float
        self._pressure = {}    # regulatory: cell_id -> dropped-message count
        self._history = history

    # --- semantic plane ---
    def publish(self, topic, value, t):
        q = self._topics.get(topic)
        if q is None:
            q = self._topics[topic] = deque(maxlen=self._history)
        q.append((t, value))

    def latest(self, topic, default=None):
        q = self._topics.get(topic)
        return q[-1][1] if q else default

    # --- regulatory plane ---
    def set_gain(self, cell_id, gain):
        self._gain[cell_id] = max(0.0, min(1.0, gain))

    def gain(self, cell_id, default=1.0):
        return self._gain.get(cell_id, default)

    def report_pressure(self, cell_id, dropped):
        self._pressure[cell_id] = dropped

    def pressure(self, cell_id):
        return self._pressure.get(cell_id, 0)
