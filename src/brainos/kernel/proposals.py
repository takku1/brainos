"""Proposal lifecycle + joint reference selector (Rev2 Sections 07/16).

A Proposal never mutates the world. It carries everything the trusted
kernel needs to authorize, reserve, execute, and verify it exactly once.
Unknown benefit means bounded investigation, never fabricated value.
"""

from .contracts import Refused

__all__ = ["Proposal", "Lifecycle", "knapsack_reference"]

TERMINAL = ("verified", "retained", "abandoned", "blocked")


class Lifecycle:
    """Tiny proposal state machine with expected-vs-measured outcome."""

    STAGES = ("proposed", "prioritized", "authorized", "executed",
              "verified", "retained", "abandoned", "blocked")

    def __init__(self):
        self.stage = "proposed"
        self.expected = None
        self.measured = None
        self.reason = None

    def advance(self, stage, *, expected=None, measured=None, reason=None):
        if self.stage in TERMINAL:
            raise Refused("proposal lifecycle is terminal")
        if stage not in self.STAGES:
            raise Refused("unknown proposal stage")
        self.stage = stage
        if expected is not None:
            self.expected = float(expected)
        if measured is not None:
            self.measured = float(measured)
        if reason is not None:
            self.reason = reason
        return self.stage


class Proposal(dict):
    """Versioned executable intent: objective + candidate + resources.

    Fields: id, objective, candidate, effects, resources, deadline,
    preconditions, rollback, idempotency_key. Stored as a dict so it
    stays JSON-safe in the journal.
    """

    REQUIRED = ("id", "objective", "candidate", "resources")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.REQUIRED:
            if field not in self:
                raise Refused("proposal missing %s" % field)
        self.setdefault("effects", {})
        self.setdefault("deadline", None)
        self.setdefault("preconditions", {})
        self.setdefault("rollback", None)
        self.setdefault("idempotency_key", self.get("id"))
        self.lifecycle = Lifecycle()


def knapsack_reference(items, budget, *, value="value", cost="cost"):
    """Small exact 0/1 knapsack over the feasible set (incl. no-op).

    items: [{id, value, cost}]. Returns (chosen_ids, total_value).
    Greedy value/cost fails for indivisible/complementary proposals;
    this reference is exact at small n and documents what the
    distributed negotiator must approximate. No-op (empty set) is
    always feasible with value 0.
    """
    items = list(items)
    budget = int(budget)
    best_val, best_set = 0.0, []
    for mask in range(1 << len(items)):
        total_c, total_v, chosen = 0, 0.0, []
        for i, item in enumerate(items):
            if mask & (1 << i):
                total_c += int(item[cost])
                total_v += float(item[value])
                chosen.append(item["id"])
        if total_c <= budget and total_v > best_val:
            best_val, best_set = total_v, chosen
    return best_set, best_val
