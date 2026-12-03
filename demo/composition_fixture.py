"""H1 collective computation fixture (doc 138). Research fixture: numpy, scipy.

Can specialized cells answer questions no single cell can answer, with the
answer computed by the asking cell from messages it actually received?

World. Each episode draws F = 6 binary factors. Cell i senses only factor
i through a noisy 4-channel sensor and keeps a private state
z_i = tanh(P_i x_i) in its own random 8-dim coordinates; its local
competence is a logistic readout b_i = p(f_i = 1 | z_i), trained on its own
data only. Cells are fixed after that (H1 does not co-train them).

Queries. op(f_a, f_b) with op in XOR, AND, OR, a != b, arriving at a random
asker cell c. The asker answers with a learned composer (an MLP) over its
own state, the query encoding and whatever it received.

Arms (doc 138):
  A  independent: asker's own state only (no communication)
  B  central: observer MLP over every cell's state (reference, not a candidate)
  C  consensus: every cell broadcasts its state mapped into a shared 4-dim
     hub; the asker reads the consensus (the 136 layer)
  D  structured routing: the asker receives 1-number beliefs from the two
     cells holding the query's factors (routing given, not learned: H2)
  Draw  as D but the senders transmit their full private state (8 floats)
Ablation: D with one needed message replaced by "no message" (b = 0.5),
the paired intervention do(nothing); value of a message = accuracy drop.
Costs: messages and floats transmitted per query.
PID: BROJA (Bertschinger et al. 2014) and I_min (Williams & Beer 2010) on
the two received beliefs (binarized) against the answer.

Run: py demo/composition_fixture.py [--seeds 3000-3009] [--out FILE]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

F = N = 6
DIM, SENS = 8, 4
OPS = ("xor", "and", "or")
SIGMA = 0.8


# ------------------------------------------------------------ PID
def _H(p):
    p = p[p > 1e-15]
    return float(-(p * np.log2(p)).sum())


def _mi_y(pxy):
    """I(Y; X) for a joint array whose last axis is Y."""
    px = pxy.sum(-1)
    py = pxy.reshape(-1, pxy.shape[-1]).sum(0)
    return _H(px.ravel()) + _H(py) - _H(pxy.ravel())


def pid_imin(p):
    """Williams & Beer redundancy for p[x1, x2, y]. Returns R, U1, U2, S."""
    py = p.sum((0, 1))
    p1, p2 = p.sum(1), p.sum(0)                     # [x1, y], [x2, y]

    def spec(pxy, y):
        tot = 0.0
        px = pxy.sum(1)
        for x in range(pxy.shape[0]):
            if pxy[x, y] > 0:
                tot += pxy[x, y] / py[y] * math.log2((pxy[x, y] / px[x]) / py[y])
        return tot
    R = sum(py[y] * min(spec(p1, y), spec(p2, y)) for y in range(len(py)) if py[y] > 0)
    i1, i2, i12 = _mi_y(p1), _mi_y(p2), _mi_y(p)
    return {"R": R, "U1": i1 - R, "U2": i2 - R, "S": i12 - i1 - i2 + R}


def pid_broja(p):
    """BROJA: minimize I_q(Y; X1, X2) over q with p's (x1,y) and (x2,y) marginals."""
    shp = p.shape
    p1, p2 = p.sum(1), p.sum(0)
    cons = []
    for a in range(shp[0]):
        for y in range(shp[2]):
            cons.append({"type": "eq", "fun": lambda q, a=a, y=y:
                         q.reshape(shp)[a, :, y].sum() - p1[a, y]})
    for b in range(shp[1]):
        for y in range(shp[2]):
            cons.append({"type": "eq", "fun": lambda q, b=b, y=y:
                         q.reshape(shp)[:, b, y].sum() - p2[b, y]})
    f = lambda q: _mi_y(np.clip(q, 1e-15, 1).reshape(shp))
    best = None
    for start in (p.ravel(), (p1[:, None, :] * p2[None, :, :]
                              / np.maximum(p.sum((0, 1)), 1e-15)).ravel()):
        r = minimize(f, start, method="SLSQP", bounds=[(0, 1)] * p.size,
                     constraints=cons, options={"maxiter": 500, "ftol": 1e-12})
        if best is None or r.fun < best.fun:
            best = r
    q = np.clip(best.x, 0, 1).reshape(shp)
    q /= q.sum()
    i12, i1, i2 = _mi_y(p), _mi_y(p1), _mi_y(p2)
    # UI1 = I_q(Y; X1 | X2) = I_q(Y; X1, X2) - I_q(Y; X2)
    ui1 = _mi_y(q) - _mi_y(q.sum(0))
    si = i1 - ui1
    return {"R": si, "U1": ui1, "U2": i2 - si, "S": i12 - _mi_y(q)}


