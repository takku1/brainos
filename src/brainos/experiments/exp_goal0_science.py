"""Goal-0 FRESH scientific evaluation (frozen protocol 37+46+47).

Authorization: doc 55 readiness. Fresh seeds 200-279 ONLY — spent
(31-110), engineering (500-519), C0 (2100-2119), and seals
(9021/9022) are refused by construction here AND by Env.
Calibration must already exist (generated + hash-recorded before
any test episode); this runner never writes it.

Writes results/goal0-science/report.json (rows) — gitignored;
hashes and seed plan belong in the committed freeze manifest.
"""
import json
import math
import tempfile
from pathlib import Path

from ..kernel.authority import Authority
from ..cognition.goal0_seq import CELLS, SequentialGoal0, load_calibration
from ..kernel.resources import Budgets
from ..kernel.store import Store

FRESH_SEEDS = list(range(200, 280))
ARMS = ("G0-none", "G0-scheduled", "G1", "G2", "D1", "Random")


def _paired(rows, a, b, key):
    ds = []
    by = {(r["cell"], r["seed"]): r for r in rows if r["arm"] == b}
    for r in rows:
        if r["arm"] == a:
            ds.append(r[key] - by[(r["cell"], r["seed"])][key])
    md = sum(ds) / len(ds)
    sd = math.sqrt(sum((d - md) ** 2 for d in ds) / max(1, len(ds) - 1))
    half = 1.96 * sd / math.sqrt(len(ds))
    return {"diff": md, "ci95": [md - half, md + half], "n": len(ds)}


def main(caldir="results/goal0-science/calibration",
         outdir="results/goal0-science", arms=ARMS, Ws=(2500,)):
    from ..cognition.goal0_seq import SEALED, SPENT
    forbidden = set(SPENT) | set(SEALED) | set(range(500, 520)) | set(range(2100, 2120))
    bad = [s for s in FRESH_SEEDS if s in forbidden]
    if bad:
        raise ValueError("fresh seeds contaminated: %r" % bad)
    cal = load_calibration(caldir)
    rows = []
    with tempfile.TemporaryDirectory() as d:
        store = Store(str(Path(d) / "sci.db"))
        auth = Authority(store)
        budgets = Budgets(store)
        for W in Ws:
            runner = SequentialGoal0(store, budgets, auth, "operator", cal, W=W)
            for i, seed in enumerate(FRESH_SEEDS):
                cell = CELLS[i % len(CELLS)]
                for arm in arms:
                    if arm == "G2" or W == 2500:
                        r = runner.run(cell, seed, arm)
                        r.update({"seed": seed, "W": W if arm == "G2" else 2500})
                        rows.append(r)
        store.close()
    prim = lambda arm, W=2500: [r for r in rows if r["arm"] == arm
                                and r["W"] == W and r["cell"] in
                                ("quiet", "noise", "shift", "spiky",
                                 "over-capacity", "wrong-model")]
    summary = {}
    for arm in arms:
        rs = prim(arm)
        summary[arm] = {
            "appropriateness_primary": sum(r["appropriate"] for r in rs) / len(rs),
            "mean_availability": sum(r["availability_full"] for r in
                                     [x for x in rows if x["arm"] == arm and x["W"] == 2500]) / 80,
            "mean_spend": sum(r["spend"] for r in rows if r["arm"] == arm and r["W"] == 2500) / 80,
            "negative_control_fails": sum(1 for r in rows if r["arm"] == arm and r["W"] == 2500 and (
                (r["cell"] == "quiet" and r["resolution"] == "train")
                or (r["cell"] == "unidentifiable" and r["resolution"] == "train")
                or (r["cell"] == "over-capacity" and r["resolution"] == "train"))),
        }
    paired = {
        "G2-minus-G1": _paired([r for r in rows if r["W"] == 2500 and r["cell"] in
                                ("quiet", "noise", "shift", "spiky", "over-capacity", "wrong-model")],
                               "G2", "G1", "appropriate"),
        "G2-minus-Random": _paired([r for r in rows if r["W"] == 2500 and r["cell"] in
                                    ("quiet", "noise", "shift", "spiky", "over-capacity", "wrong-model")],
                                   "G2", "Random", "appropriate"),
        "G2-minus-D1-descriptive": _paired([r for r in rows if r["W"] == 2500 and r["cell"] in
                                            ("quiet", "noise", "shift", "spiky", "over-capacity", "wrong-model")],
                                           "G2", "D1", "appropriate"),
    }
    base = {(r["cell"], r["seed"]): r for r in rows
            if r["arm"] == "G0-scheduled" and r["W"] == 2500}
    diffs = [r["availability_full"] - base[(r["cell"], r["seed"])]["availability_full"]
             for r in rows if r["arm"] == "G2" and r["W"] == 2500]
    md = sum(diffs) / len(diffs)
    sd = math.sqrt(sum((x - md) ** 2 for x in diffs) / max(1, len(diffs) - 1))
    half = 1.96 * sd / math.sqrt(len(diffs))
    task = {"diff": md, "ci95": [md - half, md + half]}
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(
        {"rows": rows, "summary": summary, "paired": paired,
         "task_improvement_G2_vs_G0scheduled": task,
         "protocol": "docs 37+46+47, seeds 200-279, seals untouched"}, indent=1))
    print(json.dumps({"summary": summary, "paired": paired, "task": task}, indent=1))
    return {"rows": rows, "summary": summary, "paired": paired, "task": task}
