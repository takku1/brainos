"""Slice 1B-C evidence run: executes docs/current/11-prereg-1bc.md.

Two tracks: (A) control environments with analytic solo/joint bounds,
(B) developmental-asymmetry conditions B1-B6 on base Seasons. Groups
are exposure schedules only; no permanent specialist identities.
Analysis on MEASURE seeds (501, 502) for Seasons, qual pools for
controls. QUAL 903/904 is never touched.
"""
import json
import os
import statistics

from brainos.kernel.authority import Authority
from brainos.ecology.complement import complementarity_index  # noqa: F401 (re-export)
from brainos.ecology.controls import ENVS, mask_data
from brainos.ecology.forest import Forest
from brainos.kernel.resources import Budgets
from brainos.ecology.seasons import MEASURE_SEEDS, SCHEDULE, Seasons
from brainos.kernel.store import Store

CAP = 12_000_000
REPLICATES = (21, 77, 133, 7)
CYCLES = 12
N_NETS = 6
GROUPS = {"A": ["n0", "n1"], "B": ["n2", "n3"], "J": ["n4", "n5"]}
MASKS = {"A": (0, 1), "B": (2, 3), "J": (0, 1, 2, 3)}


def open_forest(tmp, tag, init_seed, arm="F0", edge_mode="none",
                seasons=None, hidden=6, cap=CAP):
    store = Store(os.path.join(tmp, "forest1bc-%s-%d.db" % (tag,
                                                            init_seed)))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": cap})
    f = Forest(store, auth, bud, bid, "operator", seed=init_seed,
               n_nets=N_NETS, hidden=hidden, arm=arm,
               edge_mode=edge_mode, seasons=seasons)
    return f, store


def analyze(f, store, qual, label):
    # Shared core (oracle WITH active consult, metered) comes from
    # emergence() so the definition cannot drift from 1B-R.
    m = f.emergence(qual)
    removals = {}
    for e in f.edges.values():
        if e.state != "active":
            continue
        full = f._eval_consult(f.by_id[e.target], qual)
        cut = f._eval_consult(f.by_id[e.target], qual,
                              stripped=frozenset([e.id]))
        removals[e.id] = cut - full
    tot = sum(f.slot_counts.values()) or 1
    herf = sum((c / tot) ** 2 for c in f.slot_counts.values())
    train_spent = store.get("budget", f.budget_id)["spent"]["flops"]
    measure_spent = store.get("budget", f.measure_bid)["spent"]["flops"]
    return {"label": label, "solo": m["per_net_mse"],
            "best_solo": m["best_solo"],
            "deploy_global": m["deploy_global"],
            "oracle_bound": m["oracle_bound"],
            "complementarity": m["complementarity"],
            "mean_signed_corr": m["mean_signed_corr"],
            "mean_sq_corr": m["mean_sq_corr"],
            "herfindahl": herf, "removals": removals,
            "active": m["active_edges"],
            "dormant": sum(1 for e in f.edges.values()
                           if e.state == "dormant"),
            "spent_train": train_spent, "spent_measure": measure_spent}


def run_controls(tmp):
    """Track A: each control env, F0 vs F-E, identical histories."""
    out = {}
    for env_name, cls in ENVS.items():
        for arm, edge_mode in (("F0", "none"), ("F-E", "learned")):
            key = "%s/%s" % (env_name, arm)
            out[key] = {}
            for init_seed in REPLICATES:
                env = cls()
                f, store = open_forest(tmp, "ctl-%s" % key, init_seed,
                                       arm=arm, edge_mode=edge_mode,
                                       seasons=env)
                for c in range(CYCLES):
                    f.run_cycle("main", 1000 + c)
                qual = env.qual_set(MEASURE_SEEDS[0])
                qual = qual + env.qual_set(MEASURE_SEEDS[1])
                out[key][str(init_seed)] = analyze(f, store, qual, key)
                store.close()
                print("%s/%d deploy=%.4f oracle=%.4f compidx=%.3f "
                      "corr=%.2f act=%d train=%d" % (
                          key, init_seed, out[key][str(init_seed)][
                              "deploy_global"],
                          out[key][str(init_seed)]["oracle_bound"],
                          out[key][str(init_seed)]["complementarity"],
                          out[key][str(init_seed)]["mean_signed_corr"],
                          out[key][str(init_seed)]["active"],
                          out[key][str(init_seed)]["spent_train"]),
                      flush=True)
    return out