def joint(x1, x2, y):
    p = np.zeros((2, 2, 2))
    for a, b, c in zip(x1, x2, y):
        p[a, b, c] += 1
    return p / p.sum()


# ------------------------------------------------------------ world and cells
def answer(op, a, b):
    return {"xor": a ^ b, "and": a & b, "or": a | b}[op]


class Cell:
    def __init__(self, rng):
        self.u = rng.normal(0, 1, SENS)
        self.u /= np.linalg.norm(self.u)
        self.P = rng.normal(0, 1, (DIM, SENS))
        self.w = np.zeros(DIM + 1)

    def state(self, f, rng):
        x = (2 * f - 1)[:, None] * self.u[None, :] + rng.normal(0, SIGMA, (len(f), SENS))
        return np.tanh(x @ self.P.T)

    def fit(self, Z, f, steps=400, lr=0.5):
        X = np.hstack([Z, np.ones((len(Z), 1))])
        for _ in range(steps):
            p = 1 / (1 + np.exp(-X @ self.w))
            self.w -= lr * X.T @ (p - f) / len(f)

    def belief(self, Z):
        return 1 / (1 + np.exp(-(np.hstack([Z, np.ones((len(Z), 1))]) @ self.w)))


class MLP:
    """One hidden layer, tanh, sigmoid output, Adam; deterministic per seed."""

    def __init__(self, n_in, rng, hidden=32):
        self.W1 = rng.normal(0, 1 / math.sqrt(n_in), (n_in, hidden))
        self.b1 = np.zeros(hidden)
        self.W2 = rng.normal(0, 1 / math.sqrt(hidden), hidden)
        self.b2 = 0.0

    def forward(self, X):
        h = np.tanh(X @ self.W1 + self.b1)
        return h, 1 / (1 + np.exp(-(h @ self.W2 + self.b2)))

    def fit(self, X, y, rng, epochs=60, lr=0.01, batch=128):
        params = [self.W1, self.b1, self.W2]
        m = [np.zeros_like(p) for p in params] + [0.0]
        v = [np.zeros_like(p) for p in params] + [0.0]
        t = 0
        for _ in range(epochs):
            order = rng.permutation(len(X))
            for s in range(0, len(X), batch):
                idx = order[s:s + batch]
                h, p = self.forward(X[idx])
                g = (p - y[idx]) / len(idx)
                gW2, gb2 = h.T @ g, g.sum()
                gh = np.outer(g, self.W2) * (1 - h ** 2)
                grads = [X[idx].T @ gh, gh.sum(0), gW2, gb2]
                t += 1
                for k, gr in enumerate(grads):
                    m[k] = 0.9 * m[k] + 0.1 * gr
                    v[k] = 0.999 * v[k] + 0.001 * gr * gr
                    step = lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
                    if k == 3:
                        self.b2 -= step
                    else:
                        params[k] -= step

    def predict(self, X):
        return (self.forward(X)[1] > 0.5).astype(int)


def episodes(n, rng):
    f = rng.integers(0, 2, (n, F))
    op = rng.integers(0, len(OPS), n)
    a = rng.integers(0, F, n)
    b = (a + rng.integers(1, F, n)) % F
    c = rng.integers(0, N, n)
    y = np.array([answer(OPS[o], f[i, a[i]], f[i, b[i]]) for i, o in enumerate(op)])
    return {"f": f, "op": op, "a": a, "b": b, "c": c, "y": y}


