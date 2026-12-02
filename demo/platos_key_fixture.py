"""Plato's Key fixture: can one cell read another cell's latent key?

Engineering fixture for docs/current/105 (source notes: 104). It ports
the Hazy Research "Plato's Key" protocol (2026-11-25) from LLMs to
BrainOS TinyNet cells, with the math in brainos.ecology.latent.

World. S subjects, each with a hidden attribute vector a_s (D_ATTR
dims). Every cell observes a subject through the SAME linear sensor
x_s = E a_s + noise (N_IN dims), so the cells see the same thing; they
differ in seed, hidden width and (in the cross-task arm) relation.
Relation r gives value v_r(s) = tanh(GAIN * a_s . w_r), quantized to
K levels by quantile. A cell is a TinyNet trained on one relation; its
"key" is the hidden activation h(x_s), its "value lookup" is its own
readout w2 . h + b2, decoded to the nearest level.

Swap. Donor A computes its key for subject s; a LatentMap fit in
closed form on TRAIN subjects (paired keys only: no labels are needed
to fit) maps it into recipient B's space; B's readout decodes it.
Transfer accuracy = share of held-out subjects where that decode is
B's correct answer for s. Self = B's own accuracy with its own key.

Arms (per ordered pair of cells):
  rotation          Procrustes + one global scale (the article's map)
  ridge_rescaled    centered ridge, rescaled to B's norm (rival)
  random            random semi-orthogonal map, right means/scale
  shuffled          rotation fit on mismatched pairs (wrong pairing)
  mean_key          B's readout of its own mean key (prior only)
Extra tests:
  chain             A->C via composed A->B, B->C (no A-C fit, B not run)
  compression k     only the top-k principal components cross
  hub               one map per cell into a shared space
  dark (rescue)     B's sensor degrades on test subjects; misses that B
                    answers correctly on a clean view are "dark"; can
                    A's clean key, rotated, recover them?
  cross-task        A trained on relation 0, B on relation 1: B
                    answers a question A was never trained on, about a
                    subject only A observed cleanly.

Engineering seeds only (default 800-807). No preregistered threshold,
nothing here is evidence for a claim; it measures whether the
mechanism is worth a preregistered gate. Stdlib only.

Run:  py demo/platos_key_fixture.py [--seeds 8] [--out results/platos-key/run.json]
"""
import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from brainos.ecology.latent import (compose, compress, fit_hub,  # noqa: E402
                                    fit_ridge, fit_rotation, mknn,
                                    random_rotation)
from brainos.ecology.nets import TinyNet  # noqa: E402

D_ATTR = 4
N_IN = 12
K = 4
GAIN = 1.5
LEVELS = [-0.75, -0.25, 0.25, 0.75]
WIDTHS = (10, 14, 18, 24)


# ------------------------------------------------------------ world
def make_world(seed, n_subjects, n_relations=2, sensor_sd=0.05):
    rng = random.Random(seed)
    E = [[rng.gauss(0, 1 / math.sqrt(D_ATTR)) for _ in range(D_ATTR)]
         for _ in range(N_IN)]
    rels = [[rng.gauss(0, 1) for _ in range(D_ATTR)] for _ in range(n_relations)]
    subjects = []
    for _ in range(n_subjects):
        a = [rng.gauss(0, 1) for _ in range(D_ATTR)]
        x = [sum(e * v for e, v in zip(row, a)) + rng.gauss(0, sensor_sd)
             for row in E]
        subjects.append({"a": a, "x": x})
    levels = []
    for w in rels:
        raw = [math.tanh(GAIN * sum(p * q for p, q in zip(s["a"], w))
                         / math.sqrt(D_ATTR)) for s in subjects]
        cuts = sorted(raw)
        qs = [cuts[int(len(cuts) * i / K)] for i in range(1, K)]
        levels.append([sum(v > q for q in qs) for v in raw])
    order = list(range(n_subjects))
    rng.shuffle(order)
    n_train = int(0.67 * n_subjects)
    return {"subjects": subjects, "levels": levels, "train": order[:n_train],
            "test": order[n_train:], "rng": rng}


def decode(y):
    return min(range(K), key=lambda i: abs(LEVELS[i] - y))


class Cell:
    """A TinyNet trained on one relation, exposing key and readout."""

    def __init__(self, name, width, relation, seed, world, epochs, lr):
        self.name, self.relation = name, relation
        self.net = TinyNet(name, N_IN, width, seed, mask_l1=0.0)
        data = [(world["subjects"][i]["x"],
                 LEVELS[world["levels"][relation][i]]) for i in world["train"]]
        self.net.train(data, epochs, lr)

    def key(self, x):
        return self.net._forward(x)[1]

    def readout(self, h):
        return self.net.b2 + sum(w * v for w, v in zip(self.net.w2, h))

    def answer(self, h):
        return decode(self.readout(h))


