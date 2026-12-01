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
                 born_cycle=0, joint=False, n_in=4):
        self.id = edge_id
        self.source = source
        self.target = target
        self.fixed = fixed
        # Developmental age: the cycle that proposed this candidate.
        # Churn diagnosis needs age and cumulative spend per verdict.
        self.born_cycle = born_cycle
        # Compositional interface (E3, experimental): when joint, the
        # contribution is a learned J(x, m) instead of w*m. The scalar
        # message m = a*z + b is unchanged; only the receiver-side
        # combination gains expressivity.
        self.joint = joint
        self.n_in = n_in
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
        # Bilinear joint head: J(x, m) = w*m + b0 + SUM v_k*x_k*m.
        # Linear in each argument alone, multiplicative across the
        # receiver/sender boundary -- the weakest form that can still
        # compose a product neither side holds alone. Starts at zero
        # so a fresh joint edge initially contributes nothing.
        self.jv = [0.0] * n_in
        self.jb0 = 0.0

    def message(self, z):
        self.sends += 1
        return self.a * z + self.b

    def _joint_eval(self, x, m):
        tot = self.jb0 + self.w * m
        for k, xv in enumerate(x):
            tot += self.jv[k] * xv * m
        return tot

    def contribute(self, x, m):
        """Receiver-side contribution for one sample. Pure: no
        counters, no budget. Joint edges evaluate J(x, m); the rest
        use the scalar interface w*m."""
        if self.joint:
            return self._joint_eval(x, m)
        return self.w * m

    def interface_params(self):
        """Trainable interface parameter count (for matched-compute
        reporting): a, b, w plus the joint head (v per input + b0)."""
        if not self.joint:
            return 3
        return 4 + self.n_in

    def snapshot(self):
        return {"a": self.a, "b": self.b, "w": self.w,
                "version": self.version, "state": self.state,
                "flops": self.flops, "sends": self.sends,
                "evidence": dict(self.evidence),
                "dormant_streak": self.dormant_streak,
                "born_cycle": self.born_cycle,
                "joint": self.joint, "n_in": self.n_in,
                "jv": list(self.jv), "jb0": self.jb0}

    def restore(self, snap):
        self.a, self.b, self.w = snap["a"], snap["b"], snap["w"]
        self.version, self.state = snap["version"], snap["state"]
        if "joint" in snap:
            self.joint = snap["joint"]
            self.n_in = snap.get("n_in", self.n_in)
            self.jv = list(snap.get("jv", [0.0] * self.n_in))
            self.jb0 = snap.get("jb0", 0.0)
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

    def train_interface(self, f_vals, z_vals, targets, epochs, lr,
                        xs=None):
        """Fit (a, b, w) on residual loss with both endpoints frozen.

        f_vals: receiver's frozen outputs; z_vals: sender's frozen
        outputs; targets: true labels. Blocked entirely when fixed
        (only w may move — the interface can still learn to ignore).
        With joint=True (and xs given), fits (a, b, J) instead, with
        J(x, m) = w*m + b0 + SUM v_k*x_k*m. Returns mean final loss;
        meters flops at two flop-units per interface parameter per
        sample.
        """
        n = len(targets)
        if n == 0:
            return float("inf")
        if self.joint and xs is None:
            raise ValueError("joint training needs receiver inputs")
        loss = float("inf")
        if self.joint:
            loss = self._train_joint(f_vals, z_vals, targets, xs,
                                     epochs, lr)
        else:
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
        rate = 2 * self.interface_params()
        self.flops += epochs * n * rate
        self.version += 1
        return loss

    def _train_joint(self, f_vals, z_vals, targets, xs, epochs, lr):
        """Fit (a, b, J) for the compositional path: J(x, m) = w*m +
        b0 + SUM v_k*x_k*m. Full-batch gradient descent; both
        endpoints stay frozen. The bilinear term gives a direct
        learning signal for multiplicative structure: dL/dv_k has the
        sign of the missing product, so no symmetry trap."""
        n = len(targets)
        loss = float("inf")
        for _ in range(epochs):
            tot = 0.0
            ga = gb = gw = gb0 = 0.0
            gv = [0.0] * self.n_in
            for f, z, t, x in zip(f_vals, z_vals, targets, xs):
                m = self.a * z + self.b
                jy = self.jb0 + self.w * m
                for k, xv in enumerate(x):
                    jy += self.jv[k] * xv * m
                e = f + jy - t
                tot += e * e
                gb0 += 2.0 * e
                gw += 2.0 * e * m
                for k, xv in enumerate(x):
                    gv[k] += 2.0 * e * xv * m
                if not self.fixed:
                    dm = 2.0 * e * (self.w + sum(
                        self.jv[k] * xv for k, xv in enumerate(x)))
                    ga += dm * z
                    gb += dm
            nn = float(n)
            self.jb0 -= lr * gb0 / nn
            self.w -= lr * gw / nn
            for k in range(self.n_in):
                self.jv[k] -= lr * gv[k] / nn
            if not self.fixed:
                self.a -= lr * ga / nn
                self.b -= lr * gb / nn
            loss = tot / nn
        return loss

    def consult_loss(self, f_vals, z_vals, targets, shuffle=False,
                     xs=None):
        """Held-probe loss with true vs shuffled messages. The gate.

        Overflow-safe by contract: squared residuals that exceed
        float range yield +inf, never raise. The gate treats
        non-finite as automatic rejection (see phase1's divergent
        path), and the journal only ever carries finite values.
        Joint edges score J(x, m) and require xs; the shuffle
        breaks the x-message pairing, which is exactly the control.
        """
        n = len(targets)
        if shuffle:
            z_vals = list(reversed(z_vals))
        if self.joint and xs is None:
            raise ValueError("joint evaluation needs receiver inputs")
        tot = 0.0
        try:
            if self.joint:
                for f, z, t, x in zip(f_vals, z_vals, targets, xs):
                    e = f + self._joint_eval(x, self.a * z + self.b) - t
                    tot += e * e
            else:
                for f, z, t in zip(f_vals, z_vals, targets):
                    e = f + self.w * (self.a * z + self.b) - t
                    tot += e * e
        except OverflowError:
            return float("inf")
        return tot / max(1, n)
