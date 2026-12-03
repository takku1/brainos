"""H3 temporal coordination fixture (doc 138). Research fixture (numpy).

Question: does oscillatory timing improve the execution of known functional
coalitions under concurrent activity, against strong non-oscillatory
schedulers? Routing is identical for every arm (each activity knows which
cells hold its inputs, the end state of H2/H4 learning), so differences
come from timing alone. Oscillation never decides relevance: a cell only
ever sends for an activity that needs it and whose input is ready.

World: N cells, cell c holds a binary factor that flips with hazard h per
tick. Activities arrive asynchronously; each needs three cells in two
stages: stage 1 combines c0 and c1, stage 2 then needs c2 (dependency).
Each input becomes available after its own random delay (asynchronous
observation). The answer x0 ^ x1 ^ x2 is scored against the factors at
the completion tick, so inputs sampled at different times or long before
completion are wrong with growing probability. Utility = correct before
the deadline. Each cell sends at most one message per tick; the channel
carries at most `budget` messages per tick. Hub cells join many activities.

Arms (timing policy only):
  A always-on   every cell sends every tick for one of its activities (round robin)
  B slicing     activity k owns slot k mod S; its cells send in that slot
  C event       each cell sends a missing input as soon as ready and free (FIFO)
  D edf-gang    earliest deadline first; all of an activity's current-stage
                cells send in the same tick, only when all are ready and free
  E osc-cell    one Kuramoto phase per cell, coupled to co-active cells; a cell
                sends (earliest deadline) when its phase wraps
  F osc-bind    one phase per (cell, activity) binding: bindings of one activity
                attract (alignment), bindings of one cell repel (separation);
                a binding sends when its phase wraps
  F0            F without repulsion (separation ablation)

Run: py demo/temporal_coordination_fixture.py [--seeds 7000-7009] [--grid] [--out F]
"""
import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

T_SIM = 3000
ENVS = {
    "concurrent": dict(N=8, rate=0.35, hazard=0.06, delay_p=0.35, dl=(12, 36), budget=4, hub_w=3.0, disjoint=False),
    "contended": dict(N=8, rate=0.6, hazard=0.06, delay_p=0.35, dl=(12, 36), budget=4, hub_w=3.0, disjoint=False),
    "null": dict(N=8, rate=0.15, hazard=0.0, delay_p=0.35, dl=(12, 36), budget=99, hub_w=1.0, disjoint=True),
}
GRID = {"A": [{}], "C": [{}], "D": [{}],
        "B": [{"S": s} for s in (2, 3, 4, 6)],
        "E": [{"P": p, "K": k} for p in (3, 4, 6) for k in (0.2, 0.5, 1.0)],
        "F": [{"P": p, "K": k, "Kr": kr} for p in (3, 4, 6) for k in (0.2, 0.5, 1.0) for kr in (0.3, 0.6)],
        "F0": [{"P": p, "K": k, "Kr": 0.0} for p in (3, 4, 6) for k in (0.2, 0.5, 1.0)]}
TAU = 2 * math.pi


def world(env, seed):
    rng = np.random.default_rng(seed)
    N = env["N"]
    flips = rng.random((T_SIM, N)) < env["hazard"]
    vals = (rng.integers(0, 2, N)[None, :] + np.cumsum(flips, 0)) % 2
    w = np.ones(N); w[:2] = env["hub_w"]; w /= w.sum()
    acts, recent = [], []
    for t in range(T_SIM):
        for _ in range(rng.poisson(env["rate"])):
            if env["disjoint"]:
                busy = {c for (t0, cs) in recent if t - t0 < 15 for c in cs}
                free = [c for c in range(N) if c not in busy]
                cells = list(rng.choice(free, 3, replace=False)) if len(free) >= 3 else list(rng.choice(N, 3, replace=False))
            else:
                cells = list(rng.choice(N, 3, replace=False, p=w))
            cells = [int(c) for c in cells]
            recent.append((t, cells))
            acts.append({"id": len(acts), "t": t, "c": cells, "dl": t + int(rng.integers(*env["dl"])),
                         "d": [int(x) - 1 for x in rng.geometric(env["delay_p"], 3)]})
    return vals, acts


