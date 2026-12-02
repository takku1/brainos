"""Valuation: the folded-in economics. Pure helpers, no runtime state.

This is where the old standalone economics track lives on — as
functions called by the scheduler and lifecycle, not as a second
system. Lessons baked in: rank by marginal contribution (uniform error
does not bound regret), price teaching net of transfer, and never use
greedy allocation over idle arms (it deadlocks; Thompson explores).
"""
import math
import random


CATEGORIES = ("initialization", "inference", "transport",
              "memory", "accelerator", "overhead")


def scalar_cost(rates, cost):
    """K(e) = r . k(e) under a declared conversion schedule."""
    return sum(r * cost.get(k, 0.0) for r, k in zip(rates, CATEGORIES))


def marginal_gain(value_with, value_without):
    """Contribution of a change-set: Delta = V(with) - V(without)."""
    return value_with - value_without


def voi_net(evsi, cost):
    """Net value of an epistemic/teaching action: EVSI minus transfer cost."""
    return evsi - cost


def lifecycle_costs(maintain, dormant_maintain, rebuild, prob_reuse, gamma):
    """Order retain / dormant / prune by expected cost. Returns (best, costs)."""
    horizon = 1.0 - gamma * (1.0 - prob_reuse)
    costs = {"retain": maintain / horizon,
             "dormant": (dormant_maintain + gamma * prob_reuse * rebuild) / horizon,
             "prune": gamma * prob_reuse * rebuild / horizon}
    return min(costs, key=costs.get), costs


def regret(chosen_value, best_value):
    return best_value - chosen_value


# -- Developmental candidate contract (doc 62 sec.5) -----------------
# A shared RECORD for evaluating operational/developmental
# alternatives (execute, acquire information, form a relationship,
# expand capacity, create a capability, ...). The contract is
# shared; estimators are per operation class and are NOT collapsed
# into one scalar here. Unknown value (benefit None) is a distinct
# state from negative value, and stays distinguishable downstream.
CANDIDATE_FIELDS = ("operation", "purpose", "deficiency",
                    "hypothesis", "evidence", "benefit",
                    "uncertainty", "cost_now", "cost_future",
                    "risk", "evaluation", "retention")


def candidate(operation, purpose, deficiency, hypothesis,
              evidence=None, benefit=None, uncertainty=None,
              cost_now=0.0, cost_future=0.0, risk=0.0,
              evaluation=None, retention=None, estimator=None):
    """Build one candidate record. benefit=None means UNKNOWN
    (unestimable yet), never zero. estimator names the per-class
    estimator that produced benefit/uncertainty, so unlike classes
    are never silently compared as if identically measured."""
    rec = {"operation": operation, "purpose": purpose,
           "deficiency": deficiency, "hypothesis": hypothesis,
           "evidence": list(evidence or []), "benefit": benefit,
           "uncertainty": uncertainty, "cost_now": cost_now,
           "cost_future": cost_future, "risk": risk,
           "evaluation": evaluation, "retention": retention,
           "estimator": estimator}
    validate_candidate(rec)
    return rec


def validate_candidate(rec):
    missing = [k for k in CANDIDATE_FIELDS if k not in rec]
    if missing:
        raise ValueError("candidate missing fields: %s" % missing)
    if rec["benefit"] is not None and rec["uncertainty"] is None:
        raise ValueError("a benefit estimate without uncertainty "
                         "is a point score in disguise; refuse it")
    return rec


def candidate_unknown(rec):
    """True when value cannot yet be estimated (distinct from a
    negative estimate, which is a measured reason to reject)."""
    return rec.get("benefit") is None


def candidate_net(rec):
    """Net value ONLY when estimable: benefit - costs - risk.
    Returns None for unknown candidates; callers must handle
    unknown explicitly (measure, defer, or bound a trial), never
    treat it as zero or negative."""
    if candidate_unknown(rec):
        return None
    return (rec["benefit"] - rec["cost_now"] - rec["cost_future"]
            - rec["risk"])


