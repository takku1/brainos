"""Goal-0 sequential engineering validation (doc 49).

NOT scientific evaluation: synthetic engineering streams (seeds
500-519) only; spent seeds 31-110 and seals 9021/9022 are refused
by goal0_seq.Env. Calibration is written once and thereafter
loaded, never silently regenerated. Persists raw per-episode
rows to results/goal0-seq/report.json.
"""
import json
import tempfile
from pathlib import Path

from .authority import Authority
from .goal0_seq import SequentialGoal0, load_calibration, write_calibration
from .resources import Budgets
from .store import Store

CELLS = ("quiet", "noise", "shift", "spiky", "over-capacity",
         "wrong-model", "mixed", "unidentifiable")


def main(outdir="results/goal0-seq", seeds=range(500, 520)):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    cal_dir = out / "calibration"
    try:
        h = write_calibration(cal_dir)
        regenerated = True
    except Exception:
        regenerated = False
        h = None
    cal = load_calibration(cal_dir)
    rows = []
    with tempfile.TemporaryDirectory() as d:
        store = Store(str(Path(d) / "goal0seq.db"))
        auth = Authority(store)
        budgets = Budgets(store)
        bid = budgets.create("operator", {"flops": 10 ** 9})
        runner = SequentialGoal0(store, budgets, auth, bid,
                                 "operator", cal)
        for i, seed in enumerate(seeds):
            cell = CELLS[i % len(CELLS)]
            for arm in ("G0-none", "G0-scheduled", "G1", "G2", "D1"):
                r = runner.run(cell, seed, arm)
                r["seed"] = seed
                rows.append(r)
        audit = budgets.audit(bid)
        store.close()
    report = {"rows": rows, "calibration_regenerated": regenerated,
              "budget_audit_balanced": audit["balanced"],
              "protocol": "engineering validation only (doc 49)"}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print("episodes", len(rows), "audit balanced", audit["balanced"])
    return report


if __name__ == "__main__":
    main()