def acc(hits):
    return sum(hits) / len(hits) if hits else float("nan")


def degrade(x, rng, sd):
    return [v + rng.gauss(0, sd) for v in x]


# ------------------------------------------------------------ one seed
def run_seed(seed, *, n_subjects=150, epochs=300, lr=0.05, ks=(2, 4, 6, 8),
             degrade_sd=1.0):
    w = make_world(seed, n_subjects)
    subj, tr, te = w["subjects"], w["train"], w["test"]
    rng = random.Random(seed * 7919 + 1)
    cells = [Cell(f"c{i}", wd, 0, seed * 100 + i, w, epochs, lr)
             for i, wd in enumerate(WIDTHS)]
    other = Cell("x1", 16, 1, seed * 100 + 9, w, epochs, lr)
    keys = {c.name: {i: c.key(subj[i]["x"]) for i in tr + te}
            for c in cells + [other]}
    by = {c.name: c for c in cells + [other]}
    lv = w["levels"]

    def tr_keys(name, idx=tr):
        return [keys[name][i] for i in idx]

    def transfer(m, B, rel=0, idx=te, src=None):
        src = src or m.src
        return acc([B.answer(m.apply(keys[src][i])) == lv[rel][i] for i in idx])

    def self_acc(B, rel=0, idx=te):
        return acc([B.answer(keys[B.name][i]) == lv[rel][i] for i in idx])

    pairs = []
    maps = {}
    for A in cells:
        for B in cells:
            if A is B:
                continue
            ZA, ZB = tr_keys(A.name), tr_keys(B.name)
            rot = fit_rotation(ZA, ZB, src=A.name, dst=B.name)
            maps[(A.name, B.name)] = rot
            ridge = fit_ridge(ZA, ZB, 1e-3, src=A.name, dst=B.name, rescale=True)
            rnd = random_rotation(ZA, ZB, rng, src=A.name, dst=B.name)
            perm = ZB[1:] + ZB[:1]
            shuf = fit_rotation(ZA, perm, src=A.name, dst=B.name)
            mu = rot.mu_b
            row = {"A": A.name, "B": B.name, "self": self_acc(B),
                   "rotation": transfer(rot, B),
                   "ridge_rescaled": transfer(ridge, B),
                   "random": transfer(rnd, B),
                   "shuffled": transfer(shuf, B),
                   "mean_key": acc([B.answer(mu) == lv[0][i] for i in te]),
                   "mknn": mknn(ZA, ZB, 5),
                   "fit_flops": rot.fit_flops,
                   "apply_flops": rot.apply_flops}
            for k in ks:
                if k <= min(len(ZA[0]), len(ZB[0])):
                    f = compress(rot, ZA, ZB, k)
                    row[f"compress_{k}"] = acc(
                        [B.answer(f(keys[A.name][i])) == lv[0][i] for i in te])
            pairs.append(row)

    chains = []
    names = [c.name for c in cells]
    for a in names:
        for b in names:
            for c in names:
                if len({a, b, c}) < 3:
                    continue
                ch = compose(maps[(a, b)], maps[(b, c)])
                C = by[c]
                chains.append({"A": a, "B": b, "C": c,
                               "direct": transfer(maps[(a, c)], C),
                               "chain": transfer(ch, C, src=a)})

    hub_k = min(WIDTHS)
    hub = fit_hub({n: tr_keys(n) for n in names}, hub_k)
    hub_rows = []
    for a in names:
        for c in names:
            if a == c:
                continue
            to_hub, _ = hub[a]
            _, back = hub[c]
            via = compose(to_hub, back)
            hub_rows.append({"A": a, "C": c, "direct": transfer(maps[(a, c)], by[c]),
                             "hub": transfer(via, by[c], src=a)})

    # Dark memories: B's sensor degrades on test subjects; A sees clean.
    dark_rows = []
    for (a, b), rot in maps.items():
        B, A = by[b], by[a]
        drng = random.Random(seed * 31 + 10 * names.index(a) + names.index(b))
        misses = dark = rec = rec_rand = 0
        rnd = random_rotation(tr_keys(a), tr_keys(b), drng, src=a, dst=b)
        for i in te:
            if A.answer(keys[a][i]) != lv[0][i]:
                continue                      # donor must recall
            noisy = degrade(subj[i]["x"], drng, degrade_sd)
            if B.answer(B.key(noisy)) == lv[0][i]:
                continue
            misses += 1
            if B.answer(keys[b][i]) != lv[0][i]:
                continue                      # not stored: not dark
            dark += 1
            rec += B.answer(rot.apply(keys[a][i])) == lv[0][i]
            rec_rand += B.answer(rnd.apply(keys[a][i])) == lv[0][i]
        dark_rows.append({"A": a, "B": b, "misses": misses, "dark": dark,
                          "recovered": rec, "recovered_random": rec_rand})

    # Cross-task: donor relation 0, recipient relation 1.
    cross = []
    for A in cells:
        ZA, ZX = tr_keys(A.name), tr_keys(other.name)
        rot = fit_rotation(ZA, ZX, src=A.name, dst=other.name)
        rnd = random_rotation(ZA, ZX, rng, src=A.name, dst=other.name)
        cross.append({"A": A.name, "B": other.name,
                      "self": self_acc(other, rel=1),
                      "rotation": transfer(rot, other, rel=1),
                      "random": transfer(rnd, other, rel=1),
                      "donor_own_relation1": acc(
                          [A.answer(keys[A.name][i]) == lv[1][i] for i in te])})

    return {"seed": seed, "pairs": pairs, "chains": chains, "hub": hub_rows,
            "dark": dark_rows, "cross_task": cross,
            "train_flops": {c.name: c.net.flops for c in cells + [other]}}


