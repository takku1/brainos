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


class ThompsonSunlight:
    """Beta-Bernoulli sunlight allocator over cell marginal values.

    Each arm tracks (success, trials) on whether its marginal gain was
    positive when run. Sampling from the posterior guarantees every arm
    — including never-run young cells via the canopy prior — keeps a
    nonzero chance of light, which greedy cannot offer.
    """

    def __init__(self, rng=None, canopy_prior=(1.0, 1.0)):
        self.rng = rng or random.Random()
        self.bands = {}
        self.canopy_prior = canopy_prior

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
