"""H2b: factorial ablation and adaptation for learned routing (doc 138).

Research fixture (numpy). Reuses the H2 world (demo/coordination_fixture.py,
left unchanged so commit e1a19b3 stays reproducible).

Every learned arm shares one answer mechanism (per (question, coalition)
tables plus a per-op table fed only by coalitions that have shown value on
their question), one exploration policy (5% random joint exploration, UCB
bonuses on members and on the coalition), and the same observations
(question, received beliefs, own correctness). Arms differ only in which
value terms they score:

    A   members credited per question          (no transfer, no interaction)
    B   members credited per label              (transfer only)
    C   A + coalition evidence on this question (interaction only)
    D   B + C + coalition-to-member bridge      (H2's interaction arm)
    D0  B + C without the bridge

Privileged information: learned arms receive holders=None; any access
raises. Only `fixed` sees holders.

Forgetting modes for every evidence store: none, exp (per-update discount,
n <- g n + 1), window (last W updates), cpd (full history plus a recent
window; a divergence beyond delta archives the history and restarts from
recent evidence, restoring an archived state that matches the recent
evidence, so earlier competence is kept rather than erased).

Run:
  py demo/coordination_ablation_fixture.py ablation [--seeds 4000-4009] [--out F]
  py demo/coordination_ablation_fixture.py adapt    [--seeds 4000-4009] [--out F]
"""
import argparse
import copy
import itertools
import json
import math
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coordination_fixture as h2  # noqa: E402

N = h2.N
PAIRS = h2.PAIRS
CFG = {"A": (0, 0, 0), "B": (1, 0, 0), "C": (0, 1, 0), "D": (1, 1, 1), "D0": (1, 1, 0)}
GAMMA, WINDOW, RECENT = 0.98, 50, 30
T_TRAIN, T_TEST, T_ADAPT = 6000, 2000, 6000
ROLL = 200


class Ev:
    """Evidence store (sum S, effective count N) over a flat index space."""

    def __init__(self, size, mode, delta):
        self.mode, self.delta = mode, delta
        self.S = np.zeros(size)
        self.N = np.zeros(size)
        self.buf, self.arch = {}, {}
        self.detections = 0

    def add(self, k, r):
        m = self.mode
        if m == "none":
            self.S[k] += r; self.N[k] += 1
        elif m == "exp":
            self.S[k] = GAMMA * self.S[k] + r; self.N[k] = GAMMA * self.N[k] + 1
        elif m == "window":
            d = self.buf.setdefault(k, deque(maxlen=WINDOW))
            if len(d) == WINDOW:
                self.S[k] -= d[0]
            else:
                self.N[k] += 1
            d.append(r); self.S[k] += r
        else:  # cpd
            self.S[k] += r; self.N[k] += 1
            d = self.buf.setdefault(k, deque(maxlen=RECENT))
            d.append(r)
            if len(d) == RECENT and self.N[k] >= 2 * RECENT:
                mr = sum(d) / RECENT
                if abs(mr - self.S[k] / self.N[k]) > self.delta:
                    self.detections += 1
                    old = (self.S[k] - sum(d), self.N[k] - RECENT)
                    arch = self.arch.setdefault(k, [])
                    hit = next((x for x in arch if x[1] >= 2 * RECENT
                                and abs(x[0] / x[1] - mr) < self.delta / 2), None)
                    if hit is not None:
                        arch.remove(hit)
                        self.S[k], self.N[k] = hit[0] + sum(d), hit[1] + RECENT
                    else:
                        self.S[k], self.N[k] = sum(d), RECENT
                    arch.append(old)
                    del arch[:-3]

    def mean(self, k, prior=0.5):
        return self.S[k] / self.N[k] if self.N[k] > 0 else prior

    def state_floats(self):
        used = int((self.N > 0).sum())
        extra = sum(len(d) for d in self.buf.values()) + 2 * sum(len(a) for a in self.arch.values())
        return 2 * used + extra


