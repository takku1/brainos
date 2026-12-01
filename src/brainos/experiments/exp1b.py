"""Slice-1b evidence run: executes docs/current/06-prereg-1b.md.

Replicates C/F0 on new TRAIN seeds (21,22,23), then runs all six
arms with learned/fixed/no edges. Analysis on MEASURE seeds only.
QUAL 903/904 is never touched — this driver imports no qual seeds
and stops before qualification.
"""
import json
import math
import os
import tempfile

from brainos.kernel.authority import Authority
from brainos.ecology.forest import Forest
from brainos.kernel.resources import Budgets
from brainos.ecology.seasons import Seasons, SCHEDULE
from brainos.kernel.store import Store

TRAIN = (21, 22, 23)
MEASURE = (501, 502)
CAP = 12_000_000

ARMS = [
    ("C", dict(arm="C")),
    ("F0", dict(arm="F0")),
    ("C-E", dict(arm="C-E", edge_mode="learned")),
    ("F-E", dict(arm="F-E", edge_mode="learned")),
    ("F-R", dict(arm="F-R", edge_mode="fixed")),
    ("F-P", dict(arm="F-P", hidden=7)),
]


def pooled_measure(seasons):
    out = []
    for regime in SCHEDULE:
        for seed in MEASURE:
            out.extend(seasons.qual_set(regime, seed))
    return out


def solo_on(nets, data):
    return {n.id: sum((n.predict(x) - t) ** 2 for x, t in data) / len(data)
            for n in nets}


def run_arm(name, kw, tmp):
    store = Store(os.path.join(tmp, "forest1b-%s.db" % name))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": CAP})
    f = Forest(store, auth, bud, bid, "operator", seed=21, **kw)
    for regime in f.seasons.schedule():
        for seed in TRAIN:
            f.run_cycle(regime, seed)
    return f, store


def analyze(f):
    seasons = f.seasons
    data = pooled_measure(seasons)
    solo = solo_on(f.nets, data)
    routed = sum(min((n.predict(x)
                      + sum(e.w * e.message(f.by_id[e.source].predict(x))
                            for e in f._active_in(n.id)) - t) ** 2
                     for n in f.nets) for x, t in data) / len(data)
    # specialization: best net per regime
    split = {}
    for regime in SCHEDULE:
        reg = []
        for seed in MEASURE:
            reg.extend(seasons.qual_set(regime, seed))
        s = solo_on(f.nets, reg)
        split[regime] = min(s, key=s.get)
    # retention: regime-1 best now vs its block-4 best (traj recorded)
    # error correlation: mean off-diagonal Pearson of error vectors
    errs = {n.id: [(n.predict(x) - t) ** 2 for x, t in data]
            for n in f.nets}
    ids = list(errs)
    corrs = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = errs[ids[i]], errs[ids[j]]
            ma, mb = sum(a) / len(a), sum(b) / len(b)
            va = sum((v - ma) ** 2 for v in a)
            vb = sum((v - mb) ** 2 for v in b)
            if va and vb:
                corrs.append(sum((x - ma) * (y - mb) for x, y in zip(a, b))
                             / math.sqrt(va * vb))
    # concentration: Herfindahl over slot shares
    tot = sum(f.slot_counts.values()) or 1
    herf = sum((c / tot) ** 2 for c in f.slot_counts.values())
    # removal deltas per active edge on pooled measure
    removals = {}
    for e in f.edges.values():
        if e.state != "active":
            continue
        recv = f.by_id[e.target]
        full = f._eval_consult(recv, data)
        cut = f._eval_consult(recv, data, stripped=frozenset([e.id]))
        removals[e.id] = cut - full
    edges = [{"id": e.id, "state": e.state, "version": e.version,
              "flops": e.flops, "sends": e.sends,
              "evidence": e.evidence} for e in f.edges.values()]
    return {"solo": solo, "routed": routed, "best_per_regime": split,
            "mean_err_corr": sum(corrs) / max(1, len(corrs)),
            "herfindahl": herf, "removals": removals, "edges": edges,
            "slot_counts": dict(f.slot_counts),
            "flops_cells": sum(n.flops for n in f.nets),
            "flops_edges": sum(e.flops for e in f.edges.values())}


def main():
    tmp = tempfile.mkdtemp()
    out = {}
    for name, kw in ARMS:
        f, store = run_arm(name, kw, tmp)
        out[name] = analyze(f)
        out[name]["traj_retention"] = None
        store.close()
        print("%s routed=%.4f corr=%.3f herf=%.3f act_edges=%d flops=%d" % (
            name, out[name]["routed"], out[name]["mean_err_corr"],
            out[name]["herfindahl"],
            sum(1 for e in out[name]["edges"] if e["state"] == "active"),
            out[name]["flops_cells"] + out[name]["flops_edges"]),
            flush=True)
    os.makedirs("results/forest-1b", exist_ok=True)
    with open("results/forest-1b/report.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/forest-1b/report.json (QUAL NOT executed)",
          flush=True)


if __name__ == "__main__":
    main()
