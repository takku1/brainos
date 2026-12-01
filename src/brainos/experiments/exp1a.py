"""Slice-1a evidence run: executes docs/current/04-prereg.md exactly.

Trains arms A/C/F0 on TRAIN seeds only, then qualifies once on the
sealed QUAL seeds. Amendment (measurement only, no decision impact):
trajectories are read on MEASURE seeds (501,502) after each block to
evaluate H1/H4/H5; promotion gates never see them. Writes
results/forest-1a/report.json.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from brainos.kernel.authority import Authority  # noqa: E402
from brainos.ecology.forest import Forest  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.ecology.seasons import Seasons, QUAL_SEEDS, SCHEDULE  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402

TRAIN = (11, 12, 13)
MEASURE = (501, 502)
CAP = 12_000_000


def solo_mse(nets, seasons, regime, seeds):
    out = {}
    for i, nt in enumerate(nets):
        se, n = 0.0, 0
        for seed in seeds:
            for x, t in seasons.qual_set(regime, seed):
                se += (nt.predict(x) - t) ** 2
                n += 1
        out["net%d" % i] = se / n
    return out


def run_population(arm, tmp):
    store = Store(os.path.join(tmp, "forest-%s.db" % arm))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": CAP})
    f = Forest(store, auth, bud, bid, "operator", arm=arm)
    traj = []
    for regime in f.seasons.schedule():
        for seed in TRAIN:
            f.run_cycle(regime, seed)
        traj.append({
            "after": regime,
            "stationary": solo_mse(f.nets, f.seasons, "stationary", MEASURE),
            "regime1": solo_mse(f.nets, f.seasons, "g1-season", MEASURE),
        })
    flops = sum(n.flops for n in f.nets)
    return f, traj, flops, store


def run_mono(tmp):
    store = Store(os.path.join(tmp, "forest-A.db"))
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": CAP})
    net = TinyNet("mono", 4, 48, 7)
    seasons = Seasons()
    traj = []
    for regime in seasons.schedule():
        for seed in TRAIN:
            train, probe = seasons.train_block(regime, seed)
            snap = net.snapshot()
            before = net.evaluate(probe)["mse"]
            cost = {"flops": 6 * len(train) * net.n_params()}
            hold = bud.hold(bid, "operator", cost)
            try:
                net.train(train, 6, 0.05)
            finally:
                bud.charge(hold, cost)
            if net.evaluate(probe)["mse"] >= before:
                net.restore(snap)
        traj.append({
            "after": regime,
            "stationary": solo_mse([net], seasons, "stationary", MEASURE),
        })
    return [net], traj, net.flops, store


def main():
    tmp = tempfile.mkdtemp()
    out = {}
    pops = {}
    nets_A, traj_A, flops_A, store_A = run_mono(tmp)
    pops["A"] = (nets_A, traj_A, flops_A, store_A)
    for arm in ("C", "F0"):
        f, traj, flops, store = run_population(arm, tmp)
        pops[arm] = (f.nets, traj, flops, store)
    seasons = Seasons()
    for arm, (nets, traj, flops, store) in pops.items():
        q = solo_mse(nets, seasons, "stationary", QUAL_SEEDS)
        qr = {}
        pooled = []
        for regime in SCHEDULE:
            for k, v in solo_mse(nets, seasons, regime,
                                QUAL_SEEDS).items():
                qr["%s:%s" % (regime, k)] = v
            for seed in QUAL_SEEDS:
                pooled.extend(seasons.qual_set(regime, seed))
        se = sum(min((n.predict(x) - t) ** 2 for n in nets)
                 for x, t in pooled)
        out[arm] = {"traj": traj, "flops": flops,
                    "qual_stationary_solo": q, "qual_all": qr,
                    "qual_routed": se / len(pooled)}
        store.close()
        print("%s flops=%d qual_stat_best=%.4f routed=%.4f" %
              (arm, flops, min(q.values()), out[arm]["qual_routed"]),
              flush=True)
    os.makedirs("results/forest-1a", exist_ok=True)
    with open("results/forest-1a/report.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/forest-1a/report.json", flush=True)


if __name__ == "__main__":
    main()
