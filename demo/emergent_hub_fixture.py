"""Emergent shared layer fixture (doc 136).

Tests whether a Plato's-key hub over independently trained cells behaves
like an implicit integrated state: present in no single cell, recovered
only as a consensus of all of them. Stdlib only; reuses ecology.latent.

World: 4 hidden attributes, a 12-channel linear sensor, 6 relations
(nonlinear functions of the attributes). Each of 5 cells sees 3 random
channels (fewer than the attributes) and is trained on its own relation
0-4; relation 5 is never trained (the novel question).

Run: py demo/emergent_hub_fixture.py [--seeds 900-909] [--out FILE]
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

from brainos.ecology.latent import fit_hub, fit_ridge, pca  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402

D_ATTR, N_IN, N_REL, VIEW = 4, 12, 6, 3
WIDTHS = (10, 12, 14, 16, 18)
K = 4
GAIN = 1.5


def make_world(seed, n=150):
    rng = random.Random(seed)
    E = [[rng.gauss(0, 1 / math.sqrt(D_ATTR)) for _ in range(D_ATTR)]
         for _ in range(N_IN)]
    rels = [[rng.gauss(0, 1) for _ in range(D_ATTR)] for _ in range(N_REL)]
    subj = []
    for _ in range(n):
        a = [rng.gauss(0, 1) for _ in range(D_ATTR)]
        x = [sum(e * v for e, v in zip(row, a)) + rng.gauss(0, 0.05) for row in E]
        r = [math.tanh(GAIN * sum(p * q for p, q in zip(a, w)) / math.sqrt(D_ATTR))
             for w in rels]
        subj.append({"a": a, "x": x, "r": r})
    order = list(range(n))
    rng.shuffle(order)
    cut = int(0.67 * n)
    views = [sorted(rng.sample(range(N_IN), VIEW)) for _ in WIDTHS]
    return subj, order[:cut], order[cut:], views


def masked(x, view):
    return [v if i in view else 0.0 for i, v in enumerate(x)]


class Cell:
    def __init__(self, name, width, view, relation, seed, subj, train, epochs):
        self.view = set(view)
        self.net = TinyNet(name, N_IN, width, seed, mask_l1=0.0)
        if epochs:
            data = [(masked(subj[i]["x"], self.view), subj[i]["r"][relation])
                    for i in train]
            self.net.train(data, epochs, 0.05)

    def key(self, s):
        return self.net._forward(masked(s["x"], self.view))[1]


def r2(map_, Z, Y):
    pred = [map_.apply(z) for z in Z]
    mu = [statistics.fmean(col) for col in zip(*Y)]
    sse = sum((p - y) ** 2 for pr, yr in zip(pred, Y) for p, y in zip(pr, yr))
    sst = sum((y - m) ** 2 for yr in Y for y, m in zip(yr, mu))
    return 1.0 - sse / sst if sst else float("nan")


def decode(Ztr, Ytr, Zte, Yte):
    return r2(fit_ridge(Ztr, Ytr, 1e-2), Zte, Yte)


def coherence(images):
    """images: per cell, per subject, a hub vector. 1 = full agreement."""
    n_s = len(images[0])
    cons = [[statistics.fmean(c[i][j] for c in images) for j in range(K)]
            for i in range(n_s)]
    grand = [statistics.fmean(v[j] for v in cons) for j in range(K)]
    within = statistics.fmean(sum((c[i][j] - cons[i][j]) ** 2 for j in range(K))
                              for c in images for i in range(n_s))
    total = statistics.fmean(sum((c[i][j] - grand[j]) ** 2 for j in range(K))
                             for c in images for i in range(n_s))
    return 1.0 - within / total if total else float("nan")


def hub_measures(keys_tr, keys_te, Ytr, Yte, names, shuffle_rng=None):
    fit_keys = {}
    for c in names:
        ks = list(keys_tr[c])
        if shuffle_rng is not None:
            shuffle_rng.shuffle(ks)          # breaks subject pairing per cell
        fit_keys[c] = ks
    maps = fit_hub(fit_keys, K)
    img_tr = [[maps[c][0].apply(z) for z in keys_tr[c]] for c in names]
    img_te = [[maps[c][0].apply(z) for z in keys_te[c]] for c in names]
    cons = lambda imgs: [[statistics.fmean(im[i][j] for im in imgs)
                          for j in range(K)] for i in range(len(imgs[0]))]
    Htr, Hte = cons(img_tr), cons(img_te)
    return {"coherence": coherence(img_te),
            "world_r2": decode(Htr, Ytr["a"], Hte, Yte["a"]),
            "novel_r2": decode(Htr, Ytr["n"], Hte, Yte["n"])}


def run_seed(seed, epochs=300):
    subj, tr, te, views = make_world(seed)
    Ytr = {"a": [subj[i]["a"] for i in tr], "n": [[subj[i]["r"][5]] for i in tr]}
    Yte = {"a": [subj[i]["a"] for i in te], "n": [[subj[i]["r"][5]] for i in te]}
    out = {"seed": seed, "views": views}
    for arm, ep in (("trained", epochs), ("untrained", 0)):
        cells = {f"c{i}": Cell(f"c{i}", w, views[i], i, seed * 100 + i, subj, tr, ep)
                 for i, w in enumerate(WIDTHS)}
        names = sorted(cells)
        ktr = {c: [cells[c].key(subj[i]) for i in tr] for c in names}
        kte = {c: [cells[c].key(subj[i]) for i in te] for c in names}
        single_w = {c: decode(ktr[c], Ytr["a"], kte[c], Yte["a"]) for c in names}
        single_n = {c: decode(ktr[c], Ytr["n"], kte[c], Yte["n"]) for c in names}
        cat_tr = [sum((ktr[c][i] for c in names), []) for i in range(len(tr))]
        cat_te = [sum((kte[c][i] for c in names), []) for i in range(len(te))]
        mu, P = pca(cat_tr, K)
        proj = lambda Z: [[sum(p * (z - m) for p, z, m in zip(row, v, mu))
                           for row in P] for v in Z]
        res = {
            "best_single_world_r2": max(single_w.values()),
            "best_single_novel_r2": max(single_n.values()),
            "concat_world_r2": decode(cat_tr, Ytr["a"], cat_te, Yte["a"]),
            "concat_novel_r2": decode(cat_tr, Ytr["n"], cat_te, Yte["n"]),
            "pca_concat_world_r2": decode(proj(cat_tr), Ytr["a"], proj(cat_te), Yte["a"]),
            "pca_concat_novel_r2": decode(proj(cat_tr), Ytr["n"], proj(cat_te), Yte["n"]),
            "hub": hub_measures(ktr, kte, Ytr, Yte, names),
            "population": {n: hub_measures(ktr, kte, Ytr, Yte, names[:n])["world_r2"]
                           for n in range(1, len(names) + 1)},
        }
        if arm == "trained":
            res["shuffled"] = hub_measures(ktr, kte, Ytr, Yte, names,
                                           shuffle_rng=random.Random(seed + 1))
        out[arm] = res
    return out


def boot_ci(diffs, n=4000, seed=0):
    rng = random.Random(seed)
    ms = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [statistics.fmean(diffs), ms[int(0.025 * n)], ms[int(0.975 * n)]]


def summarize(runs):
    T = [r["trained"] for r in runs]
    U = [r["untrained"] for r in runs]
    d = lambda xs, ys: boot_ci([x - y for x, y in zip(xs, ys)])
    hw = [t["hub"]["world_r2"] for t in T]
    return {
        "P1_hub_minus_best_single_world": d(hw, [t["best_single_world_r2"] for t in T]),
        "P2_hub_minus_pca_concat_world": d(hw, [t["pca_concat_world_r2"] for t in T]),
        "P2_seeds_pca_concat_beats_hub": sum(t["pca_concat_world_r2"] > t["hub"]["world_r2"] for t in T),
        "P3_trained_minus_untrained_hub_world": d(hw, [u["hub"]["world_r2"] for u in U]),
        "P3_trained_minus_untrained_coherence": d([t["hub"]["coherence"] for t in T],
                                                  [u["hub"]["coherence"] for u in U]),
        "P4_population_world_r2_mean": {n: statistics.fmean(t["population"][n] for t in T)
                                        for n in T[0]["population"]},
        "P5_hub_minus_best_single_novel": d([t["hub"]["novel_r2"] for t in T],
                                            [t["best_single_novel_r2"] for t in T]),
        "control_shuffled_coherence_mean": statistics.fmean(t["shuffled"]["coherence"] for t in T),
        "control_shuffled_world_r2_mean": statistics.fmean(t["shuffled"]["world_r2"] for t in T),
        "means": {k: statistics.fmean(v) for k, v in {
            "trained_hub_world": hw,
            "trained_hub_novel": [t["hub"]["novel_r2"] for t in T],
            "trained_hub_coherence": [t["hub"]["coherence"] for t in T],
            "trained_best_single_world": [t["best_single_world_r2"] for t in T],
            "trained_best_single_novel": [t["best_single_novel_r2"] for t in T],
            "trained_concat_world": [t["concat_world_r2"] for t in T],
            "trained_concat_novel": [t["concat_novel_r2"] for t in T],
            "trained_pca_concat_world": [t["pca_concat_world_r2"] for t in T],
            "trained_pca_concat_novel": [t["pca_concat_novel_r2"] for t in T],
            "untrained_hub_world": [u["hub"]["world_r2"] for u in U],
            "untrained_hub_novel": [u["hub"]["novel_r2"] for u in U],
            "untrained_hub_coherence": [u["hub"]["coherence"] for u in U],
            "untrained_best_single_world": [u["best_single_world_r2"] for u in U],
            "untrained_concat_world": [u["concat_world_r2"] for u in U],
        }.items()},
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="900-909")
    ap.add_argument("--epochs", type=int, default=300)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    lo, hi = (int(v) for v in a.seeds.split("-"))
    runs = []
    for s in range(lo, hi + 1):
        runs.append(run_seed(s, a.epochs))
        print("seed", s, "done", flush=True)
    rep = {"protocol": "docs/current/136-emergent-shared-layer.md",
           "summary": summarize(runs), "runs": runs}
    print(json.dumps(rep["summary"], indent=1))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(rep, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
