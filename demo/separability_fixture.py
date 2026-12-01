"""Separability fixture (demo-only, isolated).

Research question: under what environmental and resource conditions
does functional differentiation beat a competent generalist?

Prediction (stated before running): prescribed specialists beat
the generalist only where requirements are separable AND capacity
is scarce; in homogeneous/entangled environments, or with ample
capacity, the generalist should match or win. If specialists never
win anywhere, this environment is not a positive control and no
differentiation claim may be built on it.

Environment: x = (xA=(x0,x1), xB=(x2,x3)); two requirements
(regimes A/B). Family parameter:
  homogeneous  y = f_shared(xA,xB) for both regimes
  partial      y = 0.5*f_shared + 0.5*f_own(x_own)
  separable    y = f_own(x_own) only
  entangled    y = f_AB(xA,xB) interactions for both regimes
Noise, scale, samples matched. Latent structure is evaluator-only.

Resource axis (independent): scarce (hidden=3, epochs=2) vs
ample (hidden=10, epochs=4). Arms: A solo generalist; S prescribed
specialists (2 cells, own-regime training — positive control /
reference, NOT a developmental claim); B population identical;
D asymmetric information (family masks); E asymmetric training
allocation (blank cells, index-assigned curricula as intervention).
"""
import hashlib
import json
import math
import random
import statistics
from pathlib import Path

from brainos.complement import differentiation_index
from brainos.nets import TinyNet

SEEDS = (500, 501, 502, 503)
CYCLES = 24
FAMILIES = ("homogeneous", "partial", "separable", "entangled")
RESOURCES = {"scarce": {"hidden": 3, "epochs": 2},
             "ample": {"hidden": 10, "epochs": 4}}


def _f_own(fam, x):
    return math.sin(2 * x[0]) + 0.5 * x[1] ** 2 if fam == "A" \
        else 0.7 * x[0] - 0.4 * x[1] ** 3


def _samples(family, regime, n, seed):
    eff = int(hashlib.sha256(
        ("sep:%s:%s:%s" % (family, regime, seed)).encode()
    ).hexdigest(), 16) % (2 ** 31)
    rng = random.Random(eff)
    out = []
    for _ in range(n):
        x = [rng.uniform(-1, 1) for _ in range(4)]
        xa, xb = x[:2], x[2:]
        shared = _f_own("A", xa) + _f_own("B", xb)
        own = _f_own(regime, xa if regime == "A" else xb)
        cross = 1.2 * xa[0] * xb[0] - 0.8 * xa[1] * xb[1]
        if family == "homogeneous":
            y = shared
        elif family == "partial":
            y = 0.5 * shared + 0.5 * own
        elif family == "separable":
            y = own
        else:  # entangled
            y = cross + 0.3 * shared
        out.append((x, y + rng.gauss(0, 0.05)))
    return out


def _masked(x, view):
    return [xi * v for xi, v in zip(x, view)]


def _eval(nets, family, seed, views=None):
    comp = {}
    for i, net in enumerate(nets):
        view = views[i] if views else None
        per = {}
        for regime in ("A", "B"):
            probe = _samples(family, regime, 72, (seed, "probe"))
            per[regime] = sum(
                (net.predict(_masked(x, view) if view else x) - t) ** 2
                for x, t in probe) / len(probe)
        comp[net.id] = per
    return comp


def _run(arm, family, resource, seed):
    cfg = RESOURCES[resource]
    n = 1 if arm == "A" else 2 if arm == "S" else 4
    nets = [TinyNet("c%d" % i, 4, cfg["hidden"], seed * 100 + i)
            for i in range(n)]
    views = ([[1, 1, 0, 0], [0, 0, 1, 1], [1, 1, 0, 0], [0, 0, 1, 1]]
             if arm == "D" else None)
    for cyc in range(CYCLES):
        for regime in ("A", "B"):
            data = _samples(family, regime, 120, (seed, cyc, regime))
            for i, net in enumerate(nets):
                if arm == "S" and regime != ("A" if i == 0 else "B"):
                    continue  # prescribed specialist reference
                if arm == "E" and regime != ("A" if i % 2 == 0 else "B"):
                    continue  # assigned training allocation
                view = views[i] if views else None
                d = [(_masked(x, view), t) for x, t in data] \
                    if view else data
                net.train(d, cfg["epochs"], 0.05)
    comp = _eval(nets, family, seed, views)
    combined = statistics.mean(min(per[r] for per in comp.values())
                               for r in ("A", "B"))
    return {"arm": arm, "family": family, "resource": resource,
            "seed": seed, "competence": comp,
            "differentiation": differentiation_index(comp),
            "combined_mse": combined,
            "flops": sum(net.flops for net in nets)}


def main(outdir="results/separability-fixture"):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for family in FAMILIES:
        for resource in RESOURCES:
            for seed in SEEDS:
                for arm in ("A", "S", "B", "D", "E"):
                    rows.append(_run(arm, family, resource, seed))
    (out / "report.json").write_text(json.dumps(
        {"question": "when does differentiation beat generalism?",
         "prediction": "specialists win only separable+scarce",
         "rows": rows}, indent=1))
    for family in FAMILIES:
        for resource in RESOURCES:
            line = []
            for arm in ("A", "S", "B", "D", "E"):
                rs = [r for r in rows if r["arm"] == arm
                      and r["family"] == family
                      and r["resource"] == resource]
                mse = statistics.mean(r["combined_mse"] for r in rs)
                sd = statistics.stdev([r["combined_mse"] for r in rs])
                d = statistics.mean(
                    r["differentiation"]["mean_D"] or 0 for r in rs)
                line.append("%s mse=%.3f±%.3f D=%.3f" % (arm, mse, sd, d))
            print("%-12s %-7s %s" % (family, resource, " | ".join(line)))
    return rows


if __name__ == "__main__":
    main()