def onehot(v, k):
    out = np.zeros((len(v), k))
    out[np.arange(len(v)), v] = 1
    return out


def hub_maps(Zs, k=4):
    """Generalized Procrustes into a shared k-dim hub (as latent.fit_hub)."""
    red = []
    for Z in Zs:
        mu = Z.mean(0)
        _, _, Vt = np.linalg.svd(Z - mu, full_matrices=False)
        red.append((mu, Vt[:k]))
    proj = [(Z - mu) @ P.T for Z, (mu, P) in zip(Zs, red)]
    ref = proj[0]
    for _ in range(10):
        rots = []
        for X in proj:
            U, _, Vt = np.linalg.svd(X.T @ ref)
            rots.append(U @ Vt)
        ref = np.mean([X @ R for X, R in zip(proj, rots)], 0)
    return [(mu, P, R) for (mu, P), R in zip(red, rots)]


# ------------------------------------------------------------ one seed
def run_seed(seed, n_local=2000, n_train=6000, n_test=3000):
    rng = np.random.default_rng(seed)
    cells = [Cell(rng) for _ in range(N)]
    f_loc = rng.integers(0, 2, (n_local, F))
    for i, cell in enumerate(cells):
        cell.fit(cell.state(f_loc[:, i], rng), f_loc[:, i])
    hub = hub_maps([cell.state(f_loc[:, i], rng) for i, cell in enumerate(cells)])

    def build(ep):
        n = len(ep["y"])
        Z = np.stack([cells[i].state(ep["f"][:, i], rng) for i in range(N)], 1)  # n,N,DIM
        B = np.stack([cells[i].belief(Z[:, i]) for i in range(N)], 1)           # n,N
        r = np.arange(n)
        q = np.hstack([onehot(ep["op"], len(OPS)), onehot(ep["a"], F), onehot(ep["b"], F)])
        own = Z[r, ep["c"]]
        H = np.mean([((Z[:, i] - mu) @ P.T) @ R for i, (mu, P, R) in enumerate(hub)], 0)
        ba, bb = B[r, ep["a"]], B[r, ep["b"]]
        return {
            "A": np.hstack([own, q]),
            "B": np.hstack([Z.reshape(n, -1), q]),
            "C": np.hstack([own, H, q]),
            "D": np.hstack([own, ba[:, None], bb[:, None], q]),
            "Draw": np.hstack([own, Z[r, ep["a"]], Z[r, ep["b"]], q]),
            "_ba": ba, "_bb": bb, "_B": B,
        }
    tr, te = episodes(n_train, rng), episodes(n_test, rng)
    Xtr, Xte = build(tr), build(te)
    out = {"seed": seed,
           "individual_accuracy": [float(((Xte["_B"][:, i] > 0.5) == te["f"][:, i]).mean())
                                   for i in range(N)]}
    costs = {"A": (0, 0), "B": (N, N * DIM), "C": (N, N * 4), "D": (2, 2), "Draw": (2, 2 * DIM)}
    models = {}
    for arm in ("A", "B", "C", "D", "Draw"):
        m = MLP(Xtr[arm].shape[1], np.random.default_rng(seed + 99))
        m.fit(Xtr[arm], tr["y"].astype(float), np.random.default_rng(seed + 98))
        models[arm] = m
        pred = m.predict(Xte[arm])
        out[arm] = {"acc": float((pred == te["y"]).mean()),
                    "by_op": {op: float((pred == te["y"])[te["op"] == k].mean())
                              for k, op in enumerate(OPS)},
                    "messages": costs[arm][0], "floats": costs[arm][1]}
    # paired intervention: remove one needed message (do nothing = 0.5)
    Xab = Xte["D"].copy()
    Xab[:, DIM] = 0.5
    pa = models["D"].predict(Xab)
    out["D_ablate_one"] = {"acc": float((pa == te["y"]).mean()),
                           "by_op": {op: float((pa == te["y"])[te["op"] == k].mean())
                                     for k, op in enumerate(OPS)}}
    # PID on what the asker actually received, per op
    out["pid"] = {}
    for k, op in enumerate(OPS):
        s = te["op"] == k
        p = joint((Xte["_ba"][s] > 0.5).astype(int), (Xte["_bb"][s] > 0.5).astype(int), te["y"][s])
        out["pid"][op] = {"broja": pid_broja(p), "imin": pid_imin(p)}
    out["majority"] = {op: float(max(te["y"][te["op"] == k].mean(), 1 - te["y"][te["op"] == k].mean()))
                       for k, op in enumerate(OPS)}
    return out


