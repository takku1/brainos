"""Slice 1B-R evidence run: executes docs/current/08-prereg-1br.md.

Repaired protocol: label-blind deploy routing + labeled oracle bound,
complete training/measurement accounting, margin promotion gate,
fresh-observation recurrences. Analysis on MEASURE seeds only.
QUAL 903/904 is never touched: this driver imports no QUAL seeds and
stops before qualification.
"""
import json
import math
import os
import tempfile

from brainos.kernel.authority import Authority
from brainos.ecology.complement import complementarity_index, error_report, pearson
from brainos.ecology.forest import Forest
from brainos.kernel.resources import Budgets
from brainos.ecology.seasons import Seasons, MEASURE_SEEDS, SCHEDULE
from brainos.kernel.store import Store

TRAIN = (21, 22, 23)
MEASURE = tuple(MEASURE_SEEDS)
CAP = 12_000_000
REPLICATES = (21, 77)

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


def regime_measure(seasons):
    out = {}
    for regime in SCHEDULE:
        reg = []
        for seed in MEASURE:
            reg.extend(seasons.qual_set(regime, seed))
        out[regime] = reg
    return out


def run_arm(name, kw, init_seed, tmp):
    store = Store(os.path.join(tmp, "forest1br-%s-%d.db" % (name,
                                                             init_seed)))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": CAP})
    f = Forest(store, auth, bud, bid, "operator", seed=init_seed, **kw)
    for regime in f.seasons.schedule():
        for seed in TRAIN:
            f.run_cycle(regime, seed)
    return f, store


def spent_of(store, bid):
    rec = store.get("budget", bid)
    return dict(rec.get("spent", {}))


def analyze(f, store):
    seasons = f.seasons
    data = pooled_measure(seasons)
    by_regime = regime_measure(seasons)
    solo = {n.id: sum((n.predict(x) - t) ** 2 for x, t in data) / len(data)
            for n in f.nets}
    best_solo = min(solo.values())
    # Label-blind deployable routing (validation evidence only).
    deploy_global = f.deploy_routed(data)
    contextual = {}
    for regime, reg in by_regime.items():
        contextual[regime] = f.deploy_routed(reg, regime)
    deploy_context = (sum(sum(
        (f.by_id[f.deploy_choice(r)].predict(x)
         + sum(e.w * e.message(f.by_id[e.source].predict(x))
               for e in f._active_in(f.deploy_choice(r))) - t) ** 2
        for x, t in reg) for r, reg in by_regime.items())
        / max(1, sum(len(v) for v in by_regime.values())))
    # Oracle upper bound (uses targets): diagnostic, not performance.
    oracle = sum(min((n.predict(x)
                      + sum(e.w * e.message(f.by_id[e.source].predict(x))
                            for e in f._active_in(n.id)) - t) ** 2
                     for n in f.nets) for x, t in data) / len(data)
    # Error structure: signed residuals vs squared errors.
    signed = {n.id: [n.predict(x) - t for x, t in data] for n in f.nets}
    # (consult residuals mirror emergence; solo residuals isolate nets)
    rep = error_report(signed)
    sq = {k: [v * v for v in vs] for k, vs in signed.items()}
    ids = list(sq)
    sq_pairs = [pearson(sq[a], sq[b])
                for i, a in enumerate(ids) for b in ids[i + 1:]]
    # Removal deltas per active edge on pooled measure (metered).
    removals = {}
    stale_deltas = {}
    for e in f.edges.values():
        if e.state != "active":
            continue
        recv = f.by_id[e.target]
        full = f._eval_consult(recv, data)
        cut = f._eval_consult(recv, data, stripped=frozenset([e.id]))
        removals[e.id] = cut - full
        ev = e.evidence or {}
        if ev.get("stale") is not None:
            stale_deltas[e.id] = ev["stale"] - ev["true"]
    tot = sum(f.slot_counts.values()) or 1
    herf = sum((c / tot) ** 2 for c in f.slot_counts.values())
    train_spent = spent_of(store, f.budget_id).get("flops", 0)
    measure_spent = spent_of(store, f.measure_bid).get("flops", 0)
    edges = [{"id": e.id, "state": e.state, "version": e.version,
              "flops": e.flops, "sends": e.sends,
              "evidence": e.evidence} for e in f.edges.values()]
    return {"solo": solo, "best_solo": best_solo,
            "deploy_global": deploy_global,
            "deploy_contextual": deploy_context,
            "deploy_per_regime": contextual,
            "oracle_bound": oracle,
            "complementarity": complementarity_index(best_solo,
                                                     deploy_global,
                                                     oracle),
            "mean_signed_corr": rep["mean_signed_corr"],
            "mean_sq_corr": sum(sq_pairs) / max(1, len(sq_pairs)),
            "herfindahl": herf, "removals": removals,
            "stale_deltas": stale_deltas, "edges": edges,
            "slot_counts": dict(f.slot_counts),
            "flops_cells": sum(n.flops for n in f.nets),
            "flops_edges": sum(e.flops for e in f.edges.values()),
            "spent_train": train_spent, "spent_measure": measure_spent,
            "best_probe_net": f.deploy_choice(),
            "mean_gain_per_flop": {
                nid: f.gains.expected(nid) for nid in f.gains.samples}}


def main():
    tmp = tempfile.mkdtemp()
    out = {}
    for name, kw in ARMS:
        reps = {}
        for init_seed in REPLICATES:
            f, store = run_arm(name, kw, init_seed, tmp)
            reps[str(init_seed)] = analyze(f, store)
            store.close()
            print("%s/%d deploy=%.4f ctx=%.4f oracle=%.4f "
                  "compidx=%.3f act_edges=%d train=%d meas=%d" % (
                      name, init_seed, reps[str(init_seed)]["deploy_global"],
                      reps[str(init_seed)]["deploy_contextual"],
                      reps[str(init_seed)]["oracle_bound"],
                      reps[str(init_seed)]["complementarity"],
                      sum(1 for e in reps[str(init_seed)]["edges"]
                          if e["state"] == "active"),
                      reps[str(init_seed)]["spent_train"],
                      reps[str(init_seed)]["spent_measure"]),
                  flush=True)
        # paired differences per replicate vs F0 deploy_global
        out[name] = reps
    f0 = out["F0"]
    for name in out:
        if name == "F0":
            continue
        diffs = [out[name][r]["deploy_global"] - f0[r]["deploy_global"]
                 for r in out[name]]
        out[name]["paired_vs_F0_deploy"] = {
            "diffs": diffs, "mean": sum(diffs) / len(diffs)}
    here = os.path.abspath(__file__)  # .../src/brainos/exp1br.py
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    outdir = os.path.join(root, "results", "forest-1br")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "report.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/forest-1br/report.json (QUAL NOT executed)",
          flush=True)


if __name__ == "__main__":
    main()
