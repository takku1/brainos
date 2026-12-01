"""Developmental loop on Cyber-1a (doc 80): demonstration, not evidence.

One generalist cell owns all ten techniques. Each window every cell
trains on its responsibilities, then the core DevelopmentLoop measures
pressures (interference, redundancy, low value, saturation,
divergence) and trials catalogue operations (bud, split, absorb,
merge, retire, grow, mutate, quarantine), keeping only what pays on a
held-out evaluation. Prints the developmental history: which pressure
fired, what was tried, what was kept, and the resulting organization
compared with the latent mechanism map (evaluator-only).

Engineering seeds only (790-791). No prereg: no claim is made from
this run; a confirmatory test of the full loop needs its own prereg
(doc 80, next steps).
"""
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brainos.cognition.development import DevelopmentLoop  # noqa: E402
from brainos.ecology.complement import adjusted_mutual_info  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.organization import Organization  # noqa: E402
from cyber1_env import HUMAN, LATENT, N_IN, TECHNIQUES, samples  # noqa: E402

TECHS = tuple(sorted(TECHNIQUES))
WINDOWS = 12
CYCLES_PER_WINDOW = 3
BATCH, EPOCHS, LR = 80, 2, 0.05


def run(seed, verbose=True):
    clock = {"w": 0}

    def data(key, tag, n):
        return samples(key, n, seed, tag, clock["w"] if tag == "train"
                       else "fixed")

    org = Organization(lambda i, n_in, h, s: TinyNet(i, n_in, h, s),
                       data, N_IN, rng_seed=seed)
    org.add_cell(8, seed * 100, TECHS)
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

    # Trial length = doc 67's frozen TRIAL_CYCLES (4).
    loop = DevelopmentLoop(org, evaluate, lr=LR,
                           retrain=lambda o: train_all(o, 4))
    for w in range(WINDOWS):
        clock["w"] = w
        train_all(org, CYCLES_PER_WINDOW)
        e = loop.step(w)
        if verbose:
            print("w%-2d cells=%d err=%.3f pressures=%s kept=%s" % (
                w, len(org.cells), evaluate(org),
                sorted({p for p, _ in e["pressures"]}), e["kept"]))
    owner = {t: next(iter(org.owners(t))) for t in TECHS}
    return {"seed": seed, "error": evaluate(org), "cells": len(org.cells),
            "flops": org.flops,
            "ami_latent": adjusted_mutual_info(owner, LATENT),
            "ami_human": adjusted_mutual_info(owner, HUMAN),
            "kept": [e["kept"] for e in loop.log if e["kept"]],
            "groups": sorted(sorted(org.keys_of(c)) for c in org.cells
                             if org.keys_of(c))}


if __name__ == "__main__":
    for s in (790, 791):
        r = run(s)
        print("seed %d: error %.3f, %d cells, %.1fM flops, AMI latent "
              "%.2f human %.2f" % (s, r["error"], r["cells"],
                                   r["flops"] / 1e6, r["ami_latent"],
                                   r["ami_human"]))
        print("  kept:", r["kept"])
        print("  groups:", r["groups"])