# ------------------------------------------------------------ summary
def med(xs):
    xs = [x for x in xs if x == x]
    return round(statistics.median(xs), 3) if xs else None


def summarize(runs):
    P = [p for r in runs for p in r["pairs"]]
    out: dict = {"pairs": len(P)}
    for k in ("self", "rotation", "ridge_rescaled", "random", "shuffled",
              "mean_key", "mknn"):
        out[k] = med([p[k] for p in P])
    out["rotation_over_self"] = med([p["rotation"] / p["self"] for p in P if p["self"]])
    out["ridge_beats_rotation"] = round(
        sum(p["ridge_rescaled"] > p["rotation"] for p in P) / len(P), 3)
    comp = sorted({k for p in P for k in p if k.startswith("compress_")},
                  key=lambda s: int(s.split("_")[1]))
    out["compress_over_rotation"] = {
        k: med([p[k] / p["rotation"] for p in P if k in p and p["rotation"]])
        for k in comp}
    C = [c for r in runs for c in r["chains"]]
    out["chain_over_direct"] = med([c["chain"] / c["direct"] for c in C if c["direct"]])
    out["chains_ge_95pct"] = round(
        sum(c["chain"] >= 0.95 * c["direct"] for c in C) / len(C), 3)
    H = [h for r in runs for h in r["hub"]]
    out["hub_over_direct"] = med([h["hub"] / h["direct"] for h in H if h["direct"]])
    D = [d for r in runs for d in r["dark"]]
    dk = sum(d["dark"] for d in D)
    out["dark"] = {"misses": sum(d["misses"] for d in D), "dark": dk,
                   "recovered": sum(d["recovered"] for d in D),
                   "recovered_random": sum(d["recovered_random"] for d in D),
                   "recovery_rate": round(sum(d["recovered"] for d in D) / dk, 3)
                   if dk else None,
                   "random_rate": round(sum(d["recovered_random"] for d in D) / dk, 3)
                   if dk else None}
    X = [x for r in runs for x in r["cross_task"]]
    out["cross_task"] = {k: med([x[k] for x in X])
                         for k in ("self", "rotation", "random", "donor_own_relation1")}
    fit = [p["fit_flops"] for p in P]
    trn = [f for r in runs for f in r["train_flops"].values()]
    out["cost"] = {"median_fit_flops": med(fit), "median_train_flops": med(trn),
                   "median_apply_flops": med([p["apply_flops"] for p in P])}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--first-seed", type=int, default=800)
    ap.add_argument("--subjects", type=int, default=150)
    ap.add_argument("--epochs", type=int, default=300)
    ap.add_argument("--out", default=str(ROOT / "results" / "platos-key" / "engineering.json"))
    a = ap.parse_args(argv)
    runs = []
    for s in range(a.first_seed, a.first_seed + a.seeds):
        runs.append(run_seed(s, n_subjects=a.subjects, epochs=a.epochs))
        print(f"seed {s} done", flush=True)
    summary = summarize(runs)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"config": vars(a), "summary": summary,
                               "runs": runs}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return summary


if __name__ == "__main__":
    main()
