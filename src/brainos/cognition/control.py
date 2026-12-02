"""Progress contracts for cycle-driven control and evidence-dependent trials.

Observation does not call these transitions. A caller declares the authoritative
cycle and, where appropriate, an experimental deadline; an absent participant
invalidates immediately rather than waiting for that deadline.
"""
import copy
import json
import math


class CycleGate:
    def __init__(self, last_cycle=None):
        self.last_cycle = last_cycle

    def claim(self, cycle):
        if type(cycle) is not int or cycle < 0:
            raise ValueError("nonnegative environment cycle required")
        if self.last_cycle is not None and cycle <= self.last_cycle:
            return False
        self.last_cycle = cycle
        return True


class EvidenceTrial:
    TERMINAL = frozenset({"completed", "invalidated", "cancelled", "failed"})

    def __init__(self, participants, *, started, required=5, deadline=None,
                 versions=None):
        self.participants = list(dict.fromkeys(participants))
        if not self.participants or required < 1 or type(required) is not int:
            raise ValueError("participants and positive evidence quota required")
        if type(started) is not int or started < 0 \
                or (deadline is not None and deadline < started):
            raise ValueError("invalid trial interval")
        self.started, self.required, self.deadline = started, required, deadline
        self.versions = copy.deepcopy(versions)
        self.samples = {p: [] for p in self.participants}
        self.seen = {p: [] for p in self.participants}
        self.status, self.reason = "pending", None
        self.last_cycle = started

    def terminate(self, status, reason):
        if status not in self.TERMINAL:
            raise ValueError("terminal status required")
        if self.status == "pending":
            self.status, self.reason = status, reason
        return self.status

    def advance(self, *, cycle, live, evidence=None, evidence_id=None, versions=None):
        if self.status in self.TERMINAL:
            return self.status
        if cycle < self.last_cycle:
            raise ValueError("trial clock moved backwards")
        self.last_cycle = cycle
        missing = set(self.participants) - set(live)
        if missing:
            return self.terminate("invalidated", "participant-unavailable")
        if self.versions is not None and versions != self.versions:
            return self.terminate("invalidated", "stale-assumptions")
        if self.deadline is not None and cycle > self.deadline:
            return self.terminate("cancelled", "evidence-window-expired")
        if evidence_id is not None:
            identity = json.dumps(evidence_id, sort_keys=True, allow_nan=False)
            for participant in self.participants:
                value = (evidence or {}).get(participant)
                if isinstance(value, bool) or not isinstance(value, (int, float)) \
                        or not math.isfinite(value):
                    continue
                if identity not in self.seen[participant] \
                        and len(self.samples[participant]) < self.required:
                    self.samples[participant].append(value)
                    self.seen[participant].append(identity)
        if all(len(values) >= self.required for values in self.samples.values()):
            self.terminate("completed", "evidence-quota-met")
        return self.status

    def snapshot(self):
        return copy.deepcopy(self.__dict__)

    @classmethod
    def restore(cls, state):
        obj = cls(state["participants"], started=state["started"],
                  required=state["required"], deadline=state["deadline"],
                  versions=state.get("versions"))
        obj.samples = {p: list(state["samples"].get(p, []))[:obj.required]
                       for p in obj.participants}
        obj.seen = {p: list(state["seen"].get(p, []))[:obj.required]
                    for p in obj.participants}
        obj.status, obj.reason = state["status"], state["reason"]
        obj.last_cycle = state["last_cycle"]
        return obj
