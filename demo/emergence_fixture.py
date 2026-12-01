"""Cyber-1a emergence fixture (doc 73, prereg doc 74).

Question: starting from ONE generalist cell and never told how
security is organized, does the organism divide its
responsibilities along the environment's latent mechanisms, and
does that organization pay versus competent alternatives?

Developmental arm (DEV): one cell owns all ten techniques. Every
CHECK_EVERY cycles each cell with >= 2 techniques measures
lookahead transfer between them (core
complement.lookahead_affinity); sustained pressure triggers a
budget-matched split trial along its weakest transfer (doc 67
partition); the split is kept only if the children beat the
continued parent on held-out validation. Children may split again
(recursive fission) up to MAX_CELLS. Every pressure, trial and
split parameter is doc 67's frozen value (imported, not retuned).

Fixed organizations (assigned at birth, never change):
  MONO     one cell, hidden 8 (same per-cell size as DEV)
  MONO-L   one cell, hidden 40 (parameter-matched to 5 cells)
  HUMAN    5 cells from a common human domain map
  RANDOM   5 cells, random assignment with LATENT's group sizes
  LATENT   5 cells by true dominant mechanism (oracle reference)
Routing at scoring is by responsibility (the alert's technique),
never oracle-min. LATENT and HUMAN maps are evaluator-side only.
"""
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brainos.ecology.complement import (  # noqa: E402
    adjusted_mutual_info, lookahead_affinity)
from brainos.ecology.nets import TinyNet  # noqa: E402
from cyber1_env import HUMAN, LATENT, N_IN, TECHNIQUES, samples  # noqa: E402
from fission_fixture import (CHECK_EVERY, EWMA, K_SUSTAIN,  # noqa: E402
                             LR, MARGIN, THRESH, TRIAL_CYCLES,
                             WARMUP, Ledger, partition)

ENG_SEEDS = (790, 791)              # engineering smoke only
EVAL_SEEDS = tuple(range(800, 808))  # prereg doc 74
TECHS = tuple(sorted(TECHNIQUES))
CYCLES = 36
HIDDEN = 8
HIDDEN_L = 40
EPOCHS = 2
BATCH = 80
VAL = 60
PROBE = 120
MAX_CELLS = 8
ARMS = ("MONO", "MONO-L", "HUMAN", "RANDOM", "LATENT", "DEV")


def _batch(t, seed, cyc, tag="train", n=BATCH):
    return samples(t, n, seed, cyc, tag)


def _groups_from(mapping):
    g = {}
    for t in TECHS:
        g.setdefault(mapping[t], []).append(t)
    return [tuple(v) for _, v in sorted(g.items())]


def _random_groups(seed):
    sizes = sorted((len(g) for g in _groups_from(LATENT)), reverse=True)
    ts = list(TECHS)
    random.Random(seed * 7919).shuffle(ts)
    out, i = [], 0
    for s in sizes:
        out.append(tuple(sorted(ts[i:i + s])))
        i += s
    return out


def _new_cell(cid, techs, seed, hidden=HIDDEN, net=None):
    if net is None:
        net = TinyNet(cid, N_IN, hidden, seed)
    return {"id": cid, "net": net, "techs": tuple(techs),
            "pressure": None, "above": 0, "busy_until": -1}


def _clone(net, new_id):
    c = TinyNet(new_id, net.n_in, net.n_hidden, 0, net.mask_l1)
    c.restore(net.snapshot())
    return c


def _mse(net, data):
    return net.evaluate(data)["mse"]


def _trial(cell, groups, seed, cyc, ledger, log):
    """Budget-matched: continued parent trains on all its techniques
    while children train on their groups, over the same batches."""
    net = cell["net"]
    cont = _clone(net, net.id + ".c")
    kids = {g: _clone(net, net.id + "." + str(i))
            for i, g in enumerate(groups)}
    end = min(CYCLES, cyc + TRIAL_CYCLES)
    for c in range(cyc, end):
        for t in cell["techs"]:
            d = _batch(t, seed, c)
            ledger.run(cont, cont.train, d, EPOCHS, LR)
            for g, k in kids.items():
                if t in g:
                    ledger.run(k, k.train, d, EPOCHS, LR)
    val = {t: _batch(t, seed, end, "trialval", VAL) for t in cell["techs"]}
    cm = statistics.mean(_mse(cont, val[t]) for t in cell["techs"])
    km = statistics.mean(_mse(next(k for g, k in kids.items() if t in g),
                              val[t]) for t in cell["techs"])
    ok = km < cm * (1.0 - MARGIN)
    log.append({"cycle": cyc, "cell": cell["id"],
                "groups": [list(g) for g in groups],
                "continue_mse": cm, "children_mse": km, "accepted": ok})
    if ok:
        return [_new_cell(k.id, g, 0, net=k) | {"busy_until": end - 1}
                for g, k in kids.items()]
    cell = dict(cell, net=cont, busy_until=end - 1)
    return [cell]


