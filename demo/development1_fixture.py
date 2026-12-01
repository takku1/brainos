"""Development-1 (prereg doc 83): does the general developmental loop
organize usefully, and does measured pressure matter?

World: Cyber-1a (demo/cyber1_env.py). Every arm shares the same data
streams, held-out evaluation probe, training schedule, trial gate,
margins (growth 5%, consolidation -2%), trial length (4 cycles) and
population cap (8). Arms differ only in how changes are PROPOSED:

  MONO          one cell, never changes
  LATENT        five cells by true dominant mechanism (oracle reference)
  FISSION       DevelopmentLoop restricted to the interference pressure
  LOOP          DevelopmentLoop with every pressure and the full catalogue
  RANDOM-OP     each window one random operation (bud/split/absorb/merge/
                retire/grow) on a random valid target, through the SAME
                trial gate (keep only if it pays on affected keys)

Evaluation seeds 860-867 (fresh). Engineering smoke: 850-851.
"""
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brainos.cognition.development import DevelopmentLoop  # noqa: E402
from brainos.ecology.complement import adjusted_mutual_info  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.organization import Organization  # noqa: E402
from cyber1_env import HUMAN, LATENT, N_IN, TECHNIQUES, samples  # noqa: E402

ENG_SEEDS = (850, 851)
EVAL_SEEDS = tuple(range(860, 868))
TECHS = tuple(sorted(TECHNIQUES))
WINDOWS = 12
CYCLES_PER_WINDOW = 3
TRIAL_CYCLES = 4          # doc 67 frozen value
BATCH, EPOCHS, LR, HIDDEN = 80, 2, 0.05, 8
MAX_CELLS = 8
GROWTH_MARGIN, CONSOLIDATION_MARGIN = 0.05, -0.02
ARMS = ("MONO", "LATENT", "FISSION", "LOOP", "RANDOM-OP")


def _world(seed):
    clock = {"w": 0}

    def data(key, tag, n):
        return samples(key, n, seed, tag,
                       clock["w"] if tag == "train" else "fixed")

    org = Organization(lambda i, n_in, h, s: TinyNet(i, n_in, h, s),
                       data, N_IN, rng_seed=seed)
    probe = {t: samples(t, 120, seed, "eval-probe") for t in TECHS}

    def evaluate(o, keys=None):
        return statistics.mean(o.error(t, probe[t])
                               for t in (keys or TECHS))

    def train_all(o, cycles=1):
        for c in range(cycles):
            for cid in sorted(o.cells):
                if cid in o.quarantined:
                    continue
                d = []
                for k in o.keys_of(cid):
                    d += samples(k, BATCH, seed, "train", clock["w"], c)
                o._train(cid, d, EPOCHS, LR)
    return clock, org, evaluate, train_all


def _random_step(org, rng, evaluate, retrain):
    ops = ["bud", "split", "absorb", "merge", "retire", "grow"]
    rng.shuffle(ops)
    live = [c for c in sorted(org.cells) if org.keys_of(c)]
    for op in ops:
        if op in ("bud", "split"):
            cands = [c for c in live if len(org.keys_of(c)) >= 2]
            if not cands or len(org.cells) >= MAX_CELLS:
                continue
            c = rng.choice(cands)
            keys = org.keys_of(c)[:]
            rng.shuffle(keys)
            cut = rng.randint(1, len(keys) - 1)
            if op == "bud":
                fn = (lambda o, c=c, k=keys[:cut]: o.bud(c, k))
            else:
                fn = (lambda o, c=c, a=keys[:cut], b=keys[cut:]:
                      o.split(c, [a, b]))
            affected = org.keys_of(c)
            margin = GROWTH_MARGIN
        elif op in ("absorb", "merge", "retire"):
            if len(live) < 2:
                continue
            a, b = rng.sample(live, 2)
            if op == "absorb":
                fn = (lambda o, a=a, b=b: o.absorb(a, b, epochs=10, lr=LR))
            elif op == "merge":
                fn = (lambda o, a=a, b=b: o.merge(a, b, epochs=10, lr=LR))
            else:
                fn = (lambda o, a=a, b=b: o.retire(
                    a, {k: b for k in o.keys_of(a)}))
            affected = org.keys_of(a) + org.keys_of(b)
            margin = CONSOLIDATION_MARGIN
        else:
            if len(org.cells) >= MAX_CELLS or not live:
                continue
            c = rng.choice(live)
            fn = (lambda o, c=c: o.grow(c, 4, seed=len(o.ops)))
            affected = org.keys_of(c)
            margin = GROWTH_MARGIN
        r = org.trial(fn, lambda o, ks=sorted(affected): evaluate(o, ks),
                      margin=margin, train=retrain)
        return (op, r["accepted"])
    return None