class Router:
    def __init__(self, arm, env, forget, rng):
        self.arm, self.rng = arm, rng
        self.L, self.no = env["labels"], len(env["ops"])
        L = self.L
        self.C = self.no * L * L
        self.T, self.I, self.Br = CFG.get(arm, (0, 0, 0))
        mk = lambda size, d: Ev(size, forget, d)
        self.base = mk(self.no, 0.25)
        self.pair = mk(self.C * N * N, 0.25)
        self.rel, self.lab = mk(L * N, 0.5), mk(L * N, 0.25)
        self.relq, self.labq = mk(self.C * 2 * N, 0.5), mk(self.C * 2 * N, 0.25)
        self.cell = mk(self.C * N * N * 4, 0.25)
        self.gen = mk(self.no * 4, 0.25)
        cs = np.arange(self.C)
        self.c_op, self.c_a, self.c_b = cs // (L * L), (cs // L) % L, cs % L
        self.t = self.explore = self.updates = self.route_ops = 0

    def cix(self, ctx):
        op, a, b = ctx
        return (op * self.L + a) * self.L + b

    def _bm(self, op):
        return self.base.mean(op)

    def _value(self, ctx, greedy):
        op, a, b = ctx
        c = self.cix(ctx)
        bm = self._bm(op)
        sl = slice(c * N * N, (c + 1) * N * N)
        pn = self.pair.N[sl].reshape(N, N)
        ps = self.pair.S[sl].reshape(N, N)
        if self.T:
            ka, kb = slice(a * N, a * N + N), slice(b * N, b * N + N)
            rel, lab = self.rel, self.lab
        else:
            ka, kb = slice(c * 2 * N, c * 2 * N + N), slice(c * 2 * N + N, c * 2 * N + 2 * N)
            rel, lab = self.relq, self.labq
        ma = np.abs(rel.S[ka] / (rel.N[ka] + 5)) + lab.S[ka] / (lab.N[ka] + 5)
        mb = np.abs(rel.S[kb] / (rel.N[kb] + 5)) + lab.S[kb] / (lab.N[kb] + 5)
        V = ma[:, None] + mb[None, :]
        ops = 2 * N + N * N
        if self.I:
            V = V + np.where(pn >= 4, ps / np.maximum(pn, 1) - bm, 0.0)
        if self.Br:
            PS = self.pair.S.reshape(self.C, N, N)
            PN = self.pair.N.reshape(self.C, N, N)
            bctx = np.array([self._bm(o) for o in range(self.no)])[self.c_op]
            ex = np.where(PN >= 6, PS / np.maximum(PN, 1) - bctx[:, None, None], 0.0)
            rows, cols = ex.max(2), ex.max(1)
            tr = np.zeros((2, N))
            for s, lb in ((0, a), (1, b)):
                if (self.c_a == lb).any():
                    tr[s] = np.maximum(tr[s], rows[self.c_a == lb].max(0))
                if (self.c_b == lb).any():
                    tr[s] = np.maximum(tr[s], cols[self.c_b == lb].max(0))
            V = V + tr[0][:, None] + tr[1][None, :]
            ops += self.C * N * N
        if not greedy:
            lt = math.log(self.t + 2)
            V = V + 0.3 * (np.sqrt(lt / (rel.N[ka] + 1))[:, None] + np.sqrt(lt / (rel.N[kb] + 1))[None, :]) \
                  + 0.3 * np.sqrt(lt / (pn + 1))
        self.route_ops += ops
        np.fill_diagonal(V, -1e9)
        return V

    def trusted(self, ctx, i, j):
        k = (self.cix(ctx) * N + i) * N + j
        n = self.pair.N[k]
        return n >= 6 and self.pair.S[k] / n - self._bm(ctx[0]) > 0.1

    def choose(self, ctx, holders, greedy):
        if self.arm == "fixed":
            return holders[ctx[1]], holders[ctx[2]]
        if self.arm == "random" or (not greedy and self.rng.random() < 0.05):
            if self.arm != "random":
                self.explore += 1
            return PAIRS[int(self.rng.integers(len(PAIRS)))]
        V = self._value(ctx, greedy)
        flat = np.flatnonzero(V >= V.max() - 1e-12)
        k = flat[int(self.rng.integers(len(flat)))]
        return int(k // N), int(k % N)

    def _answer(self, ctx, i, j, xa, xb):
        base = ((self.cix(ctx) * N + i) * N + j) * 4
        if self.cell.N[base:base + 4].sum() >= 8:
            m = self.cell.mean(base + 2 * xa + xb)
        else:
            m = self.gen.mean(ctx[0] * 4 + 2 * xa + xb)
        return int(self.rng.integers(2)) if m == 0.5 else int(m > 0.5)

    def step(self, ctx, beliefs, y, holders, learn=True, greedy=False):
        xb = (beliefs > 0.5).astype(int)
        i, j = self.choose(ctx, holders, greedy)
        r = int(self._answer(ctx, i, j, xb[i], xb[j]) == y)
        if learn:
            self.t += 1
            op, a, b = ctx
            c = self.cix(ctx)
            pk = (c * N + i) * N + j
            self.cell.add(pk * 4 + 2 * xb[i] + xb[j], y)
            if self.arm == "fixed" or self.trusted(ctx, i, j):
                self.gen.add(op * 4 + 2 * xb[i] + xb[j], y)
            bm = self._bm(op)
            self.base.add(op, r)
            self.pair.add(pk, r)
            sy = 2 * y - 1
            for s, lb, cl in ((0, a, i), (1, b, j)):
                v = (2 * xb[cl] - 1) * sy
                self.rel.add(lb * N + cl, v); self.lab.add(lb * N + cl, r - bm)
                self.relq.add((c * 2 + s) * N + cl, v); self.labq.add((c * 2 + s) * N + cl, r - bm)
            self.updates += 6
        return r

    def stores(self):
        used = [self.base, self.pair, self.cell, self.gen]
        if self.arm in CFG:
            used += [self.rel, self.lab] if self.T else [self.relq, self.labq]
        return used

    def costs(self):
        return {"state_floats": sum(e.state_floats() for e in self.stores()),
                "explore_messages": 2 * self.explore, "routing_ops": self.route_ops,
                "updates": self.updates, "counterfactual_evals": 0,
                "detections": sum(e.detections for e in self.stores())}


def swap(o, i, j):
    o = list(o); o[i], o[j] = o[j], o[i]
    return o


def world(env_name, seed):
    env = h2.ENVS[env_name]
    cells, rng = h2.make_cells(seed)
    obs = list(rng.permutation(env["obs"]))
    lp = list(itertools.combinations(range(env["labels"]), 2))
    order = rng.permutation(len(lp))
    held, trained = [lp[k] for k in order[:5]], [lp[k] for k in order[5:]]

    def data(n, pairs, o):
        f = rng.integers(0, 2, (n, N))
        B = h2.beliefs_for(cells, o, f, rng)
        C = h2.contexts(env, pairs, n, rng)
        y = [h2.target(env["ops"][c[0]], f[t, c[1]], f[t, c[2]]) for t, c in enumerate(C)]
        return C, B, y

    def holders(o):
        hd = {}
        for j, fct in enumerate(o):
            hd.setdefault(fct, j)
        return hd

    return env, obs, held, trained, data, holders, rng


def holders_for(arm, hd):
    return hd if arm == "fixed" else None


def run_ablation(args):
    env_name, seed = args
    env, obs, held, trained, data, holders, rng = world(env_name, seed)
    tr, te_in, te_out = data(T_TRAIN, trained, obs), data(T_TEST, trained, obs), data(T_TEST, held, obs)
    h1 = holders(obs)
    out, curves = {}, {}
    for arm in ("fixed", "random", "A", "B", "C", "D", "D0"):
        R = Router(arm, env, "none", np.random.default_rng(seed * 37 + len(arm) * 7 + ord(arm[0])))
        hd = holders_for(arm, h1)
        corr = [R.step(c, b, y, hd) for c, b, y in zip(*tr)]
        fz = lambda d: float(np.mean([R.step(c, b, y, hd, learn=False, greedy=True) for c, b, y in zip(*d)]))
        curves[arm] = np.array(corr)
        out[arm] = {"last1000": float(np.mean(corr[-1000:])), "frozen_trained": fz(te_in),
                    "frozen_heldout": fz(te_out), **R.costs()}
    for arm in out:
        out[arm]["regret"] = float((curves["fixed"] - curves[arm]).sum())
        out[arm]["reach95"] = h2.first_reach(curves[arm], curves["fixed"], 0.95)
    return env_name, seed, out


SCEN = ("stable", "abrupt", "drift", "recurring")
MODES = ("none", "exp", "window", "cpd")


def run_adapt(args):
    env_name, seed = args
    env, obs, held, trained, data, holders, rng = world(env_name, seed)
    tr = data(T_TRAIN, trained, obs)
    obs2 = list(rng.permutation(env["obs"]))
    while obs2 == obs:
        obs2 = list(rng.permutation(env["obs"]))
    d1, d2, d3 = swap(obs, 0, 1), None, None
    d2 = swap(d1, 2, 3); d3 = swap(d2, 4, 5)
    q = T_ADAPT // 4
    plan = {"stable": [(obs, T_ADAPT)], "abrupt": [(obs2, T_ADAPT)],
            "drift": [(d1, q), (d2, q), (d3, q), (d3, q)],
            "recurring": [(obs2, T_ADAPT // 2), (obs, T_ADAPT // 2)]}
    segs = {s: [(o, n, data(n, trained, o)) for o, n in plan[s]] for s in SCEN}
    res = {}
    for mode in MODES:
        for arm in ("fixed", "B", "D"):
            R0 = Router(arm, env, mode, np.random.default_rng(seed * 41 + ord(arm[0])))
            hd = holders_for(arm, holders(obs))
            pre = [R0.step(c, b, y, hd) for c, b, y in zip(*tr)]
            for sc in SCEN:
                R = copy.deepcopy(R0)
                det0 = sum(e.detections for e in R.stores())
                corr, changes, pos = [], [], 0
                for k, (o, n, dd) in enumerate(segs[sc]):
                    if k == 0 or o != segs[sc][k - 1][0]:
                        changes.append(pos)
                    hdk = holders_for(arm, holders(o))
                    corr += [R.step(c, b, y, hdk) for c, b, y in zip(*dd)]
                    pos += n
                res[(mode, arm, sc)] = {"corr": np.array(corr), "changes": changes,
                                        "pre_last1000": float(np.mean(pre[-1000:])),
                                        "detections": sum(e.detections for e in R.stores()) - det0,
                                        **{k: v for k, v in R.costs().items() if k != "detections"}}
    out = {}
    k = np.ones(ROLL) / ROLL
    for (mode, arm, sc), v in res.items():
        if arm == "fixed":
            continue
        fx = res[(mode, "fixed", sc)]["corr"]
        a = v["corr"]
        rec = []
        bounds = v["changes"] + [len(a)]
        if sc == "stable":
            bounds = [0, len(a)]
        for s0, s1 in zip(bounds[:-1], bounds[1:]):
            if sc == "stable":
                break
            ra = np.convolve(a[s0:s1], k, "valid"); rf = np.convolve(fx[s0:s1], k, "valid")
            hit = np.flatnonzero(ra >= 0.9 * rf)
            rec.append(int(hit[0] + ROLL) if len(hit) else None)
        row = {"acc": float(a.mean()), "regret": float((fx - a).sum()), "recovery": rec,
               "detections": v["detections"], "pre_last1000": v["pre_last1000"],
               "state_floats": v["state_floats"]}
        if sc == "recurring":
            half = len(a) // 2
            row["return_first500"] = float(a[half:half + 500].mean())
            row["fixed_return_first500"] = float(fx[half:half + 500].mean())
        out[f"{mode}|{arm}|{sc}"] = row
    return env_name, seed, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("ablation", "adapt"))
    ap.add_argument("--seeds", default="4000-4009")
    ap.add_argument("--envs")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out")
    o = ap.parse_args(argv)
    lo, hi = (int(v) for v in o.seeds.split("-"))
    envs = (o.envs or ("compose,xor_only,null,redundant" if o.what == "ablation" else "compose,xor_only")).split(",")
    fn = run_ablation if o.what == "ablation" else run_adapt
    jobs = [(e, s) for e in envs for s in range(lo, hi + 1)]
    with ProcessPoolExecutor(o.workers) as ex:
        rows = list(ex.map(fn, jobs))
    runs = {}
    for e, s, r in rows:
        runs.setdefault(e, {})[str(s)] = r
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/138-distributed-compositional-integration.md",
                                           "experiment": f"H2b-{o.what}", "seeds": o.seeds, "runs": runs}, indent=1),
                               encoding="utf-8")
    print("done", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
