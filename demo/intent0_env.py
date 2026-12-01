"""Intent-0 service environment (demo-only experiment code).

A deterministic simulated service under changing demand. Each tick
produces 4 features; demand is a regime-specific function of those
features plus seeded noise. Regimes change which capabilities matter:
a level shift defeats old allocations, a driver shift defeats old
predictors. Held-out regimes/seeds are sealed from training.

Demand is normalized by NORM for cell training; allocation and
outcomes use real units.
"""
import hashlib
import math
import random

NORM = 100.0
N_FEATURES = 4

# regime -> (driver weights, level, noise)
REGIMES = {
    "steady": ((0.6, 0.3, 0.1, 0.0), 50, 1.0),
    "surge": ((0.6, 0.3, 0.1, 0.0), 90, 1.0),
    "retarget": ((0.1, 0.1, 0.5, 0.6), 55, 1.0),
    "volatile": ((0.6, 0.3, 0.1, 0.0), 60, 6.0),
    "flash-crowd": ((0.0, 0.5, 0.0, 0.5), 100, 2.0),
}

TRAIN_SCHEDULE = ("steady", "surge", "steady",
                  "retarget", "volatile", "surge")
HELDOUT_SCHEDULE = ("retarget", "flash-crowd")
SEALED_SEEDS = (9001, 9002)
# Intent-0.1 confirmatory seals: fresh, never used for training,
# measurement, or development in any round.
SEALED_SEEDS_01 = (9011, 9012)
SEALED_SEEDS = SEALED_SEEDS + SEALED_SEEDS_01
TICKS_PER_REGIME = 100
N_TRAIN = 168
N_PROBE = 72


def _rng(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return random.Random(eff % (2 ** 31))


def _features(rng, t):
    return [math.sin(0.05 * t + j) * 0.5 + rng.uniform(-0.5, 0.5)
            for j in range(N_FEATURES)]


def _demand(regime, x, rng):
    w, level, noise = REGIMES[regime]
    y = ((0.5 + sum(wi * xi for wi, xi in zip(w, x))) * level
         + rng.gauss(0.0, noise))
    return max(1.0, y)


def train_block(regime, seed, salt=0, n_train=N_TRAIN, n_probe=N_PROBE):
    """Fresh (features, normalized demand) block. Sealed seeds refuse."""
    if seed in SEALED_SEEDS:
        raise ValueError("held-out seed sealed: no training data")
    rng = _rng("train", regime, seed, salt)
    data = []
    for t in range(n_train + n_probe):
        x = _features(rng, t)
        data.append((x, _demand(regime, x, rng) / NORM))
    return data[:n_train], data[n_train:]


def live_stream(regime, seed):
    """Infinite sequential (features, demand) stream in real units."""
    rng = _rng("live", regime, seed)
    t = 0
    while True:
        x = _features(rng, t)
        yield x, _demand(regime, x, rng)
        t += 1


def outcome(allocation, demand):
    """Outcome of one tick. Allocation is capped upstream by intent."""
    served = min(allocation, demand)
    utilization = demand / max(allocation, 1e-9)
    latency = 20.0 + 80.0 * min(utilization, 2.0) ** 3
    return {"served": served,
            "availability": served / demand,
            "p95_latency_ms": latency,
            "cost": allocation}


class Ledger:
    """Per-category flop accounting. The Budgets object enforces the
    cap; this mirrors spend by category for reporting."""

    CATEGORIES = ("action", "learn", "measure", "devel")

    def __init__(self):
        self.spend = {c: 0 for c in self.CATEGORIES}

    def add(self, category, flops):
        self.spend[category] += int(flops)

    def total(self):
        return sum(self.spend.values())

    def report(self):
        return dict(self.spend)