def run(arm, seed):
    clock, org, evaluate, train_all = _world(seed)
    if arm == "LATENT":
        groups = {}
        for t in TECHS:
            groups.setdefault(LATENT[t], []).append(t)
        for i, g in enumerate(sorted(groups.values())):
            org.add_cell(HIDDEN, seed * 100 + i, g)
    else:
        org.add_cell(HIDDEN, seed * 100, TECHS)

    def retrain(o):
        train_all(o, TRIAL_CYCLES)
    loop = None
    if arm in ("FISSION", "LOOP"):
        loop = DevelopmentLoop(
            org, evaluate, lr=LR, retrain=retrain, max_cells=MAX_CELLS,
            margin=GROWTH_MARGIN,
            enabled={"interference"} if arm == "FISSION" else None)
    rng = random.Random(seed * 31 + 7)
    kept = []
    for w in range(WINDOWS):
        clock["w"] = w
        train_all(org, CYCLES_PER_WINDOW)
        if loop is not None:
            e = loop.step(w)
            if e["kept"]:
                kept.append(e["kept"][0])
        elif arm == "RANDOM-OP":
            r = _random_step(org, rng, evaluate, retrain)
            if r and r[1]:
                kept.append(r[0])
    owner = {t: sorted(org.owners(t))[0] for t in TECHS}
    return {"arm": arm, "seed": seed, "error": evaluate(org),
            "flops": org.flops, "cells": len(org.cells), "kept": kept,
            "ami_latent": adjusted_mutual_info(owner, LATENT),
            "ami_human": adjusted_mutual_info(owner, HUMAN),
            "groups": sorted(sorted(org.keys_of(c)) for c in org.cells
                             if org.keys_of(c))}


def summarize(rows, seeds):
    by = {(r["arm"], r["seed"]): r for r in rows}
    print("%-10s %7s %8s %6s %7s %7s" % ("arm", "error", "Mflops", "cells",
                                         "AMI-L", "AMI-H"))
    for a in ARMS:
        rs = [r for r in rows if r["arm"] == a]
        print("%-10s %7.3f %8.1f %6.2f %7.3f %7.3f" % (
            a, statistics.mean(r["error"] for r in rs),
            statistics.mean(r["flops"] for r in rs) / 1e6,
            statistics.mean(r["cells"] for r in rs),
            statistics.mean(r["ami_latent"] for r in rs),
            statistics.mean(r["ami_human"] for r in rs)))

    def wins(a, b, k="error"):
        return sum(by[(a, s)][k] < by[(b, s)][k] for s in seeds)
    for a, b in (("LATENT", "MONO"), ("LOOP", "MONO"),
                 ("LOOP", "RANDOM-OP"), ("LOOP", "FISSION"),
                 ("FISSION", "MONO"), ("RANDOM-OP", "MONO")):
        print("%s < %s (error) on %d/%d" % (a, b, wins(a, b), len(seeds)))
    la = sum(by[("LOOP", s)]["ami_latent"] > by[("RANDOM-OP", s)]["ami_latent"]
             for s in seeds)
    print("LOOP AMI-latent > RANDOM-OP on %d/%d" % (la, len(seeds)))


def main(outdir="results/development1-fixture", seeds=EVAL_SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [run(a, s) for s in seeds for a in ARMS]
    (out / "report.json").write_text(json.dumps(
        {"prereg": "docs/current/83-prereg-development1.md",
         "seeds": list(seeds), "rows": rows}, indent=1, default=str))
    summarize(rows, seeds)
    for s in seeds:
        r = next(x for x in rows if x["arm"] == "LOOP" and x["seed"] == s)
        print("LOOP %d kept %s -> %d cells" % (s, r["kept"], r["cells"]))
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "smoke":
        main("results/development1-smoke", ENG_SEEDS)
    else:
        main()