def simulate(env, vals, acts, arm, prm, seed):
    rng = np.random.default_rng(seed)
    N, B = env["N"], env["budget"]
    by_t = {}
    for a in acts:
        by_t.setdefault(a["t"], []).append(a)
    active = []
    S = {"done": 0, "correct": 0, "late": 0, "starved": 0, "msgs": 0, "blocked": 0, "ops": 0,
         "lat": [], "stale": [], "spread": []}
    theta = rng.uniform(0, TAU, N)
    omega = TAU / prm.get("P", 4)
    for t in range(T_SIM):
        for a in by_t.get(t, []):
            st = dict(a, stage=1, need=a["c"][:2], ready={a["c"][0]: t + a["d"][0], a["c"][1]: t + a["d"][1]},
                      samp={}, inter=None, s1=None, sent=0,
                      psi={c: rng.uniform(0, TAU) for c in a["c"]})
            active.append(st)
        keep = []
        for st in active:
            if t > st["dl"]:
                S["late"] += 1
                S["starved"] += int(st["sent"] == 0)
            else:
                keep.append(st)
        active = keep

        def elig(c, st, refresh=True):
            return c in st["need"] and st["ready"][c] <= t and (refresh or c not in st["samp"])

        req = []
        if arm == "A":
            for c in range(N):
                el = sorted((st for st in active if elig(c, st)), key=lambda s: s["id"])
                if el:
                    req.append((c, el[t % len(el)]))
            req = [req[k] for k in rng.permutation(len(req))]
        elif arm == "B":
            for st in sorted(active, key=lambda s: s["dl"]):
                if st["id"] % prm["S"] == t % prm["S"]:
                    req += [(c, st) for c in st["need"] if elig(c, st)]
        elif arm == "C":
            for c in range(N):
                el = sorted((st for st in active if elig(c, st, refresh=False)),
                            key=lambda s: (s["ready"][c], s["id"]))
                if el:
                    req.append((c, el[0]))
            req.sort(key=lambda x: (x[1]["ready"][x[0]], x[1]["id"]))
        elif arm == "D":
            used, n = set(), 0
            for st in sorted(active, key=lambda s: s["dl"]):
                cs = st["need"]
                S["ops"] += len(cs)
                if all(st["ready"][c] <= t for c in cs) and not used & set(cs) and n + len(cs) <= B:
                    req += [(c, st) for c in cs]
                    used |= set(cs); n += len(cs)
        elif arm == "E":
            nb = [[] for _ in range(N)]
            for st in active:
                for c in st["c"]:
                    nb[c] += [x for x in st["c"] if x != c]
            new = theta.copy()
            for c in range(N):
                cp = np.mean([math.sin(theta[j] - theta[c]) for j in nb[c]]) if nb[c] else 0.0
                S["ops"] += len(nb[c])
                new[c] = theta[c] + omega + prm["K"] * cp
            for c in range(N):
                if new[c] >= TAU:
                    el = sorted((st for st in active if elig(c, st)), key=lambda s: s["dl"])
                    if el:
                        req.append((c, el[0]))
            theta = new % TAU
        else:  # F / F0
            binds = {}
            for st in active:
                for c in st["c"]:
                    binds.setdefault(c, []).append(st)
            upd = []
            for st in active:
                for c in st["c"]:
                    others = [st["psi"][x] for x in st["c"] if x != c]
                    att = np.mean([math.sin(p - st["psi"][c]) for p in others])
                    rivals = [s2["psi"][c] for s2 in binds[c] if s2 is not st]
                    rep = np.mean([math.sin(p - st["psi"][c]) for p in rivals]) if rivals else 0.0
                    S["ops"] += len(others) + len(rivals)
                    upd.append((st, c, st["psi"][c] + omega + prm["K"] * att - prm["Kr"] * rep))
            for st, c, p in upd:
                if p >= TAU and elig(c, st):
                    req.append((c, st))
                st["psi"][c] = p % TAU
            req.sort(key=lambda x: x[1]["dl"])
        used, sends = set(), []
        for c, st in req:
            if c in used or len(sends) >= B:
                S["blocked"] += 1
                continue
            used.add(c); sends.append((c, st))
        for c, st in sends:
            st["samp"][c] = (t, int(vals[t, c])); st["sent"] += 1; S["msgs"] += 1
        keep = []
        for st in active:
            if st["stage"] == 1 and all(c in st["samp"] for c in st["need"]):
                c0, c1 = st["need"]
                st["inter"] = st["samp"][c0][1] ^ st["samp"][c1][1]
                st["s1"] = [st["samp"][c0][0], st["samp"][c1][0]]
                S["spread"].append(abs(st["s1"][0] - st["s1"][1]))
                c2 = st["c"][2]
                st["stage"], st["need"] = 2, [c2]
                st["ready"][c2] = t + 1 + st["d"][2]
                st["samp"].pop(c2, None)
            elif st["stage"] == 2 and st["c"][2] in st["samp"]:
                c0, c1, c2 = st["c"]
                ans = st["inter"] ^ st["samp"][c2][1]
                tgt = int(vals[t, c0] ^ vals[t, c1] ^ vals[t, c2])
                S["done"] += 1; S["correct"] += int(ans == tgt)
                S["lat"].append(t - st["t"]); S["stale"].append(t - min(st["s1"]))
                continue
            keep.append(st)
        active = keep
    n = len(acts)
    return {"utility": S["correct"] / n, "deadline_success": S["done"] / n,
            "accuracy_when_done": S["correct"] / max(1, S["done"]),
            "latency": float(np.mean(S["lat"])) if S["lat"] else None,
            "staleness": float(np.mean(S["stale"])) if S["stale"] else None,
            "stage1_spread": float(np.mean(S["spread"])) if S["spread"] else None,
            "msgs_per_activity": S["msgs"] / n, "blocked_per_activity": S["blocked"] / n,
            "starved": S["starved"] / n, "ops_per_tick": S["ops"] / T_SIM, "n": n}


