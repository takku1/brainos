"""Trainable micronets that discover specialization instead of receiving it.

Same math as the classical tiny MLP (Xavier init, tanh, full-batch
gradient descent on MSE, deterministic given seeds) with two
deliberate changes over the 1.x micronets:

1. No fixed input views. Every net starts full-view and comparable;
   specialization is discovered through a learned per-input gain mask
   (sigmoid-bounded, L1-pulled toward selective attention). A mask
   that concentrates on inputs {0,1} is an *observed outcome*, never
   an assigned role.
2. Checkpoint discipline is structural: `snapshot()` / `restore()`
   make candidate-then-promote the only training path, so the forest
   runner can hold the active net immutable during training and gate
   promotion on held-back evidence.

Stdlib only. No frameworks.
"""
import hashlib
import json
import math
import random

__all__ = ["TinyNet", "mask_pull"]


def _tanh(x):
    if x > 20.0:
        return 1.0
    if x < -20.0:
        return -1.0
    e = math.exp(2.0 * x)
    return (e - 1.0) / (e + 1.0)


def _sigmoid(x):
    if x > 20.0:
        return 1.0
    if x < -20.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def mask_pull(mask_l1, mask_value):
    """L1-on-gains penalty gradient w.r.t. the logit.

    Objective term: mask_l1 * sigmoid(mask). d/dmask = mask_l1 * g
    * (1 - g), always >= 0, so unattended gains decay toward 0
    (sparsity). Task gradients must pay to keep a gain open. This is
    the 1B-R correction: the old code penalized |logit|, which pulled
    gains toward 0.5 (dense-open) instead of toward selective focus.
    """
    g = _sigmoid(mask_value)
    return mask_l1 * g * (1.0 - g)