def run(arm, seed):
    ledger = Ledger()
    if arm in ("MONO", "MONO-L", "DEV"):
        groups = [TECHS]
    elif arm == "HUMAN":
        groups = _groups_from(HUMAN)
    elif arm == "LATENT":
        groups = _groups_from(LATENT)
    else:
        groups = _random_groups(seed)
    hidden = HIDDEN_L if arm == "MONO-L" else HIDDEN
    cells = [_new_cell("c%d" % i, g, seed * 100 + i, hidden)
             for i, g in enumerate(groups)]
    trials, pressure_log = [], []
    for cyc in range(CYCLES):
        if (arm == "DEV" and cyc >= WARMUP
                and (cyc - WARMUP) % CHECK_EVERY == 0):
            nxt = []
            for cell in cells:
                if (len(cell["techs"]) < 2 or cell["busy_until"] >= cyc
                        or len(cells) + len(nxt) >= MAX_CELLS + 1):
                    nxt.append(cell)
                    continue
                net = cell["net"]
                val = {t: _batch(t, seed, cyc, "val", VAL)
                       for t in cell["techs"]}
                aff = ledger.run(net, lookahead_affinity, net, val, LR)
                mt = aff["min_transfer"]
                raw = 1.0 - (mt if mt is not None else 1.0)
                cell["pressure"] = raw if cell["pressure"] is None else (
                    EWMA * raw + (1 - EWMA) * cell["pressure"])
                cell["above"] = (cell["above"] + 1
                                 if cell["pressure"] > THRESH else 0)
                pressure_log.append({"cycle": cyc, "cell": cell["id"],
                                     "n": len(cell["techs"]),
                                     "min_transfer": mt,
                                     "pressure": cell["pressure"]})
                room = MAX_CELLS - (len(cells) - 1 + len(nxt))
                if cell["above"] >= K_SUSTAIN and room >= 1:
                    g = partition(aff["transfer"], list(cell["techs"]))
                    nxt.extend(_trial(cell, g, seed, cyc, ledger, trials))
                else:
                    nxt.append(cell)
            cells = nxt
        for cell in cells:
            if cell["busy_until"] >= cyc:
                continue
            net = cell["net"]
            for t in cell["techs"]:
                ledger.run(net, net.train, _batch(t, seed, cyc), EPOCHS, LR)
    owner = {t: i for i, c in enumerate(cells) for t in c["techs"]}
    probe = {t: _mse(cells[owner[t]]["net"],
                     samples(t, PROBE, seed, "probe")) for t in TECHS}
    return {"arm": arm, "seed": seed, "probe_mse": probe,
            "combined_mse": statistics.mean(probe.values()),
            "flops": ledger.flops, "n_cells": len(cells),
            "partition": {t: owner[t] for t in TECHS},
            "ami_latent": adjusted_mutual_info(owner, LATENT),
            "ami_human": adjusted_mutual_info(owner, HUMAN),
            "trials": trials, "pressure": pressure_log}


def summarize(rows, seeds):
    print("%-7s %8s %7s %6s %7s %7s" % ("arm", "mse", "Mflops", "cells",
                                         "AMI-L", "AMI-H"))
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        print("%-7s %8.4f %7.2f %6.1f %7.3f %7.3f" % (
            arm, statistics.mean(r["combined_mse"] for r in rs),
            statistics.mean(r["flops"] for r in rs) / 1e6,
            statistics.mean(r["n_cells"] for r in rs),
            statistics.mean(r["ami_latent"] for r in rs),
            statistics.mean(r["ami_human"] for r in rs)))
    by = {(r["arm"], r["seed"]): r for r in rows}

    def wins(a, b):
        return sum(by[(a, s)]["combined_mse"] < by[(b, s)]["combined_mse"]
                   for s in seeds)
    for a, b in (("LATENT", "MONO"), ("DEV", "MONO"), ("DEV", "HUMAN"),
                 ("DEV", "RANDOM"), ("DEV", "MONO-L"), ("LATENT", "MONO-L")):
        print("%s < %s on %d/%d seeds" % (a, b, wins(a, b), len(seeds)))
    dev_r = sum(by[("DEV", s)]["ami_latent"] > by[("RANDOM", s)]["ami_latent"]
                for s in seeds)
    print("DEV AMI-latent > RANDOM AMI-latent on %d/%d seeds" % (
        dev_r, len(seeds)))


def main(outdir="results/emergence-fixture", seeds=EVAL_SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [run(arm, s) for s in seeds for arm in ARMS]
    (out / "report.json").write_text(json.dumps(
        {"prereg": "docs/current/74-prereg-cyber1a-emergence.md",
         "seeds": list(seeds), "rows": rows}, indent=1, default=str))
    summarize(rows, seeds)
    for s in seeds:
        d = next(r for r in rows if r["arm"] == "DEV" and r["seed"] == s)
        groups = {}
        for t, c in d["partition"].items():
            groups.setdefault(c, []).append(t)
        print("DEV %d: %s" % (s, " | ".join(
            ",".join(g) for g in groups.values())))
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "smoke":
        main("results/emergence-fixture-smoke", ENG_SEEDS)
    else:
        main()