def run(args):
    env_name, seed, grid = args
    env = ENVS[env_name]
    vals, acts = world(env, seed)
    out = {}
    for arm, prms in GRID.items():
        for prm in (prms if grid else [SELECTED.get(arm, prms[0])]):
            key = arm + ("" if not prm else "|" + ",".join(f"{k}={v}" for k, v in prm.items()))
            out[key] = simulate(env, vals, acts, arm, prm, seed * 53 + len(key))
    return env_name, seed, out


# Best setting per arm by mean utility over concurrent + contended on
# engineering seeds 7000-7009 (results/temporal-h3/grid-eng.json); frozen.
SELECTED = {"B": {"S": 2}, "E": {"P": 3, "K": 0.5}, "F": {"P": 3, "K": 0.5, "Kr": 0.6},
            "F0": {"P": 3, "K": 1.0, "Kr": 0.0}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="7000-7009")
    ap.add_argument("--envs", default="concurrent,contended,null")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out")
    o = ap.parse_args(argv)
    lo, hi = (int(v) for v in o.seeds.split("-"))
    jobs = [(e, s, o.grid) for e in o.envs.split(",") for s in range(lo, hi + 1)]
    with ProcessPoolExecutor(o.workers) as ex:
        rows = list(ex.map(run, jobs))
    runs = {}
    for e, s, r in rows:
        runs.setdefault(e, {})[str(s)] = r
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/138-distributed-compositional-integration.md",
                                           "experiment": "H3", "seeds": o.seeds, "grid": o.grid,
                                           "selected": SELECTED, "runs": runs}, indent=1), encoding="utf-8")
    print("done", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