def block_for(f, seasons, regime, seed, salt, keep=None):
    train, probe = seasons.train_block(regime, seed, salt=salt)
    if keep is not None and keep != (0, 1, 2, 3):
        train, probe = mask_data(train, keep), mask_data(probe, keep)
    return train, probe


def run_asymmetry(tmp):
    """Track B: B1-B6 on base Seasons, F0 arm, groups are schedules."""
    out = {}
    conds = {}
    for label in ("B1", "B2", "B3", "B4", "B5", "B6"):
        conds[label] = {}
        for init_seed in REPLICATES:
            seasons = Seasons()
            kw = {}
            if label == "B6":
                kw["hidden"] = [3, 3, 6, 6, 9, 9]
            f, store = open_forest(tmp, "asym-%s" % label, init_seed,
                                   seasons=seasons, **kw)
            seed_ledger = []
            for c in range(CYCLES):
                regime = seasons.schedule()[c % len(seasons.schedule())]
                if label == "B1":
                    train, probe = block_for(f, seasons, regime, 2000 + c,
                                             c)
                    f.run_custom_cycle(train, probe, regime=regime,
                                       trainees=[n.id for n in f.nets])
                elif label == "B2":
                    for i, net in enumerate(f.nets):
                        s = 2000 + c * 100 + i
                        seed_ledger.append(s)
                        train, probe = block_for(f, seasons, regime, s,
                                                 c)
                        f.run_custom_cycle(train, probe, regime=regime,
                                           trainees=[net.id])
                elif label in ("B3", "B4"):
                    for g, nids in GROUPS.items():
                        keep = MASKS[g]
                        if label == "B4" and c >= CYCLES // 2:
                            keep = (0, 1, 2, 3)  # exposure equalized
                        train, probe = block_for(f, seasons, regime,
                                                 2000 + c, c, keep)
                        f.run_custom_cycle(train, probe,
                                           regime="%s:%s" % (regime, g),
                                           trainees=nids)
                elif label == "B5":
                    for gi, (g, nids) in enumerate(GROUPS.items()):
                        # blocked (A) vs interleaved (B) vs joint (J)
                        r = {"A": seasons.schedule()[(c // 3) % 6],
                             "B": seasons.schedule()[(c + gi) % 6],
                             "J": regime}[g]
                        train, probe = block_for(f, seasons, r, 2000 + c,
                                                 c)
                        f.run_custom_cycle(train, probe,
                                           regime="%s:%s" % (r, g),
                                           trainees=nids)
                else:  # B6 identical histories, heterogeneous capacity
                    train, probe = block_for(f, seasons, regime, 2000 + c,
                                             c)
                    f.run_custom_cycle(train, probe, regime=regime,
                                       trainees=[n.id for n in f.nets])
            qual = []
            for seed in MEASURE_SEEDS:
                for r in SCHEDULE:
                    qual.extend(seasons.qual_set(r, seed))
            a = analyze(f, store, qual, label)
            a["seed_ledger"] = seed_ledger
            conds[label][str(init_seed)] = a
            store.close()
            print("%s/%d deploy=%.4f oracle=%.4f compidx=%.3f "
                  "corr=%.2f train=%d" % (
                      label, init_seed, a["deploy_global"],
                      a["oracle_bound"], a["complementarity"],
                      a["mean_signed_corr"], a["spent_train"]), flush=True)
    out.update(conds)
    return out


def main():
    import tempfile
    tmp = tempfile.mkdtemp()
    out = {"controls": run_controls(tmp), "asymmetry": run_asymmetry(tmp)}
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    outdir = os.path.join(root, "results", "forest-1bc")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "report.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/forest-1bc/report.json (QUAL NOT executed)",
          flush=True)


if __name__ == "__main__":
    main()