def proposal_net(proposal, *, principal, epoch, versions, reference, horizon, unit, rates):
    """Compare only matching v2 envelopes; unknown/incomparable stays None.

    This is a value estimate, not permission or a resource reservation. Legacy
    scalar candidate_net remains unchanged for frozen controls.
    """
    from ..kernel.contracts import Refused
    from ..kernel.proposals import validate_proposal_v2
    validate_proposal_v2(proposal)
    if (proposal["principal"] != principal or proposal["context_epoch"] != epoch
            or proposal["versions"] != versions):
        raise Refused("stale or unauthorized proposal applicability")
    val = proposal["valuation"]
    if (proposal["reference"] != reference or val["horizon"] != horizon or val["unit"] != unit
            or val["rates"] != rates
            or val["status"] != "known"):
        return None
    cost = sum(val["rates"][k] * amount for field in ("resources", "future_resources")
               for k, amount in proposal[field].items())
    return val["benefit"] - val["risk"] - cost


class ThompsonSunlight:
    """Beta-Bernoulli sunlight allocator over cell marginal values.

    LIMITED BASELINE: each arm tracks (success, trials) on WHETHER its
    marginal gain was positive when run -- the probability of any
    improvement, not the expected magnitude of gain per unit of
    resource. Two arms with the same win rate but 100x different
    gains-per-flop look identical here. Prefer GainPerCost when the
    decision needs expected productivity per resource unit.

    Sampling from the posterior gives every arm -- including never-run
    young cells via the canopy prior -- a nonzero chance of light,
    which greedy cannot offer. That is an exploration heuristic over
    idle arms, not a guarantee: thinly sampled arms can still wait.
    """

    def observe_gain(self, cell_id, gain, cost=1.0):
        """Record a magnitude observation for GainPerCost accounting.

        Kept on the same object so runtime layers can upgrade from the
        binary baseline without changing the observation call sites.
        """
        self.gains.observe(cell_id, gain, cost)

    def __init__(self, rng=None, canopy_prior=(1.0, 1.0)):
        self.rng = rng or random.Random()
        self.bands = {}
        self.canopy_prior = canopy_prior
        self.gains = GainPerCost()

    def register(self, cell_id):
        a0, b0 = self.canopy_prior
        self.bands.setdefault(cell_id, [a0, b0])

    def observe(self, cell_id, gain_positive: bool):
        self.register(cell_id)
        a, b = self.bands[cell_id]
        if gain_positive:
            a += 1.0
        else:
            b += 1.0
        self.bands[cell_id] = [a, b]

    def allocate(self, cell_ids, slots):
        for c in cell_ids:
            self.register(c)
        draws = {c: self.rng.betavariate(*self.bands[c]) for c in cell_ids}
        ranked = sorted(cell_ids, key=lambda c: draws[c], reverse=True)
        return ranked[:slots]


class GainPerCost:
    """Expected marginal gain per unit of resource, per cell.

    The complement to the binary Thompson baseline: tracks total gain
    and total cost per arm so decisions can rank expected productivity
    (mean gain per flop) instead of probability of any improvement.
    Unobserved arms report None -- the caller decides the exploration
    policy for them; this class does not smuggle one in.
    """

    def __init__(self):
        self.total_gain = {}
        self.total_cost = {}
        self.samples = {}

    def observe(self, cell_id, gain, cost=1.0):
        self.total_gain[cell_id] = self.total_gain.get(cell_id, 0.0) + gain
        self.total_cost[cell_id] = self.total_cost.get(cell_id, 0.0) + cost
        self.samples[cell_id] = self.samples.get(cell_id, 0) + 1

    def expected(self, cell_id):
        """Mean gain per unit cost, or None when unobserved."""
        if self.samples.get(cell_id, 0) == 0:
            return None
        return self.total_gain[cell_id] / max(1e-12, self.total_cost[cell_id])
