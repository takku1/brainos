"""Harmonic coupling fixture (doc 137): which oscillation concept makes a
population of cells know the world best? Needs numpy (research fixture).

Run: py demo/harmonic_coupling_fixture.py [--seeds 1000-1009] [--out FILE]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

N, D, OBS = 12, 6, 3
RHO, SD, GAIN = 0.99, 0.3, 0.3
T, BURN = 2000, 500
BUDGETS = (0.0, 0.05, 0.1, 0.2, 0.4, 0.7, 1.0)
KAPPAS = (0.0, 0.1, 0.3, 1.0, 3.0, 10.0)
ARMS = ("uniform", "random", "phase", "structural")


def world(kind, rng):
    if kind == "global":
        return [rng.normal(0, 1 / math.sqrt(D), (OBS, D)) for _ in range(N)]
    Hs = []
    for i in range(N):
        g = i % 3
        H = rng.normal(0, 0.1, (OBS, D))
        H[:, 2 * g:2 * g + 2] = rng.normal(0, 1, (OBS, 2))
        Hs.append(H)
    return Hs


def run(kind, arm, b, kappa, seed, steps=T, norm_gain=False):
    rng = np.random.default_rng(seed)
    Hs = world(kind, rng)
    sim = np.random.default_rng(seed + 7)          # same world path for all arms
    gate_rng = np.random.default_rng(seed + 11)
    a = sim.normal(0, 1, D)
    est = np.zeros((N, D))
    theta = gate_rng.uniform(0, 2 * math.pi, N)
    omega = gate_rng.normal(1.0, 0.2, N)
    U = np.zeros((N, N))
    S = np.array([[np.linalg.norm(Hs[i] @ Hs[j].T) for j in range(N)] for i in range(N)])
    np.fill_diagonal(S, 0)
    off = ~np.eye(N, dtype=bool)
    # Correction (doc 137, run 2): gain scaled per cell so the local step
    # is stable for strong sensors; run 1 used a fixed gain.
    gains = [GAIN / max(1.0, float(np.linalg.eigvalsh(H.T @ H).max())) if norm_gain
             else GAIN for H in Hs]
    err, R = [], []
    for t in range(steps):
        a = RHO * a + math.sqrt(1 - RHO ** 2) * sim.normal(0, 1, D)
        ys = [H @ a + sim.normal(0, SD, OBS) for H in Hs]
        est = RHO * est
        # usefulness: how well j's estimate explains i's data vs i's peers
        pred_err = np.array([[np.mean((ys[i] - Hs[i] @ est[j]) ** 2)
                              for j in range(N)] for i in range(N)])
        u = np.diag(pred_err)[:, None] - pred_err
        U = 0.98 * U + 0.02 * u
        for i in range(N):
            est[i] += gains[i] * Hs[i].T @ (ys[i] - Hs[i] @ est[i])
        if arm == "uniform":
            gate = np.ones((N, N))
        elif arm == "random":
            gate = gate_rng.uniform(0, 1, (N, N))
        elif arm == "structural":
            gate = S
        else:
            rel = U - U[off].reshape(N, N - 1).mean(1, keepdims=True)
            C = np.maximum(rel, 0)
            C = (C + C.T) / 2
            sc = C[off].std() or 1.0
            C = kappa * C / sc
            np.fill_diagonal(C, 0)
            dth = omega + (C * np.sin(theta[None, :] - theta[:, None])).sum(1)
            theta = (theta + 0.1 * dth + gate_rng.normal(0, 0.05, N)) % (2 * math.pi)
            gate = ((1 + np.cos(theta[None, :] - theta[:, None])) / 2) ** 4
        gate = gate * off
        m = gate[off].mean()
        if b > 0 and m > 0:
            w = b * gate / m / (N - 1)
            est = est + w @ est - w.sum(1, keepdims=True) * est
        if t >= BURN:
            err.append(np.mean((est - a) ** 2))
            R.append(abs(np.exp(1j * theta).mean()))
    return {"err": float(np.mean(err)), "R_mean": float(np.mean(R)),
            "R_std": float(np.std(R))}


def boot(d, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    d = np.asarray(d)
    ms = np.sort([rng.choice(d, len(d)).mean() for _ in range(n)])
    return [float(d.mean()), float(ms[int(.025 * n)]), float(ms[int(.975 * n)])]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="1000-1009")
    ap.add_argument("--steps", type=int, default=T)
    ap.add_argument("--out")
    ap.add_argument("--worlds", default="global,modular")
    ap.add_argument("--norm-gain", action="store_true")
    o = ap.parse_args(argv)
    lo, hi = (int(v) for v in o.seeds.split("-"))
    seeds = list(range(lo, hi + 1))
    raw = {}
    worlds = o.worlds.split(",")
    for kind in worlds:
        for arm in ARMS:
            for b in BUDGETS:
                k = 1.0 if arm == "phase" else 0.0
                raw[f"{kind}|{arm}|b{b}"] = [run(kind, arm, b, k, s, o.steps, o.norm_gain) for s in seeds]
        for kappa in KAPPAS:
            raw[f"{kind}|phase-sweep|k{kappa}"] = [run(kind, "phase", 0.4, kappa, s, o.steps, o.norm_gain)
                                                   for s in seeds]
        print(kind, "done", flush=True)
    summ = {}
    for kind in worlds:
        curves = {arm: {b: float(np.mean([r["err"] for r in raw[f"{kind}|{arm}|b{b}"]]))
                        for b in BUDGETS} for arm in ARMS}
        best = {arm: min(curves[arm], key=curves[arm].get) for arm in ARMS}
        e = lambda arm: [r["err"] for r in raw[f"{kind}|{arm}|b{best[arm]}"]]
        sweep = {k: {m: float(np.mean([r[m] for r in raw[f"{kind}|phase-sweep|k{k}"]]))
                     for m in ("err", "R_mean", "R_std")} for k in KAPPAS}
        u = [curves["uniform"][b] for b in BUDGETS]
        summ[kind] = {
            "error_by_budget": curves, "best_budget": best,
            "C1_uniform_monotone_decreasing": all(x >= y for x, y in zip(u, u[1:])),
            "C2_phase_minus_uniform_at_best": boot(np.subtract(e("phase"), e("uniform"))),
            "C2_phase_minus_random_at_best": boot(np.subtract(e("phase"), e("random"))),
            "structural_minus_uniform_at_best": boot(np.subtract(e("structural"), e("uniform"))),
            "kappa_sweep_b0.4": sweep,
            "C3_argmin_err": min(sweep, key=lambda k: sweep[k]["err"]),
            "C3_argmax_R_std": max(sweep, key=lambda k: sweep[k]["R_std"]),
            "C3_argmax_R_mean": max(sweep, key=lambda k: sweep[k]["R_mean"]),
        }
    print(json.dumps(summ, indent=1))
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/137-harmonic-coupling.md",
                                           "summary": summ, "raw": raw}, indent=1),
                               encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
