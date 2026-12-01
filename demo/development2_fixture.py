"""Development-2 (prereg doc 87): sequential acceptance, a negative
control, and consolidation.

Doc 86 found the general loop stalls on 2/8 seeds: every split trial
improved error by 2-4% for eleven windows, but no single trial cleared
the 5% bar. Development-2 tests a sequential acceptance rule (keep a
change after seq_k=4 consecutive trials on the same target each
improve >= 1%, besides the 5% single-trial bar) plus backoff (stop
retrying after 6 attempts with no >= 1% gain).

Worlds and arms (shared data, probe, schedule, trial gate, cap 8):
  CYBER (Cyber-1a, ten techniques from five latent mechanisms)
    MONO, LATENT (oracle), LOOP1 (doc 83 rule), LOOP-SEQ
  HOMO (negative control: all ten techniques share ONE identical
        mechanism, so division only splits data)
    H-MONO, H-LOOP-SEQ
  OVER (consolidation: CYBER started from ten cells, one per technique)
    OVER-STATIC (kept as is), OVER-LOOP (LOOP-SEQ from that start)

Evaluation seeds 880-887 (fresh). Engineering smoke: 870-871.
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
import cyber1_env as ENV  # noqa: E402

ENG_SEEDS = (870, 871)
EVAL_SEEDS = tuple(range(880, 888))
TECHS = tuple(sorted(ENV.TECHNIQUES))
WINDOWS = 12
CYCLES_PER_WINDOW = 3
TRIAL_CYCLES = 4
BATCH, EPOCHS, LR, HIDDEN = 80, 2, 0.05, 8
MAX_CELLS = 8
GROWTH_MARGIN = 0.05
SEQ_K, SEQ_MIN, BACKOFF_K = 4, 0.01, 6
ARMS = ("MONO", "LATENT", "LOOP1", "LOOP-SEQ", "H-MONO", "H-LOOP-SEQ",
        "OVER-STATIC", "OVER-LOOP",
        # compute-matched static baselines (doc 87): extra training until
        # total flops match the named loop arm on the same seed
        "MONO-M", "LATENT-M", "H-MONO-M", "OVER-STATIC-M")
MATCH = {"MONO-M": "LOOP-SEQ", "LATENT-M": "LOOP-SEQ",
         "H-MONO-M": "H-LOOP-SEQ", "OVER-STATIC-M": "OVER-LOOP"}


def homo_samples(tech, n, *key):
    """Every technique = the credential-abuse mechanism, same scale,
    no secondary: identical targets, only the draws differ."""
    rng = random.Random(ENV._seed("homo", tech, *key))
    out = []
    for _ in range(n):
        true = [rng.uniform(-1, 1) for _ in range(ENV.N_IN)]
        y = ENV._cred(true) + rng.gauss(0.0, ENV.NOISE)
        x = list(true)
        for idx in ENV.SOURCES.values():
            if rng.random() < ENV.MISSING_P:
                for i in idx:
                    x[i] = 0.0
        out.append((x, y))
    return out


def _world(seed, sampler):
    clock = {"w": 0}

    def data(key, tag, n):
        return sampler(key, n, seed, tag,
                       clock["w"] if tag == "train" else "fixed")

    org = Organization(lambda i, n_in, h, s: TinyNet(i, n_in, h, s),
                       data, ENV.N_IN, rng_seed=seed)
    probe = {t: sampler(t, 120, seed, "eval-probe") for t in TECHS}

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
                    d += sampler(k, BATCH, seed, "train", clock["w"], c)
                o._train(cid, d, EPOCHS, LR)
    return clock, org, evaluate, train_all


def run(arm, seed, flops_target=None):
    sampler = homo_samples if arm.startswith("H-") else ENV.samples
    clock, org, evaluate, train_all = _world(seed, sampler)
    base = arm[:-2] if arm.endswith("-M") else arm   # matched twin setup
    if base == "LATENT":
        groups = {}
        for t in TECHS:
            groups.setdefault(ENV.LATENT[t], []).append(t)
        for i, g in enumerate(sorted(groups.values())):
            org.add_cell(HIDDEN, seed * 100 + i, g)
    elif arm.startswith("OVER"):
        for i, t in enumerate(TECHS):
            org.add_cell(HIDDEN, seed * 100 + i, [t])
    else:
        org.add_cell(HIDDEN, seed * 100, TECHS)
    loop = None
    if arm in ("LOOP1", "LOOP-SEQ", "H-LOOP-SEQ", "OVER-LOOP"):
        seq = arm != "LOOP1"
        loop = DevelopmentLoop(
            org, evaluate, lr=LR, max_cells=MAX_CELLS, margin=GROWTH_MARGIN,
            retrain=lambda o: train_all(o, TRIAL_CYCLES),
            seq_k=SEQ_K if seq else None, seq_min=SEQ_MIN,
            backoff_k=BACKOFF_K if seq else None)
    kept = []
    for w in range(WINDOWS):
        clock["w"] = w
        train_all(org, CYCLES_PER_WINDOW)
        if flops_target is not None:
            # matched baseline: keep training on fresh draws until this
            # window's share of the loop arm's total compute is spent
            extra = 0
            while org.flops < flops_target * (w + 1) / WINDOWS:
                clock["w"] = (w, "extra", extra)
                train_all(org, 1)
                extra += 1
            clock["w"] = w
        if loop is not None:
            e = loop.step(w)
            if e["kept"]:
                kept.append(e["kept"][0])
    owner = {t: sorted(org.owners(t))[0] for t in TECHS}
    return {"arm": arm, "seed": seed, "error": evaluate(org),
            "flops": org.flops, "cells": len(org.cells), "kept": kept,
            "ami_latent": adjusted_mutual_info(owner, ENV.LATENT)}


def summarize(rows, seeds):
    by = {(r["arm"], r["seed"]): r for r in rows}
    print("%-12s %7s %8s %6s %7s" % ("arm", "error", "Mflops", "cells",
                                     "AMI-L"))
    for a in ARMS:
        rs = [r for r in rows if r["arm"] == a]
        print("%-12s %7.3f %8.1f %6.2f %7.3f" % (
            a, statistics.mean(r["error"] for r in rs),
            statistics.mean(r["flops"] for r in rs) / 1e6,
            statistics.mean(r["cells"] for r in rs),
            statistics.mean(r["ami_latent"] for r in rs)))
    n = len(seeds)
    def lt(a, b, f=1.0):
        return sum(by[(a, s)]["error"] <= f * by[(b, s)]["error"]
                   for s in seeds)
    p2 = sum(by[("LOOP-SEQ", s)]["cells"] >= 2 for s in seeds)
    p2b = sum(by[("LOOP1", s)]["cells"] >= 2 for s in seeds)
    p5 = sum(by[("OVER-LOOP", s)]["cells"] < 10 and by[("OVER-LOOP", s)][
        "error"] <= 1.05 * by[("OVER-STATIC-M", s)]["error"] for s in seeds)
    print("P1 LATENT-M < MONO-M (matched): %d/%d" % (lt("LATENT-M", "MONO-M"), n))
    print("P2 LOOP-SEQ divides (>=2 cells): %d/%d (LOOP1: %d/%d)"
          % (p2, n, p2b, n))
    print("P3 LOOP-SEQ < MONO-M (compute-matched): %d/%d" % (
        lt("LOOP-SEQ", "MONO-M"), n))
    print("P4 HOMO no harm (<= 1.02 x H-MONO-M): %d/%d" % (
        lt("H-LOOP-SEQ", "H-MONO-M", 1.02), n))
    print("P5 OVER-LOOP < 10 cells and <= 1.05 x OVER-STATIC-M: %d/%d"
          % (p5, n))
    print("x  LOOP-SEQ vs LOOP1 mean error %.4f vs %.4f" % (
        statistics.mean(by[("LOOP-SEQ", s)]["error"] for s in seeds),
        statistics.mean(by[("LOOP1", s)]["error"] for s in seeds)))
    print("x  LOOP-SEQ <= LATENT-M: %d/%d; unmatched MONO beaten: %d/%d"
          % (lt("LOOP-SEQ", "LATENT-M"), n, lt("LOOP-SEQ", "MONO"), n))
    print("H-LOOP-SEQ cells per seed:",
          [by[("H-LOOP-SEQ", s)]["cells"] for s in seeds])
    print("OVER-LOOP kept:", [by[("OVER-LOOP", s)]["kept"] for s in seeds])


def main(outdir="results/development2-fixture", seeds=EVAL_SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in seeds:
        here = {}
        for a in ARMS:
            if a in MATCH:
                continue
            here[a] = run(a, s)
            rows.append(here[a])
        for a, ref in MATCH.items():
            rows.append(run(a, s, flops_target=here[ref]["flops"]))
    (out / "report.json").write_text(json.dumps(
        {"prereg": "docs/current/87-prereg-development2.md",
         "seeds": list(seeds), "rows": rows}, indent=1, default=str))
    summarize(rows, seeds)
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "smoke":
        main("results/development2-smoke", ENG_SEEDS)
    else:
        main()
