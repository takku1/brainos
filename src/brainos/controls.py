"""1B-C control environments: engineered complementarity conditions.

Five generators with analytically understood solo-vs-joint bounds, all
sharing one API: train_block(seed, salt), qual_set(seed), schedule().
Sealed QUAL seeds are refused everywhere, exactly like Seasons.

View discipline: solo-A sees (x0,x1), solo-B sees (x2,x3), joint sees
all four. Masking zeroes the unseen inputs; masks are identical at
train and measurement time, so no information leaks across views.
"""
import hashlib
import math
import random

from .seasons import QUAL_SEEDS, g1, g2

__all__ = ["ControlEnv", "Redundant", "Product", "Overlap", "Nonlinear",
           "Irrelevant", "mask_data", "ENVS"]


def mask_data(data, keep):
    """Zero inputs outside `keep`. Masks are exposure, not labels."""
    keep = set(keep)
    return [([v if k in keep else 0.0 for k, v in enumerate(x)], t)
            for x, t in data]


class ControlEnv:
    name = "base"
    n_in = 4

    def __init__(self, n_train=160, n_qual=400, noise=0.05):
        self.n_train = n_train
        self.n_qual = n_qual
        self.noise = noise

    def schedule(self):
        return ["main"]

    def _rng(self, seed, salt):
        eff = int(hashlib.sha256(
            ("%s:%s:%s" % (self.name, seed, salt)).encode()).hexdigest(),
            16) % (2 ** 31)
        return random.Random(eff)

    def _draw(self, rng):
        raise NotImplementedError

    def _samples(self, n, seed, salt):
        rng = self._rng(seed, salt)
        return [self._draw(rng) for _ in range(n)]

    def train_block(self, regime="main", seed=0, salt=0):
        if seed in QUAL_SEEDS:
            raise ValueError("QUAL seed sealed: no training data")
        data = self._samples(self.n_train, (seed, salt), salt)
        k = int(len(data) * 0.7)
        return data[:k], data[k:]

    def qual_set(self, seed):
        return self._samples(self.n_qual, 100000 + seed, 0)

    def solo_view(self, data, side):
        return mask_data(data, (0, 1) if side == "A" else (2, 3))


class Redundant(ControlEnv):
    """Fully redundant info: x2=x0, x3=x1. Solo = joint = noise floor."""
    name = "redundant"

    def _draw(self, rng):
        u0 = rng.uniform(-1, 1)
        u1 = rng.uniform(-1, 1)
        x = [u0, u1, u0, u1]
        return x, g1(u0, u1) + rng.gauss(0.0, self.noise)


class Product(ControlEnv):
    """Independent complementary info: y = x1*x2 + noise.

    E[y|x1] = E[y|x2] = 0, so each solo view's best constant predictor
    is 0 with MSE = Var(x1*x2) + noise^2 = 1/9 + noise^2. Joint
    observation reaches the noise floor.
    """
    name = "product"
    SOLO_MSE = 1.0 / 9.0  # Var of product of two iid U[-1,1]

    def _draw(self, rng):
        x = [rng.uniform(-1, 1) for _ in range(4)]
        return x, x[1] * x[2] + rng.gauss(0.0, self.noise)


class Overlap(ControlEnv):
    """Partially overlapping info: correlated cross-view inputs."""
    name = "overlap"
    RHO = 0.7

    def _draw(self, rng):
        x0 = rng.uniform(-1, 1)
        x1 = rng.uniform(-1, 1)
        eps = rng.uniform(-1, 1)
        x2 = max(-1.0, min(1.0, self.RHO * x0
                           + math.sqrt(1 - self.RHO ** 2) * eps))
        x3 = rng.uniform(-1, 1)
        x = [x0, x1, x2, x3]
        return x, g1(x0, x1) + g2(x2, x3) + rng.gauss(0.0, self.noise)


class Nonlinear(ControlEnv):
    """Complementary nonlinear: multiplicative cross-view interaction."""
    name = "nonlinear"

    def _draw(self, rng):
        x = [rng.uniform(-1, 1) for _ in range(4)]
        return (x, math.sin(math.pi * x[0] * x[2])
                + 0.5 * x[1] * x[3] + rng.gauss(0.0, self.noise))


class Irrelevant(ControlEnv):
    """No signal: y independent of x. Solo = joint = Var(y) = 1."""
    name = "irrelevant"

    def _draw(self, rng):
        x = [rng.uniform(-1, 1) for _ in range(4)]
        return x, rng.gauss(0.0, 1.0)


ENVS = {"redundant": Redundant, "product": Product, "overlap": Overlap,
        "nonlinear": Nonlinear, "irrelevant": Irrelevant}
