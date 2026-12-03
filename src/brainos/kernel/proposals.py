"""Proposal lifecycle + joint reference selector (Rev2 Sections 07/16).

A Proposal never mutates the world. It carries everything the trusted
kernel needs to authorize, reserve, execute, and verify it exactly once.
Unknown benefit means bounded investigation, never fabricated value.
"""

import math

from .contracts import Refused, encode, quantities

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
        if "schema" in self:
            if type(self["schema"]) is not int or self["schema"] != 2:
                raise Refused("unsupported proposal schema")
            validate_proposal_v2(self)
        self.lifecycle = Lifecycle()


def validate_proposal_v2(proposal, *, purpose_reader=None, require_purpose=False):
    """Opt-in envelope; legacy Proposal/candidate callers remain unchanged."""
    if (not isinstance(proposal, dict) or type(proposal.get("schema")) is not int
            or proposal.get("schema") != 2):
        raise Refused("unsupported proposal schema")
    required = {"id", "objective", "candidate", "resources", "principal", "purpose", "activity", "operation", "context_epoch",
                "versions", "evidence", "reference", "valuation", "future_resources",
                "trial", "recovery_owner", "conflict"}
    if required - set(proposal):
        raise Refused("proposal v2 missing " + repr(sorted(required - set(proposal))))
    for key in ("principal", "purpose", "activity", "operation", "recovery_owner", "conflict"):
        if not isinstance(proposal[key], str) or not proposal[key]:
            raise Refused("proposal v2 requires " + key)
    if type(proposal["context_epoch"]) is not int or proposal["context_epoch"] < 0:
        raise Refused("nonnegative context epoch required")
    quantities(proposal["resources"])
    quantities(proposal["future_resources"])
    if not isinstance(proposal["versions"], dict) or any(
            not isinstance(k, str) or not k or not isinstance(v, str) or not v
            for k, v in proposal["versions"].items()):
        raise Refused("typed applicability versions required")
    evidence = proposal["evidence"]
    if (not isinstance(evidence, list) or any(not isinstance(e, str) or not e for e in evidence)
            or len(set(evidence)) != len(evidence)):
        raise Refused("distinct evidence roots required")
    ref = proposal["reference"]
    if not isinstance(ref, dict) or set(ref) != {"id", "version"} or any(
            not isinstance(v, str) or not v for v in ref.values()):
        raise Refused("versioned continue reference required")
    val = proposal["valuation"]
    if not isinstance(val, dict) or set(val) != {
            "status", "reason", "benefit", "uncertainty", "risk", "horizon", "unit", "rates"}:
        raise Refused("explicit valuation contract required")
    if val["status"] not in ("known", "unknown", "incomparable"):
        raise Refused("invalid valuation status")
    if not isinstance(val["unit"], str) or not val["unit"]:
        raise Refused("declared utility unit required")
    def number(x, nonnegative=False):
        return (type(x) in (int, float) and math.isfinite(x) and (not nonnegative or x >= 0))
    if not number(val["horizon"], True) or val["horizon"] == 0 or not number(val["risk"], True):
        raise Refused("finite horizon and nonnegative risk required")
    if val["status"] == "known":
        if not number(val["benefit"]) or not number(val["uncertainty"], True):
            raise Refused("known value requires benefit and uncertainty")
    elif (val["benefit"] is not None or val["uncertainty"] is not None
          or not isinstance(val["reason"], str) or not val["reason"]):
        raise Refused("unknown value requires a reason, not a fabricated score")
    units = set(proposal["resources"]) | set(proposal["future_resources"])
    if not isinstance(val["rates"], dict) or set(val["rates"]) != units or any(
            not number(v, True) for v in val["rates"].values()):
        raise Refused("declared utility conversion for every resource unit required")
    trial = proposal["trial"]
    if not isinstance(trial, dict) or set(trial) != {"limit", "stop", "evaluate", "promote"}:
        raise Refused("bounded trial and independent qualification rule required")
    if type(trial["limit"]) is not int or trial["limit"] < 1 or any(
            not isinstance(trial[k], str) or not trial[k] for k in ("stop", "evaluate", "promote")):
        raise Refused("invalid trial contract")
    if type(require_purpose) is not bool:
        raise Refused('explicit purpose-resolution flag required')
    if require_purpose:
        if purpose_reader is None:
            raise Refused('trusted purpose reader required')
        purpose = purpose_reader.resolve(proposal['purpose'], proposal.get('purpose_version'))
        if val['unit'] != purpose['utility_unit'] or val['horizon'] > purpose['horizon']:
            raise Refused('proposal unit/horizon exceeds authorized purpose contract')
    encode(proposal)
    return proposal


def knapsack_reference(items, budget, *, value="value", cost="cost", group=None):
    """Small exact 0/1 knapsack over the feasible set (incl. no-op).

    items: [{id, value, cost}]. Returns (chosen_ids, total_value).
    When group names an item field, admit at most one item with each
    group value. Costs and budget are finite nonnegative scalars; do
    not round fractional costs into free work. Values must be finite.
    Greedy value/cost fails for indivisible/complementary proposals;
    this reference is exact at small n and documents what the
    distributed negotiator must approximate. No-op (empty set) is
    always feasible with value 0.
    """
    items = list(items)
    if (isinstance(budget, bool) or not isinstance(budget, (int, float))
            or not math.isfinite(budget) or budget < 0):
        raise ValueError("finite nonnegative budget required")
    for item in items:
        for field in (value, cost):
            amount = item[field]
            if (isinstance(amount, bool) or not isinstance(amount, (int, float))
                    or not math.isfinite(amount)):
                raise ValueError("finite numeric item value and cost required")
        if item[cost] < 0:
            raise ValueError("nonnegative item cost required")
    best_val, best_cost, best_set = 0.0, 0, []
    for mask in range(1 << len(items)):
        total_c, total_v, chosen, seen = 0, 0.0, [], set()
        for i, item in enumerate(items):
            if mask & (1 << i):
                if group is not None:
                    key = item[group]
                    if key in seen:
                        break
                    seen.add(key)
                total_c += item[cost]
                total_v += float(item[value])
                chosen.append(item["id"])
        else:
            if total_c <= budget and (total_v > best_val
                    or (total_v == best_val and total_c < best_cost)):
                best_val, best_cost, best_set = total_v, total_c, chosen
    return best_set, best_val
