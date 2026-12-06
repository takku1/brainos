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
import copy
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
        widths = tuple(n_hidden) if isinstance(n_hidden, (tuple, list)) else (n_hidden,)
        if len(widths) not in (1, 2) or any(type(w) is not int or w < 1 for w in widths):
            raise ValueError("expected one or two positive hidden widths")
        n_hidden = widths[0]
        self.dense = None
        self.id = net_id
        self.n_in = n_in
        self.n_hidden = n_hidden
        self.mask_l1 = mask_l1
        self.blocks = []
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
        if len(widths) == 2:
            width = widths[1]
            lim = math.sqrt(6.0 / (n_hidden + width))
            self.dense = {"w": [[rng.uniform(-lim, lim) for _ in range(n_hidden)]
                                 for _ in range(width)], "b": [0.0] * width}
            lim = math.sqrt(6.0 / (width + 1))
            self.w2 = [rng.uniform(-lim, lim) for _ in range(width)]

    def weights_digest(self):
        body = json.dumps([self.n_hidden, self.w1, self.b1, self.w2, self.b2,
                           self.mask], separators=(",", ":"))
        if self.dense is not None:
            body += json.dumps(self.dense, separators=(",", ":"))
        if self.blocks:
            body += json.dumps(self.blocks, separators=(",", ":"))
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
        if self.dense is not None:
            width = len(self.w2)
            return (self.n_in * self.n_hidden + self.n_hidden + self.n_in
                    + self.n_hidden * width + 2 * width + 1
                    + len(self.blocks) * (width * width + width))
        return (self.n_in * self.n_hidden + 2 * self.n_hidden + 1 + self.n_in
                + len(self.blocks) * (self.n_hidden ** 2 + self.n_hidden))

    def growth_params(self, units):
        """Parameter count after widening, without allocating candidate weights."""
        if type(units) is not int or units < 1:
            raise ValueError("growth must add a positive integer of units")
        if self.dense is not None:
            return self.n_params() + units * (self.n_in + 1 + len(self.w2))
        h = self.n_hidden
        return (self.n_params() + units * (self.n_in + 2)
                + len(self.blocks) * (2*h*units + units*units + units))

    def architecture(self):
        width = len(self.w2)
        return {"widths": [self.n_in, self.n_hidden]
                + ([width] if self.dense is not None else [])
                + [width] * sum(not b.get("parallel", False) for b in self.blocks) + [1],
                "residual_blocks": len(self.blocks),
                "internal_branches": 2 * sum(bool(b.get("parallel", False)) for b in self.blocks),
                "parameters": self.n_params()}

    def deepen(self):
        """Append h + tanh(W h + b), initially an exact identity.

        Unlike tanh(I h), this preserves the acquired function. The
        residual weights remain trainable; promotion belongs to the caller.
        """
        width = len(self.w2)
        self.blocks.append({"w": [[0.0] * width for _ in range(width)],
                            "b": [0.0] * width})
        self.changed()
        return len(self.blocks)

    def flatten(self):
        """Compression candidate; removing a learned block needs evaluation."""
        if not self.blocks:
            raise ValueError("no residual block to remove")
        while self.blocks[-1].get("parallel", False):
            self.blocks.pop()
        self.blocks.pop()
        self.changed()

    def branch(self, seed=0):
        """Add independent parallel residual paths with cancelling initial outputs."""
        width = len(self.w2)
        rng = random.Random(seed)
        lim = math.sqrt(6.0 / (2 * width))
        block = {"w": [[rng.uniform(-lim, lim) for _ in range(width)]
                       for _ in range(width)], "b": [0.0] * width}
        self.blocks.append(dict(copy.deepcopy(block), scale=1.0))
        self.blocks.append(dict(copy.deepcopy(block), scale=-1.0, parallel=True))
        self.changed()

    def _features(self, h):
        cache = []
        index = 0
        while index < len(self.blocks):
            base, outputs = h, []
            while True:
                block = self.blocks[index]
                a = [_tanh(b + sum(w * v for w, v in zip(row, base)))
                     for row, b in zip(block["w"], block["b"])]
                cache.append((base, a))
                outputs.append([block.get("scale", 1.0) * v for v in a])
                index += 1
                if index == len(self.blocks) or not self.blocks[index].get("parallel", False):
                    break
            h = [v + sum(a[k] for a in outputs) for k, v in enumerate(base)]
        return h, cache

    def _back_features(self, delta, cache, gradients=None):
        end = len(self.blocks)
        while end:
            start = end - 1
            while start and self.blocks[start].get("parallel", False):
                start -= 1
            incoming = list(delta)
            for index in range(start, end):
                h, a = cache[index]
                block = self.blocks[index]
                d = [v * (1 - r * r) * block.get("scale", 1.0)
                     for v, r in zip(delta, a)]
                if gradients is not None:
                    gw, gb = gradients[index]
                    for j in range(len(delta)):
                        gb[j] += d[j]
                        for k in range(len(delta)):
                            gw[j][k] += d[j] * h[k]
                w = block["w"]
                for k in range(len(delta)):
                    incoming[k] += sum(d[j] * w[j][k] for j in range(len(delta)))
            delta, end = incoming, start
        return delta

    def unit_salience(self):
        """Per hidden unit: |output weight| x input-weight norm. A unit
        with low salience barely affects the output (pruning signal,
        cf. magnitude pruning; Han et al. 2015)."""
        return [(sum(abs(row[j]) for row in self.dense["w"])
                 if self.dense is not None else abs(self.w2[j]))
                * math.sqrt(sum(w * w for w in self.w1[j]))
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
        if self.dense is None:
            self.w2 = [self.w2[j] for j in keep]
        else:
            self.dense["w"] = [[row[j] for j in keep] for row in self.dense["w"]]
        for block in (self.blocks if self.dense is None else []):
            block["w"] = [[block["w"][j][k] for k in keep] for j in keep]
            block["b"] = [block["b"][j] for j in keep]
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
            if self.dense is None:
                self.w2.append(rng.uniform(-lim, lim))
        if self.dense is not None:
            for row in self.dense["w"]:
                row.extend([0.0] * n_new)
        for block in (self.blocks if self.dense is None else []):
            for row in block["w"]:
                row.extend([0.0] * n_new)
            block["w"].extend([[0.0] * (self.n_hidden + n_new)
                               for _ in range(n_new)])
            block["b"].extend([0.0] * n_new)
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
        features = h
        if self.dense is not None:
            features = [_tanh(b + sum(w*v for w, v in zip(row, h)))
                        for row, b in zip(self.dense["w"], self.dense["b"])]
        features, _ = self._features(features)
        y = self.b2
        for j in range(len(self.w2)):
            y += self.w2[j] * features[j]
        return y, h, xg

    def activation_graph(self, x, include_weights=True):
        """Pure operator projection of dense, parallel and skip computation."""
        y, h, xg = self._forward(x)
        nodes = [dict(id="inputs", label="masked inputs", depth=0, values=xg),
                 dict(id="hidden-1", label="hidden 1", depth=1, values=h)]
        links = []
        def link(source, target, weights=None, **fields):
            rec = dict(source=source, target=target, **fields)
            if include_weights and weights is not None:
                rec["weights"] = [list(row) for row in weights]
            links.append(rec)
        link("inputs", "hidden-1", self.w1, kind="dense")
        source, depth = "hidden-1", 1
        if self.dense is not None:
            h = [_tanh(b + sum(w*v for w, v in zip(row, h)))
                 for row, b in zip(self.dense["w"], self.dense["b"])]
            nodes.append(dict(id="hidden-2", label="hidden 2", depth=2, values=h))
            link(source, "hidden-2", self.dense["w"], kind="dense")
            source, depth = "hidden-2", 2
        index = 0
        while index < len(self.blocks):
            start, paths = index, []
            while True:
                block = self.blocks[index]
                a = [_tanh(b + sum(w*v for w, v in zip(row, h)))
                     for row, b in zip(block["w"], block["b"])]
                name = "path-%d" % index
                nodes.append(dict(id=name, label="tanh path %d" % (index+1),
                                  depth=depth+1, values=a))
                link(source, name, block["w"], kind="dense")
                paths.append((name, a, block.get("scale", 1.)))
                index += 1
                if index == len(self.blocks) or not self.blocks[index].get("parallel", False):
                    break
            h = [v + sum(a[k]*scale for _, a, scale in paths) for k, v in enumerate(h)]
            target = "sum-%d" % start
            nodes.append(dict(id=target, label="residual sum", depth=depth+2, values=h))
            link(source, target, kind="skip", diagonal=1.)
            for name, _, scale in paths:
                link(name, target, kind="sum", diagonal=scale)
            source, depth = target, depth+2
        nodes.append(dict(id="output", label="output", depth=depth+1, values=[y]))
        link(source, "output", [self.w2], kind="dense")
        return dict(nodes=nodes, links=links)

    def predict(self, x):
        y, _, _ = self._forward(x)
        return y

    def train(self, data, epochs, lr, mask_lr=None):
        """Gradient descent on MSE + L1 pull on mask gains toward focus.

        Returns final-epoch mean loss. Deterministic given data order.
        Records experience and flops (1 flop-unit per param per sample).
        """
        if self.dense is not None:
            return self._train_dense(data, epochs, lr, mask_lr)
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
            g_blocks = [([[0.0] * self.n_hidden for _ in range(self.n_hidden)],
                         [0.0] * self.n_hidden) for _ in self.blocks]
            g_mask = [0.0] * self.n_in
            # Mask is constant within an epoch (updated only after the
            # batch), so gains are computed once per epoch, not per sample.
            g = self.gains()
            for x, t in data:
                y, h, xg = self._forward(x, gains=g)
                features, cache = self._features(h)
                delta = self._back_features([2.0 * (y-t) * w for w in self.w2],
                                            cache, g_blocks)
                err = y - t
                tot += err * err
                g_b2 += 2.0 * err
                for j in range(self.n_hidden):
                    g_w2[j] += 2.0 * err * features[j]
                for j in range(self.n_hidden):
                    dh = 1.0 - h[j] * h[j]
                    d = delta[j] * dh
                    g_b1[j] += d
                    row = self.w1[j]
                    gr = g_w1[j]
                    for k in range(self.n_in):
                        gr[k] += d * xg[k]
                        g_mask[k] += d * row[k] * x[k] * g[k] * (1.0 - g[k])
            m = float(n)
            for block, (gw, gb) in zip(self.blocks, g_blocks):
                for j in range(self.n_hidden):
                    block["b"][j] -= lr * gb[j] / m
                    for k in range(self.n_hidden):
                        block["w"][j][k] -= lr * gw[j][k] / m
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
        if self.dense is not None:
            _, gradient, _ = self._dense_gradient(data)
            self.flops += len(data) * self.n_params()
            return gradient
        n = max(1, len(data))
        g_w1 = [[0.0] * self.n_in for _ in range(self.n_hidden)]
        g_b1 = [0.0] * self.n_hidden
        g_w2 = [0.0] * self.n_hidden
        g_b2 = 0.0
        g_blocks = [([[0.0] * self.n_hidden for _ in range(self.n_hidden)],
                     [0.0] * self.n_hidden) for _ in self.blocks]
        g = self.gains()
        for x, t in data:
            y, h, xg = self._forward(x, gains=g)
            features, cache = self._features(h)
            delta = self._back_features([2.0 * (y-t) * w for w in self.w2],
                                        cache, g_blocks)
            err = y - t
            g_b2 += 2.0 * err
            for j in range(self.n_hidden):
                g_w2[j] += 2.0 * err * features[j]
            for j in range(self.n_hidden):
                d = delta[j] * (1.0 - h[j] * h[j])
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
        for gw, gb in g_blocks:
            for row in gw:
                flat += [v / n for v in row]
            flat += [v / n for v in gb]
        return flat

    def reconfigure(self, widths, seed):
        """Fresh dense candidate. Not a function-preserving morphism.

        Caller must trial against continuation; restore keeps owner identity
        and spent resources, while acceptance remains outside the learner.
        """
        candidate = TinyNet(self.id, self.n_in, widths, seed, self.mask_l1)
        candidate.mask = list(self.mask)
        self.restore(candidate.snapshot())

    def _dense_gradient(self, data):
        """Exact batch MSE gradients, ordered w1,b1,w2,b2,dense-w,dense-b."""
        h1, h2 = self.n_hidden, len(self.w2)
        gw1 = [[0.0] * self.n_in for _ in range(h1)]
        gb1, gw2, gb2 = [0.0] * h1, [0.0] * h2, 0.0
        gw = [[0.0] * h1 for _ in range(h2)]
        gb, gm = [0.0] * h2, [0.0] * self.n_in
        gains, total = self.gains(), 0.0
        g_blocks = [([[0.0] * h2 for _ in range(h2)], [0.0] * h2) for _ in self.blocks]
        for x, target in data:
            xg = [v * g for v, g in zip(x, gains)]
            a = [_tanh(b + sum(w*v for w, v in zip(row, xg)))
                 for row, b in zip(self.w1, self.b1)]
            z = [_tanh(b + sum(w*v for w, v in zip(row, a)))
                 for row, b in zip(self.dense["w"], self.dense["b"])]
            features, cache = self._features(z)
            error = self.b2 + sum(w*v for w, v in zip(self.w2, features)) - target
            total += error * error
            gb2 += 2 * error
            delta = self._back_features([2*error*w for w in self.w2], cache, g_blocks)
            dz = [d * (1-v*v) for d, v in zip(delta, z)]
            for j in range(h2):
                gw2[j] += 2 * error * features[j]
                gb[j] += dz[j]
                for k in range(h1):
                    gw[j][k] += dz[j] * a[k]
            da = [sum(dz[j] * self.dense["w"][j][k] for j in range(h2))
                  * (1-a[k]*a[k]) for k in range(h1)]
            for j in range(h1):
                gb1[j] += da[j]
                for k in range(self.n_in):
                    gw1[j][k] += da[j] * xg[k]
                    gm[k] += da[j] * self.w1[j][k] * x[k] * gains[k] * (1-gains[k])
        n = max(1, len(data))
        flat = ([v for row in gw1 for v in row] + gb1 + gw2 + [gb2]
                + [v for row in gw for v in row] + gb)
        for gw_block, gb_block in g_blocks:
            flat += [v for row in gw_block for v in row] + gb_block
        return total / n, [v/n for v in flat], [v/n for v in gm]

    def _train_dense(self, data, epochs, lr, mask_lr):
        if not data:
            return float("inf")
        loss = float("inf")
        mlr = lr * .5 if mask_lr is None else mask_lr
        if epochs > 0:
            self.changed()
        for _ in range(epochs):
            loss, gradient, gm = self._dense_gradient(data)
            it = iter(gradient)
            for row in self.w1:
                for k in range(len(row)):
                    row[k] -= lr * next(it)
            for values in (self.b1, self.w2):
                for k in range(len(values)):
                    values[k] -= lr * next(it)
            self.b2 -= lr * next(it)
            for row in self.dense["w"]:
                for k in range(len(row)):
                    row[k] -= lr * next(it)
            for k in range(len(self.dense["b"])):
                self.dense["b"][k] -= lr * next(it)
            for block in self.blocks:
                for row in block["w"]:
                    for k in range(len(row)):
                        row[k] -= lr * next(it)
                for k in range(len(block["b"])):
                    block["b"][k] -= lr * next(it)
            for k in range(self.n_in):
                self.mask[k] -= mlr * (gm[k] + mask_pull(self.mask_l1, self.mask[k]))
        self.experience += len(data) * epochs
        self.flops += len(data) * epochs * self.n_params()
        return loss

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
                "flops": self.flops, "n_hidden": self.n_hidden,
                **({"blocks": copy.deepcopy(self.blocks)} if self.blocks else {}),
                **({"dense": copy.deepcopy(self.dense)} if self.dense is not None else {})}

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

    @staticmethod
    def validate_snapshot_shape(snap, n_in):
        """Validate actual arrays before trusting the declared architecture."""
        def vector(values, size):
            return (isinstance(values, list) and len(values) == size
                    and all(isinstance(v, (int, float)) for v in values))
        def matrix(values, rows, columns):
            return (isinstance(values, list) and len(values) == rows
                    and all(vector(row, columns) for row in values))
        if not isinstance(snap, dict):
            raise ValueError("model snapshot must be a mapping")
        w1, w2 = snap.get("w1"), snap.get("w2")
        if not isinstance(w1, list) or not isinstance(w2, list):
            raise ValueError("model snapshot matrices required")
        h1, h2 = len(w1), len(w2)
        if (h1 < 1 or h2 < 1 or snap.get("n_hidden", h1) != h1
                or not matrix(w1, h1, n_in) or not vector(snap.get("b1"), h1)
                or not vector(w2, h2) or not vector(snap.get("mask"), n_in)
                or not isinstance(snap.get("b2"), (int, float))
                or any(not isinstance(snap.get(k), (int, float)) for k in ("experience", "flops"))):
            raise ValueError("inconsistent model snapshot dimensions")
        dense = snap.get("dense")
        if dense is None:
            if h1 != h2:
                raise ValueError("single-hidden-layer output width mismatch")
        elif (not isinstance(dense, dict) or not matrix(dense.get("w"), h2, h1)
              or not vector(dense.get("b"), h2)):
            raise ValueError("dense hidden-layer width mismatch")
        blocks = snap.get("blocks", [])
        if not isinstance(blocks, list):
            raise ValueError("residual blocks must be a sequence")
        for i, block in enumerate(blocks):
            if (not isinstance(block, dict) or not matrix(block.get("w"), h2, h2)
                    or not vector(block.get("b"), h2)
                    or not isinstance(block.get("scale", 1.), (int, float))
                    or type(block.get("parallel", False)) is not bool
                    or (i == 0 and block.get("parallel", False))):
                raise ValueError("residual/parallel block dimensions mismatch")

    def _load(self, snap):
        self.validate_snapshot_shape(snap, self.n_in)
        self.dense = copy.deepcopy(snap.get("dense"))
        self.blocks = copy.deepcopy(snap.get("blocks", []))
        self.w1 = [list(r) for r in snap["w1"]]
        self.b1 = list(snap["b1"])
        self.w2 = list(snap["w2"])
        self.b2 = snap["b2"]
        self.n_hidden = snap.get("n_hidden", len(snap["w1"]))
        self.mask = list(snap["mask"])
