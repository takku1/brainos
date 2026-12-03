"""Reproduce doc130's engineered, matched-trial-cap checks (stdlib only)."""
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from brainos.cognition.development import DevelopmentLoop
from brainos.ecology.organization import Organization
from brainos.ecology.nets import TinyNet


def selection(seed, select, null=False):
    rng = random.Random(seed)
    counts = {"samples": 0, "evaluations": 0}

    def data(key, tag, n):
        counts["samples"] += n
        return [([float(i % 2 * 2 - 1)], float(i % 2 * 2 - 1)) for i in range(n)]

    org = Organization(lambda i, n, h, s: TinyNet(i, n, h, s), data, 1)
    for i, key in enumerate("abc"):
        cid = org.add_cell(2, seed + i, [key])
        net = org.cells[cid]
        net.w1 = [[0.], [0.]]
        net.w2 = [0., 0.]
        net.b2 = (0., 0. if null else 9.5 + rng.random(), .2)[i]

    def evaluate(o, keys=None):
        counts["evaluations"] += 1
        ks = keys if keys is not None else sorted(o.resp)
        return sum((o.predict(k, x) - y) ** 2 for k in ks
                   for x, y in data(k, "held-out", 20)) / (20 * len(ks))

    loop = DevelopmentLoop(org, evaluate, select=select, max_trials=1, probe_n=20)
    before = evaluate(org)
    entry = loop.step(0)
    loss = evaluate(org)
    # Full physical accounting is unavailable: these are explicitly declared units.
    cost = org.flops + counts["samples"] + counts["evaluations"] + len(org.cells)
    return {"seed": seed, "selector": select, "null": null, "before": before,
            "loss": loss, "cost_proxy": cost, "recorded_flops": org.flops,
            "samples": counts["samples"], "evaluations": counts["evaluations"],
            "trials": sum(isinstance(t[2], bool) for t in entry["tried"]),
            "kept": entry["kept"]}


def retention(seed, dormant, recurring):
    rng = random.Random(seed)
    active = {"keys": ["a"]}
    counts = {"samples": 0, "evaluations": 0}

    def data(key, tag, n):
        counts["samples"] += n
        return [([0.], float(key == "b"))] * n

    org = Organization(lambda i, n, h, s: TinyNet(i, n, h, s), data, 1)
    for i, key in enumerate("ab"):
        cid = org.add_cell(2, seed + i, [key])
        org.cells[cid].w2 = [0., 0.]
        org.cells[cid].b2 = float(i)

    def evaluate(o, keys=None):
        counts["evaluations"] += 1
        keys = sorted(set(keys or o.resp).intersection(active["keys"]))
        if not keys:
            return .01
        return .01 + sum((o.predict(k, [0.]) - float(k == "b")) ** 2 for k in keys) / len(keys)

    # Restrict pressures to low-value for this lifecycle control, in both arms.
    loop = DevelopmentLoop(org, evaluate, enabled={"low-value"}, max_trials=1,
                           dormancy=dormant, reuse_value=2.,
                           dormancy_holding_cost=.1, reuse_horizon=4)
    loop.note_demand(["b"], 0)
    loop.note_demand(["b"], 2)
    total_cost, losses, events = 0., [], []
    maintenance = 1. + rng.random() * .1
    for window in range(3, 8):
        active["keys"] = ["b"] if recurring and window in (5, 7) else ["a"]
        loop.note_demand(active["keys"], window)
        # Freeze creation of further retirements after the initial comparison;
        # wake remains demand-driven and qualified with actual predictions.
        old_measure = loop.measure
        if window > 3:
            loop.measure = lambda _: []
        entry = loop.step(window)
        loop.measure = old_measure
        losses.append(evaluate(org))
        events.append(entry["kept"])
        total_cost += maintenance * len(org.cells)
        total_cost += .1 * sum(a["state"] == "dormant" for a in org.archive.values())
        total_cost += sum(isinstance(t[2], bool) for t in entry["tried"])
    total_cost += counts["samples"] + counts["evaluations"] + org.flops
    return {"seed": seed, "dormancy": dormant, "recurring": recurring,
            "loss": statistics.mean(losses), "cost_proxy": total_cost,
            "events": events, **counts}


def paired(rows, arm, baseline, metric):
    diffs = [a[metric] - b[metric] for a, b in zip(rows[arm], rows[baseline])]
    mean = statistics.mean(diffs)
    radius = 1.96 * statistics.stdev(diffs) / math.sqrt(len(diffs))
    return {"mean_delta": mean, "descriptive_normal_95": [mean - radius, mean + radius]}


def main():
    rows = {name: [] for name in ("fixed", "value", "null_fixed", "null_value",
                                 "retire", "dormant", "nonrecurring_retire",
                                 "nonrecurring_dormant")}
    for seed in range(18101, 18111):
        for null in (False, True):
            for select in ("fixed", "value"):
                rows[("null_" if null else "") + select].append(selection(seed, select, null))
        for recurring in (True, False):
            for dormant in (False, True):
                name = ("" if recurring else "nonrecurring_") + ("dormant" if dormant else "retire")
                rows[name].append(retention(seed, dormant, recurring))
    summary = {}
    for arm, base in (("value", "fixed"), ("null_value", "null_fixed"),
                      ("dormant", "retire"), ("nonrecurring_dormant", "nonrecurring_retire")):
        summary[arm + "_minus_" + base] = {
            metric: paired(rows, arm, base, metric) for metric in ("loss", "cost_proxy")}
    result = {"protocol": "docs/current/130-development-valuation.md", "seeds": list(range(18101, 18111)),
              "qualification": "engineered engineering controls; not scientific qualification",
              "cost_caveat": "proxy units; excludes Python overhead, archive bytes, and future training",
              "rows": rows, "summary": summary}
    path = ROOT / "results/dc128/development-valuation-v2.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise SystemExit("Refusing to overwrite retained experiment evidence")
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
