"""Learned communication edges: consultation without imitation.

An edge carries a sender's scalar prediction to a receiver as
y_j = f(x) + w*m, m = a*z_i + b. Nobody imitates weights; the
receiver learns the residual the message does not explain. The
receiver-side weight w is the explicitly defined receiving
interface: trained in the freeze phase, versioned with the edge.

States: proposed -> active -> dormant -> retired. Promotion needs a
causal gate (true message beats shuffled message on held probe) plus
an authority permit — never density, volume, or existence.
"""
import random

__all__ = ["EdgeAdapter", "FIXED_GRAPH", "STATES"]


STATES = ("proposed", "active", "dormant", "retired")


def FIXED_GRAPH(n):
    """Sparse imposed topology: each net hears from two others.
    Topology discovery is a later milestone; this is stated, not
    smuggled."""
    return {j: [(j - 1) % n, (j + 3) % n] for j in range(n)}


class EdgeAdapter:
    FLOP_PER_SAMPLE_EPOCH = 6

    def __init__(self, edge_id, source, target, seed=None, fixed=False,
                 born_cycle=0):
        self.id = edge_id
        self.source = source
        self.target = target
        self.fixed = fixed
        # Developmental age: the cycle that proposed this candidate.
        # Churn diagnosis needs age and cumulative spend per verdict.
        self.born_cycle = born_cycle
        rng = random.Random(seed)
        self.a = rng.uniform(-0.5, 0.5) if fixed else 1.0
        self.b = rng.uniform(-0.5, 0.5) if fixed else 0.0
        self.w = 0.0
        self.version = 0
        self.dormant_streak = 0  # consecutive dormant verdicts
        self.state = "proposed"
        self.flops = 0
        self.sends = 0
        self.evidence = {}   # last gate numbers: true/shuffled/baseline

    def message(self, z):
        self.sends += 1
        return self.a * z + self.b

    def snapshot(self):
        return {"a": self.a, "b": self.b, "w": self.w,
                "version": self.version, "state": self.state,
                "flops": self.flops, "sends": self.sends,
                "evidence": dict(self.evidence),
                "dormant_streak": self.dormant_streak,
                "born_cycle": self.born_cycle}

    def restore(self, snap):
        self.a, self.b, self.w = snap["a"], snap["b"], snap["w"]
        self.version, self.state = snap["version"], snap["state"]
        self.dormant_streak = snap.get("dormant_streak", 0)
        # Age is identity, not trainable state: a rollback must not
        # rejuvenate a candidate's developmental clock.
        if "born_cycle" in snap:
            self.born_cycle = snap["born_cycle"]
        # Conservation: rollback restores the mapping, never erases the
        # flops spent training the rejected candidate. Evidence is
        # diagnostic, not model state: a rejected candidate's gate
        # numbers must survive the rollback that rejects it.
        self.flops = max(self.flops, snap["flops"])
        self.sends = max(self.sends, snap.get("sends", 0))

    def train_interface(self, f_vals, z_vals, targets, epochs, lr):
        """Fit (a, b, w) on residual loss with both endpoints frozen.

        f_vals: receiver's frozen outputs; z_vals: sender's frozen
        outputs; targets: true labels. Blocked entirely when fixed
        (only w may move — the interface can still learn to ignore).
        Returns mean final loss; meters flops."""
        n = len(targets)
        if n == 0:
            return float("inf")
        loss = float("inf")
        for _ in range(epochs):
            tot = 0.0
            ga = gb = gw = 0.0
            for f, z, t in zip(f_vals, z_vals, targets):
                m = self.a * z + self.b
                e = f + self.w * m - t
                tot += e * e
                gw += 2.0 * e * m
                if not self.fixed:
                    ga += 2.0 * e * self.w * z
                    gb += 2.0 * e * self.w
            m = float(n)
            self.w -= lr * gw / m
            if not self.fixed:
                self.a -= lr * ga / m
                self.b -= lr * gb / m
            loss = tot / m
        self.flops += epochs * n * self.FLOP_PER_SAMPLE_EPOCH
        self.version += 1
        return loss

    def consult_loss(self, f_vals, z_vals, targets, shuffle=False):
        """Held-probe loss with true vs shuffled messages. The gate.

        Overflow-safe by contract: squared residuals that exceed
        float range yield +inf, never raise. The gate treats
        non-finite as automatic rejection (see phase1's divergent
        path), and the journal only ever carries finite values.
        """
        n = len(targets)
        if shuffle:
            z_vals = list(reversed(z_vals))
        tot = 0.0
        try:
            for f, z, t in zip(f_vals, z_vals, targets):
                e = f + self.w * (self.a * z + self.b) - t
                tot += e * e
        except OverflowError:
            return float("inf")
        return tot / max(1, n)
