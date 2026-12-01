"""Developmental economics probe (demo-only, no live effects).

Phase 3 of the external review: do NOT rebalance the live run;
instead investigate whether the population earns its cost — on
TEMP stores, with identical seeds, against equally funded
alternatives. Four arms, same campaign schedule (cyber), 8 seeds:

  solo       — 1 founder, no division (could one cell do as well?)
  expand     — 1 founder + src capacity-width growth on
  fixed      — 8 founders, no division (does the population alone
               explain it, or the developmental trajectory?)
  develop    — 1 founder + demo self-division (current demo policy)

Questions answered per arm: equal-funded final MSE (deployed
routing + per-campaign, incl. insider), routed gain over solo,
charged vs metered spend, division costs, edge-delivery utility
(did recipients measurably improve from received messages?).
No thresholds, cooldowns, or selection heuristics are changed here.
"""
import json
import tempfile
from collections import Counter
from pathlib import Path

from brainos.kernel.authority import Authority
from brainos.ecology.forest import Forest
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store

import division as DIV
from cyber_env import CyberSeasons, REGIMES

SEEDS = tuple(range(500, 508))
CYCLES = 40
CAPACITY = 8_000_000


def _open(n_nets, seed, growth=False):
    d = tempfile.mkdtemp()
    store = Store(str(Path(d) / "econ.db"))
    auth = Authority(store)
    budgets = Budgets(store)
    bid = budgets.create("operator", {"flops": CAPACITY})
    forest = Forest(store, auth, budgets, bid, "operator", seed=seed,
                    n_nets=n_nets, hidden=6, arm="F-E",
                    edge_mode="learned", growth=growth,
                    seasons=CyberSeasons())
    return store, auth, budgets, bid, forest


def _eval(forest, seeds):
    """Held-probe MSE per campaign via the engine's own machinery."""
    per_campaign = {}
    for regime in CyberSeasons().schedule():
        _, probe = forest.seasons.train_block(regime, seeds[0], salt=99)
        for net in forest.nets:
            per_campaign.setdefault(regime, []).append(
                sum((net.predict(x) - t) ** 2 for x, t in probe)
                / max(1, len(probe)))
    return per_campaign


def _run_arm(arm, seed):
    store, auth, budgets, bid, forest = _open(
        1 if arm in ("solo", "expand", "develop") else 8, seed,
        growth=(arm == "expand"))
    ctrl = DIV.DivisionController() if arm == "develop" else None
    div_events = []
    deliveries = Counter()
    try:
        sched = CyberSeasons().schedule()
        for cyc in range(CYCLES):
            regime = sched[cyc % len(sched)]
            before = {e.id: e.sends for e in forest.edges.values()}
            forest.run_cycle(regime, seed + cyc)
            for eid, e in forest.edges.items():
                deliveries[eid] += e.sends - before.get(eid, 0)
            if ctrl is not None:
                comp = {}
                for r in sched:
                    _, probe = forest.seasons.train_block(
                        r, seed, salt=1)
                    for net in forest.nets:
                        comp.setdefault(net.id, {})[r] = sum(
                            (net.predict(x) - t) ** 2 for x, t in probe
                        ) / max(1, len(probe))
                rec = ctrl.maybe_divide(forest, comp)
                if rec:
                    div_events.append(rec)
        mse = _eval(forest, (seed,))
        deploy = forest.deploy_routed(
            [p for r in sched for p in
             forest.seasons.train_block(r, seed, salt=2)[1]])
        try:
            rec = store.get("budget", bid)
            charged = rec.get("spent", {}).get("flops", 0)
        except Exception:
            charged = None
        metered = sum(n.flops for n in forest.nets) + sum(
            e.flops for e in forest.edges.values())
        return {"arm": arm, "seed": seed, "final_nets": len(forest.nets),
                "deploy_mse": deploy,
                "per_campaign_mse": {r: sum(v) / len(v)
                                     for r, v in mse.items()},
                "insider_mse": (sum(mse["insider"]) / len(mse["insider"])
                                if mse.get("insider") else None),
                "charged": charged, "metered": metered,
                "measured": forest.measure_flops, "divisions": div_events,
                "edge_sends": dict(deliveries)}
    finally:
        store.close()


def main(outdir="results/cyber-economics"):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in SEEDS:
        for arm in ("solo", "expand", "fixed", "develop"):
            rows.append(_run_arm(arm, seed))
    (out / "report.json").write_text(json.dumps(
        {"question": "does the population earn its cost?",
         "arms": ["solo", "expand", "fixed", "develop"],
         "seeds": list(SEEDS), "cycles": CYCLES, "capacity": CAPACITY,
         "rows": rows}, indent=1))
    agg = {}
    for arm in ("solo", "expand", "fixed", "develop"):
        rs = [r for r in rows if r["arm"] == arm]
        agg[arm] = {
            "deploy_mse": sum(r["deploy_mse"] for r in rs) / len(rs),
            "insider_mse": sum(r["insider_mse"] or 0 for r in rs)
            / max(1, sum(1 for r in rs if r["insider_mse"])),
            "charged": sum((r["charged"] or 0) for r in rs) / len(rs),
            "metered": sum(r["metered"] for r in rs) / len(rs),
            "final_nets": sum(r["final_nets"] for r in rs) / len(rs),
            "edge_sends": sum(sum(r["edge_sends"].values())
                              for r in rs) / len(rs)}
    print(json.dumps(agg, indent=1))
    return agg


if __name__ == "__main__":
    main()
