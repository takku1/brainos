"""Slice E4 evidence run: executes docs/current/18-prereg-e4.md.

Peer teaching by distillation with matched self-training controls,
via Runtime.open_forest (integrated path). T1: asymmetric experience
(teacher 30ep, students blank). T2: symmetric full training.
Analysis on MEASURE seeds only. QUAL 903/904 never touched.
"""
import json
import os
import statistics
import tempfile
from pathlib import Path

from brainos.ecology.complement import developmental_index
from brainos.app.runtime import Runtime
from brainos.ecology.seasons import MEASURE_SEEDS, SCHEDULE, Seasons

CAP = 12_000_000
POOL = 200_000_000
REPLICATES = (21, 77, 133, 7)
N_NETS = 6


def measure_qual(f):
    seasons = Seasons()
    qual = []
    for regime in SCHEDULE:
        for seed in MEASURE_SEEDS:
            qual.extend(seasons.qual_set(regime, seed))
    return qual


def base_forest(tmp, tag, init_seed, hidden=6):
    rt = Runtime(str(Path(tmp) / ("forest-1f-%s.db" % tag)),
                 flops_capacity={"flops": POOL})
    f, _ = rt.open_forest(n_nets=N_NETS, hidden=hidden, arm="F0",
                           edge_mode="none", capacity={"flops": CAP},
                           seed=init_seed)
    return rt, f


def trial(f, student, train, probe, qual, teacher_id=None):
    before = f.by_id[student].evaluate(probe)["mse"]
    verdict = f.teach(student, train, probe, teacher_id=teacher_id)
    after = f.by_id[student].evaluate(probe)["mse"]
    return {"teacher": teacher_id, "verdict": verdict, "before": before,
            "after": after}


def run_condition(tmp, cond, init_seed, train_seeds=(11, 12, 13)):
    rt, f = base_forest(tmp, "%s-%d" % (cond, init_seed), init_seed)
    seasons = Seasons()
    blocks = {}
    for regime in seasons.schedule():
        for seed in train_seeds:
            train, probe = seasons.train_block(regime, seed)
            blocks.setdefault(regime, []).append((train, probe))
    flat_train = [pair for rs in blocks.values() for (t, p) in rs
                  for pair in t]
    _, probe0 = seasons.train_block("stationary", train_seeds[0])
    out = {"trials": []}
    if cond == "T1":
        # teacher: full training; students: blank
        teacher = f.by_id["n0"]
        for regime in seasons.schedule():
            for seed in train_seeds:
                train, _ = seasons.train_block(regime, seed)
                teacher.train(train, 10, f.lr)
        for nid in [n.id for n in f.nets if n.id != "n0"]:
            out["trials"].append(
                trial(f, nid, flat_train, probe0, None,
                      teacher_id="n0"))
    else:
        for net in f.nets:
            for regime in seasons.schedule():
                for seed in train_seeds:
                    train, _ = seasons.train_block(regime, seed)
                    net.train(train, 7, f.lr)
        # teacher = best probe net
        best = min(f.nets, key=lambda n: f.probe.get(n.id, 1e18)).id
        out["trials"].append(
            trial(f, "n1", flat_train, probe0, None, teacher_id=best))
    qual = measure_qual(f)
    solo = {n.id: sum((n.predict(x) - t) ** 2 for x, t in qual)
            / len(qual) for n in f.nets}
    oracle = min(solo.values())
    for t in out["trials"]:
        t["developmental"] = developmental_index(
            t["before"], t["after"], oracle)
        t["spent_train"] = f.store.get("budget", f.budget_id
                                       )["spent"]["flops"]
    rt.close()
    return out


def main():
    tmp = tempfile.mkdtemp()
    out = {}
    for cond in ("T1", "T2"):
        out[cond] = {}
        for seed in REPLICATES:
            out[cond][str(seed)] = run_condition(tmp, cond, seed)
            ts = out[cond][str(seed)]["trials"]
            idx = [t["developmental"] for t in ts]
            print("%s/%d verdicts=%s mean_idx=%.3f" % (
                cond, seed, [t["verdict"] for t in ts],
                sum(idx) / max(1, len(idx))), flush=True)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    outdir = os.path.join(root, "results", "forest-1f")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "report.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/forest-1f/report.json (QUAL NOT executed)",
          flush=True)


if __name__ == "__main__":
    main()
