"""Seasonal demand environment: stationary blocks, shifts, recurrences.

The target keeps complementary structure — y = a*g1(x0,x1) +
b*g2(x2,x3) + interaction — while regimes rotate which factor pays.
Regimes recur, so retention is measurable; a stationary block opens
the run, so the overhead of development is measurable too (H5).

Demands are exogenous: the runner never invents its own test set.
QUAL seeds are sealed — the environment refuses to generate training
data for them (defense in depth; the runner enforces the seal too).
"""
import math
import random

__all__ = ["REGIMES", "Seasons", "QUAL_SEEDS"]

QUAL_SEEDS = (901, 902)


def g1(a, b):
    return math.sin(2.0 * a) + 0.5 * b * b


def g2(c, d):
    return 0.7 * c - 0.4 * d ** 3


def interact(a, b, c, d):
    return 0.1 * a * c


REGIMES = {
    # name -> (a_weight, b_weight, input_lo, input_hi)
    "stationary": (1.0, 1.0, -1.0, 1.0),
    "g1-season": (1.0, 0.2, -1.0, 1.0),
    "g2-season": (0.2, 1.0, -1.0, 1.0),
    "shifted": (1.0, 1.0, -0.4, 1.6),
}

SCHEDULE = ("stationary", "g1-season", "g2-season", "stationary",
            "shifted", "g1-season")


class Seasons:
    def __init__(self, n_train=240, n_qual=200, noise=0.05):
        self.n_train = n_train
        self.n_qual = n_qual
        self.noise = noise

    def _samples(self, regime, n, seed):
        a, b, lo, hi = REGIMES[regime]
        rng = random.Random(seed)
        out = []
        for _ in range(n):
            x = [rng.uniform(lo, hi) for _ in range(4)]
            y = (a * g1(x[0], x[1]) + b * g2(x[2], x[3])
                 + interact(*x) + rng.gauss(0.0, self.noise))
            out.append((x, y))
        return out

    def train_block(self, regime, seed):
        if seed in QUAL_SEEDS:
            raise ValueError("QUAL seed sealed: no training data")
        data = self._samples(regime, self.n_train, seed)
        k = int(len(data) * 0.7)
        return data[:k], data[k:]   # train, held-back probe

    def qual_set(self, regime, seed):
        data = self._samples(regime, self.n_qual, 100000 + seed)
        return data

    def schedule(self):
        return list(SCHEDULE)