def instrument_checks():
    xor = np.zeros((2, 2, 2))
    copy = np.zeros((2, 2, 2))
    for a in (0, 1):
        for b in (0, 1):
            xor[a, b, a ^ b] = 0.25
        copy[a, a, a] = 0.5
    res = {"xor": {"broja": pid_broja(xor), "imin": pid_imin(xor)},
           "copy": {"broja": pid_broja(copy), "imin": pid_imin(copy)}}
    ok = (abs(res["xor"]["broja"]["S"] - 1) < 1e-3 and abs(res["xor"]["imin"]["S"] - 1) < 1e-9
          and abs(res["copy"]["broja"]["R"] - 1) < 1e-3 and abs(res["copy"]["imin"]["R"] - 1) < 1e-9)
    return ok, res


def boot(d, n=4000):
    rng = np.random.default_rng(0)
    d = np.asarray(d)
    ms = np.sort([rng.choice(d, len(d)).mean() for _ in range(n)])
    return [float(d.mean()), float(ms[int(.025 * n)]), float(ms[int(.975 * n)])]


def summarize(runs):
    arms = ("A", "B", "C", "D", "Draw")
    acc = {a: {op: float(np.mean([r[a]["by_op"][op] for r in runs])) for op in OPS} for a in arms}
    xor = lambda a: [r[a]["by_op"]["xor"] for r in runs]
    return {
        "accuracy_by_op": acc,
        "majority_by_op": {op: float(np.mean([r["majority"][op] for r in runs])) for op in OPS},
        "individual_accuracy_mean": float(np.mean([r["individual_accuracy"] for r in runs])),
        "D_minus_A_xor": boot(np.subtract(xor("D"), xor("A"))),
        "D_minus_C_xor": boot(np.subtract(xor("D"), xor("C"))),
        "D_minus_B_xor": boot(np.subtract(xor("D"), xor("B"))),
        "Draw_minus_D_xor": boot(np.subtract(xor("Draw"), xor("D"))),
        "D_ablate_one_by_op": {op: float(np.mean([r["D_ablate_one"]["by_op"][op] for r in runs]))
                               for op in OPS},
        "pid_mean": {op: {m: {k: float(np.mean([r["pid"][op][m][k] for r in runs]))
                              for k in ("R", "U1", "U2", "S")} for m in ("broja", "imin")}
                     for op in OPS},
        "costs": {a: {"messages": runs[0][a]["messages"], "floats": runs[0][a]["floats"]}
                  for a in arms},
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="3000-3009")
    ap.add_argument("--out")
    o = ap.parse_args(argv)
    ok, checks = instrument_checks()
    print("instrument checks", "PASS" if ok else "FAIL", flush=True)
    if not ok:
        print(json.dumps(checks, indent=1))
        return 1
    lo, hi = (int(v) for v in o.seeds.split("-"))
    runs = []
    for s in range(lo, hi + 1):
        runs.append(run_seed(s))
        print("seed", s, "done", flush=True)
    summ = summarize(runs)
    print(json.dumps(summ, indent=1))
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/138-distributed-compositional-integration.md",
                                           "experiment": "H1", "instrument_checks": checks,
                                           "summary": summ, "runs": runs}, indent=1),
                               encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
