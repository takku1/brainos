"""Aggregation for Track G. Reads metrics.json files only (saved artifacts), never re-derives numbers.

    python -m spiral_bench.analyze smoke | pilot | final
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from .plans import ROOT, in_dist

CHANCE = dict(A=1 / 16, B=1 / 8, C=1 / 10, C_adapt=1 / 10, D=0.1, Dp=0.1)


def load(phase: str):
    runs = []
    for p in sorted((ROOT / phase).rglob("metrics.json")):
        m = json.loads(p.read_text())
        m["_path"] = str(p.parent)
        runs.append(m)
    return runs


def boot_ci(x, n=10_000, seed=0):
    x = np.asarray(x, float)
    if len(x) < 2:
        return float(x.mean()), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), (n, len(x)))].mean(1)
    return float(x.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def in_dist_acc(m, split="val"):
    t = m["config"]["task"]
    accs = [v["acc"] for k, v in m[split].items() if in_dist(t, k)]
    return float(np.mean(accs))


def smoke():
    rows = []
    for m in load("phase3_smoke"):
        c = m["config"]
        acc = in_dist_acc(m)
        rows.append((c["task"], c["core"], acc, CHANCE[c["task"]], m["failed"], m["train_time_s"]))
    ok = True
    for task, core, acc, ch, failed, tt in sorted(rows):
        beat = acc > ch * 1.5 and not failed
        ok &= beat
        print(f"{task:8s} {core:11s} in-dist val acc {acc:.3f} (chance {ch:.3f}) {'OK' if beat else 'BELOW'}  {tt:5.0f}s")
    print("ALL ABOVE CHANCE" if ok else "SOME BELOW CHANCE")
    return rows


def pilot():
    best = {}
    table = defaultdict(dict)
    for m in load("phase4_pilot"):
        c = m["config"]
        key = (c["task"], c["core"])
        acc = in_dist_acc(m) if not m["failed"] else -1
        table[key][c["lr"]] = acc
        if key not in best or acc > best[key][1]:
            best[key] = (c["lr"], acc)
    for (task, core), (lr, acc) in sorted(best.items()):
        print(f"{task:5s} {core:11s} best lr {lr:g} (in-dist val {acc:.3f})  all: " +
              ", ".join(f"{k:g}:{v:.3f}" for k, v in sorted(table[(task, core)].items())))
    sel = {f"{t}|{c}": lr for (t, c), (lr, _) in best.items()}
    (ROOT / "phase4_pilot" / "selected_lr.json").write_text(json.dumps(sel, indent=1))
    return sel


def _name(m):
    return Path(m["_path"]).parts[-3]            # .../<task>/<name>/lr*/seed*


def diff_ci(a, b, n=10_000, seed=0):
    """Mean of a - b with a 95% bootstrap CI over seeds (unpaired; seeds index independent runs)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    d = a[rng.integers(0, len(a), (n, len(a)))].mean(1) - b[rng.integers(0, len(b), (n, len(b)))].mean(1)
    return float(a.mean() - b.mean()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def verdict(lo, hi):
    return "SUPPORTED" if lo > 0 else ("REFUTED" if hi < 0 else "INCONCLUSIVE")


def final():
    runs = [m for m in load("phase5_final") if m["config"].get("final")]
    by = defaultdict(list)
    for m in runs:
        by[(m["config"]["task"], _name(m))].append(m)
    S = dict(groups={}, hypotheses={}, failures=[])
    for (task, name), ms in sorted(by.items()):
        g = dict(task=task, name=name, n_seeds=len(ms), failed=sum(m["failed"] for m in ms),
                 core_params=ms[0]["core_params"], costs=ms[0]["costs"],
                 peak_train_mem_mb=float(np.mean([m["peak_train_mem_mb"] or 0 for m in ms])),
                 train_time_s=float(np.mean([m["train_time_s"] for m in ms])),
                 grad_norm_p95=[m["grad_norm"]["p95"] for m in ms], grad_norm_max=[m["grad_norm"]["max"] for m in ms],
                 test={}, val_in_dist=[in_dist_acc(m) for m in ms])
        for cond in ms[0]["test"]:
            accs = [m["test"][cond]["acc"] for m in ms]
            g["test"][cond] = dict(zip(("mean", "lo", "hi"), boot_ci(accs)), seeds=accs,
                                   mean_steps=float(np.mean([m["test"][cond]["mean_steps"] for m in ms])))
        if "interventions" in ms[0]:
            g["interventions"] = {iv: {cond: boot_ci([m["interventions"][iv][cond]["acc"] for m in ms])
                                       for cond in ms[0]["interventions"][iv]} for iv in ms[0]["interventions"]}
        S["groups"][f"{task}|{name}"] = g
        S["failures"] += [m["_path"] for m in ms if m["failed"]]
    G = S["groups"]

    def accs(task, name, cond):
        return G[f"{task}|{name}"]["test"][cond]["seeds"]

    def pooled(task, name, conds):
        return list(np.mean([accs(task, name, c) for c in conds], 0))

    H = S["hypotheses"]
    # H2: learned rotation vs matched non-rotational controls (C primary; A, B secondary via no-rotation is C-only)
    for ctrl in ("abl_no_rotation", "abl_fixed_rotation"):
        for cond in ("k1-8", "k9-16", "k17-32"):
            d = diff_ci(accs("C", "spiral", cond), accs("C", ctrl, cond))
            H.setdefault("H2", {})[f"spiral - {ctrl} @ {cond}"] = dict(zip(("diff", "lo", "hi"), d), verdict=verdict(*d[1:]))
    # strong baseline per task: best of gru/lstm/ortho by in-distribution VALIDATION accuracy
    strong = {}
    for task in ("A", "B", "C", "Dp"):
        strong[task] = max(("gru", "lstm", "ortho"), key=lambda c: np.mean(G[f"{task}|{c}"]["val_in_dist"]))
    S["strong_baseline"] = strong
    # H5: extrapolation vs strong baseline
    for task, conds in (("A", [c for c in G["A|spiral"]["test"] if c.endswith("_l60")]), ("C", ["k17-32"]), ("C", ["k9-16"])):
        for variant in ("spiral", "spiral_inj"):
            d = diff_ci(pooled(task, variant, conds), pooled(task, strong[task], conds))
            H.setdefault("H5", {})[f"{task}: {variant} - {strong[task]} @ {'+'.join(conds) if len(conds) < 3 else 'delay60'}"] = \
                dict(zip(("diff", "lo", "hi"), d), verdict=verdict(*d[1:]))
    # in-distribution / overall comparison (context for H2-H5)
    for task in ("A", "B", "C", "Dp"):
        conds = list(G[f"{task}|spiral"]["test"])
        for variant in ("spiral", "spiral_inj"):
            d = diff_ci(pooled(task, variant, conds), pooled(task, strong[task], conds))
            H.setdefault("overall", {})[f"{task}: {variant} - {strong[task]} (all conditions)"] = \
                dict(zip(("diff", "lo", "hi"), d), verdict=verdict(*d[1:]))
    # H3: Pareto on C_adapt: accuracy (mean over the three depth bands) vs mean executed steps
    pareto = {}
    for core in ("spiral", "gru"):
        pts = []
        for name, g in G.items():
            if name.startswith(f"C_adapt|{core}_tau"):
                tau = float(name.split("tau")[1])
                ms = by[("C_adapt", name.split("|")[1])]
                acc = [np.mean([m["test"][c]["acc"] for c in ("k1-8", "k9-16", "k17-32")]) for m in ms]
                steps = [np.mean([m["test"][c]["mean_steps"] for c in ("k1-8", "k9-16", "k17-32")]) for m in ms]
                pts.append(dict(tau=tau, acc=boot_ci(acc), steps=float(np.mean(steps)), acc_seeds=acc, steps_seeds=steps))
        pareto[core] = sorted(pts, key=lambda p: p["steps"])
    S["pareto"] = pareto
    lo_s = max(min(p["steps"] for p in pareto[c]) for c in pareto)
    hi_s = min(max(p["steps"] for p in pareto[c]) for c in pareto)
    if hi_s > lo_s:
        grid = np.linspace(lo_s, hi_s, 50)
        auc = {c: [] for c in pareto}
        for c in pareto:   # per-seed curves (seed i of every tau), area over the shared step range
            for i in range(len(pareto[c][0]["acc_seeds"])):
                xs = [p["steps_seeds"][i] for p in pareto[c]]; ys = [p["acc_seeds"][i] for p in pareto[c]]
                o = np.argsort(xs)
                auc[c].append(float(np.trapezoid(np.interp(grid, np.array(xs)[o], np.array(ys)[o]), grid) / (hi_s - lo_s)))
        d = diff_ci(auc["spiral"], auc["gru"])
        H["H3"] = dict(diff=d[0], lo=d[1], hi=d[2], verdict=verdict(*d[1:]), step_range=[lo_s, hi_s])
    else:
        H["H3"] = dict(verdict="INCONCLUSIVE", reason="no overlapping step range between the two Pareto sets")
    # H4: executed steps rise with k (Spearman, per seed, spiral adaptive runs with tau > 0)
    from scipy.stats import spearmanr
    h4 = {}
    for name in [n for n in G if n.startswith("C_adapt|spiral_tau") and float(n.split("tau")[1]) > 0]:
        rs = []
        for m in by[("C_adapt", name.split("|")[1])]:
            rows = _per_example(m["_path"])
            ks = [int(r["k"]) for r in rows if r["split"] == "test"]
            st = [int(r["steps"]) for r in rows if r["split"] == "test"]
            rs.append(float(spearmanr(ks, st).statistic) if len(set(st)) > 1 else 0.0)
        h4[name] = dict(zip(("mean", "lo", "hi"), boot_ci(rs)), seeds=rs)
    H["H4_steps_vs_depth"] = h4
    # H4b: rho causally used (C fixed depth): accuracy drop under rho interventions
    iv = G["C|spiral"].get("interventions", {})
    full = {c: G["C|spiral"]["test"][c]["mean"] for c in G["C|spiral"]["test"]}
    H["H4b_rho_interventions"] = {k: {c: dict(acc=v[c][0], drop=full[c] - v[c][0], ci=[v[c][1], v[c][2]]) for c in v}
                                  for k, v in iv.items()}
    (ROOT / "phase5_final" / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    print(json.dumps(H, indent=1, default=float)[:6000])
    return S


def _per_example(path):
    import csv
    import gzip
    with gzip.open(Path(path) / "per_example.csv.gz", "rt") as fh:
        return list(csv.DictReader(fh))


if __name__ == "__main__":
    {"smoke": smoke, "pilot": pilot, "final": final}[sys.argv[1]]()