class TinyNet:
    # Defaults for state saved before competence versions existed.
    lineage = "legacy"
    generation = 0
    revision = 0

    def __init__(self, net_id, n_in, n_hidden, seed, mask_l1=0.002):
        self.id = net_id
        self.n_in = n_in
        self.n_hidden = n_hidden
        self.mask_l1 = mask_l1
        rng = random.Random(seed)
        lim1 = math.sqrt(6.0 / (n_in + n_hidden))
        lim2 = math.sqrt(6.0 / (n_hidden + 1))
        self.w1 = [[rng.uniform(-lim1, lim1) for _ in range(n_in)]
                   for _ in range(n_hidden)]
        self.b1 = [0.0] * n_hidden
        self.w2 = [rng.uniform(-lim2, lim2) for _ in range(n_hidden)]
        self.b2 = 0.0
        self.mask = [0.0] * n_in      # logits; gain = sigmoid(mask)
        self.experience = 0
        self.flops = 0
        # Competence identity (ADR 0021 S2). Owner-held, kept out of
        # snapshot() so model-state digests are unchanged. The lineage
        # names this owner; generation moves when availability changes;
        # revision moves whenever the weights may have changed and never
        # decreases, so A -> B -> A is a new version, not the old one.
        # Derived, not random: identically seeded runs stay identical.
        self.lineage = hashlib.sha256(json.dumps(
            [net_id, n_in, n_hidden, seed]).encode()).hexdigest()[:16]
        self.generation = 0
        self.revision = 0

    def weights_digest(self):
        body = json.dumps([self.n_hidden, self.w1, self.b1, self.w2, self.b2,
                           self.mask], separators=(",", ":"))
        return hashlib.sha256(body.encode()).hexdigest()

    def competence_version(self):
        """The version Activities checks at dispatch and promotion."""
        return "%s.%d.%d.%s" % (self.lineage, self.generation, self.revision,
                                self.weights_digest()[:16])

    def competence_state(self):
        """Durable identity for whole-organism continuation only."""
        return {"lineage": self.lineage, "generation": self.generation,
                "revision": self.revision}

    def changed(self):
        """Record a weight change made outside this class's methods."""
        self.revision += 1

    def incarnate(self, ordinal):
        """Give a never-registered net a lineage unique to its owner's
        allocation order, so a replacement built from identical arguments
        is a different competence, not the retired one resurrected."""
        self.lineage = hashlib.sha256(
            ("%s/%d" % (self.lineage, ordinal)).encode()).hexdigest()[:16]

    def made_available(self):
        """Record a change of availability (registered or removed)."""
        self.generation += 1

    def resume(self, snap, competence):
        """Continuation after restart: the saved weights AND their saved
        version return together. Never use this to import older weights
        into a running owner; restore() advances the version instead."""
        self._load(snap)
        self.experience = snap["experience"]
        self.flops = snap["flops"]
        self.lineage = competence["lineage"]
        self.generation = int(competence["generation"])
        self.revision = int(competence["revision"])

    def n_params(self):
        return self.n_in * self.n_hidden + 2 * self.n_hidden + 1 + self.n_in

    def unit_salience(self):
        """Per hidden unit: |output weight| x input-weight norm. A unit
        with low salience barely affects the output (pruning signal,
        cf. magnitude pruning; Han et al. 2015)."""
        return [abs(self.w2[j]) * math.sqrt(sum(w * w for w in self.w1[j]))
                for j in range(self.n_hidden)]

    def shrink(self, n_remove):
        """Remove the n_remove least salient hidden units (compression).
        Keeps at least one unit. Counters untouched: structural change,
        not training. Returns the new hidden size."""
        n_remove = min(int(n_remove), self.n_hidden - 1)
        if n_remove <= 0:
            return self.n_hidden
        sal = self.unit_salience()
        drop = set(sorted(range(self.n_hidden), key=lambda j: sal[j])
                   [:n_remove])
        keep = [j for j in range(self.n_hidden) if j not in drop]
        self.w1 = [self.w1[j] for j in keep]
        self.b1 = [self.b1[j] for j in keep]
        self.w2 = [self.w2[j] for j in keep]
        self.n_hidden = len(keep)
        self.revision += 1
        return self.n_hidden

    def grow(self, n_new, seed):
        """Add hidden units (value-gated by the caller, never blind).

        Newcomers start small and quiet: input weights near zero,
        biases zero, output weights near zero, so growth perturbs the
        current function minimally and training decides whether the
        capacity earns its keep. Counters are untouched: growth is a
        structural change, not training.
        """
        import random
        if n_new <= 0:
            raise ValueError("growth must add units")
        rng = random.Random(seed)
        lim = 0.01 * (6.0 / (self.n_in + self.n_hidden)) ** 0.5
        self.revision += 1
        for _ in range(n_new):
            self.w1.append([rng.uniform(-lim, lim)
                            for _ in range(self.n_in)])
            self.b1.append(0.0)
            self.w2.append(rng.uniform(-lim, lim))
        self.n_hidden += n_new
        return self.n_hidden

    def gains(self):
        return [_sigmoid(m) for m in self.mask]

    def _forward(self, x, gains=None):
        g = self.gains() if gains is None else gains
        xg = [x[k] * g[k] for k in range(self.n_in)]
        h = []
        for j in range(self.n_hidden):
            s = self.b1[j]
            row = self.w1[j]
            for k in range(self.n_in):
                s += row[k] * xg[k]
            h.append(_tanh(s))
        y = self.b2
        for j in range(self.n_hidden):
            y += self.w2[j] * h[j]
        return y, h, xg

    def predict(self, x):
        y, _, _ = self._forward(x)
        return y

    def train(self, data, epochs, lr, mask_lr=None):
        """Gradient descent on MSE + L1 pull on mask gains toward focus.

        Returns final-epoch mean loss. Deterministic given data order.
        Records experience and flops (1 flop-unit per param per sample).
        """
        n = len(data)
        if n == 0:
            return float("inf")
        mlr = mask_lr if mask_lr is not None else lr * 0.5
        loss = float("inf")
        if epochs > 0:
            # Before the first update: a partial failure is still a move.
            self.revision += 1
        for _ in range(epochs):
            tot = 0.0
            g_w1 = [[0.0] * self.n_in for _ in range(self.n_hidden)]
            g_b1 = [0.0] * self.n_hidden
            g_w2 = [0.0] * self.n_hidden
            g_b2 = 0.0
            g_mask = [0.0] * self.n_in
            # Mask is constant within an epoch (updated only after the
            # batch), so gains are computed once per epoch, not per sample.
            g = self.gains()
            for x, t in data:
                y, h, xg = self._forward(x, gains=g)
                err = y - t
                tot += err * err
                g_b2 += 2.0 * err
                for j in range(self.n_hidden):
                    g_w2[j] += 2.0 * err * h[j]
                for j in range(self.n_hidden):
                    dh = 1.0 - h[j] * h[j]
                    d = 2.0 * err * self.w2[j] * dh
                    g_b1[j] += d
                    row = self.w1[j]
                    gr = g_w1[j]
                    for k in range(self.n_in):
                        gr[k] += d * xg[k]
                        g_mask[k] += d * row[k] * x[k] * g[k] * (1.0 - g[k])
            m = float(n)
            self.b2 -= lr * g_b2 / m
            for j in range(self.n_hidden):
                self.w2[j] -= lr * g_w2[j] / m
                self.b1[j] -= lr * g_b1[j] / m
                row = self.w1[j]
                gr = g_w1[j]
                for k in range(self.n_in):
                    row[k] -= lr * gr[k] / m
            for k in range(self.n_in):
                # L1 pull on the gain keeps masks honest: focus must pay.
                self.mask[k] -= mlr * (g_mask[k] / m
                                      + mask_pull(self.mask_l1,
                                                  self.mask[k]))
            loss = tot / m
        self.experience += n * epochs
        self.flops += epochs * n * self.n_params()
        return loss

    def loss_gradient(self, data):
        """Mean-loss gradient at current weights, flattened in a
        fixed order (w1 row-major, b1, w2, b2). Mask gains held
        fixed (attention state, not task parameters here). Exposes
        the learner's internal learning geometry so callers can
        measure whether two responsibilities cooperate or conflict
        inside ONE cell (task affinity, complement.task_affinity).
        Computed by the cell itself; nothing is narrated. Costs one
        forward/backward pass, recorded in flops."""
        n = max(1, len(data))
        g_w1 = [[0.0] * self.n_in for _ in range(self.n_hidden)]
        g_b1 = [0.0] * self.n_hidden
        g_w2 = [0.0] * self.n_hidden
        g_b2 = 0.0
        g = self.gains()
        for x, t in data:
            y, h, xg = self._forward(x, gains=g)
            err = y - t
            g_b2 += 2.0 * err
            for j in range(self.n_hidden):
                g_w2[j] += 2.0 * err * h[j]
            for j in range(self.n_hidden):
                d = 2.0 * err * self.w2[j] * (1.0 - h[j] * h[j])
                g_b1[j] += d
                for k in range(self.n_in):
                    g_w1[j][k] += d * xg[k]
        # Measurement is compute: charged like one training pass.
        self.flops += len(data) * self.n_params()
        flat = []
        for row in g_w1:
            flat += [v / n for v in row]
        flat += [v / n for v in g_b1]
        flat += [v / n for v in g_w2]
        flat.append(g_b2 / n)
        return flat

    def evaluate(self, data):
        if not data:
            return {"mse": float("inf"), "n": 0}
        se = 0.0
        for x, t in data:
            e = self.predict(x) - t
            se += e * e
        return {"mse": se / len(data), "n": len(data)}

    def snapshot(self):
        return {"w1": [list(r) for r in self.w1], "b1": list(self.b1),
                "w2": list(self.w2), "b2": self.b2,
                "mask": list(self.mask), "experience": self.experience,
                "flops": self.flops, "n_hidden": self.n_hidden}

    def restore(self, snap):
        """Rollback, promotion or import inside a running owner. A
        different model state is a new version; nothing goes back."""
        before = self.weights_digest()
        self._load(snap)
        if self.weights_digest() != before:
            self.revision += 1
        # Conservation: rollback restores model state, never erases the
        # expenditure that produced the rejected candidate.
        self.experience = max(self.experience, snap["experience"])
        self.flops = max(self.flops, snap["flops"])

    def _load(self, snap):
        self.w1 = [list(r) for r in snap["w1"]]
        self.b1 = list(snap["b1"])
        self.w2 = list(snap["w2"])
        self.b2 = snap["b2"]
        self.n_hidden = snap.get("n_hidden", len(snap["w2"]))
        self.mask = list(snap["mask"])
