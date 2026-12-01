"""Goal-0 sequential engineering validation (docs 49-50).

NOT scientific evaluation: engineering seeds 500-519 ONLY (enforced
here and in goal0_seq.Env, which refuses spent 31-110 and sealed
9021/9022). Calibration written once, never silently regenerated.
Each episode runs against its own carved CEILING budget created
inside SequentialGoal0.run; spend is read back from kernel records.
Persists raw rows (with traces and beliefs) to report.json.
"""
import json
import tempfile
from pathlib import Path

from ..kernel.authority import Authority
from ..cognition.goal0_seq import SequentialGoal0, load_calibration, write_calibration
from ..kernel.resources import Budgets
from ..kernel.store import Store

CELLS = ("quiet", "noise", "shift", "spiky", "over-capacity",
         "wrong-model", "mixed", "unidentifiable")
ENGINEERING_SEEDS = range(500, 520)


def main(outdir="results/goal0-seq", seeds=ENGINEERING_SEEDS):
    seeds = list(seeds)
    if any(not (500 <= s <= 519) for s in seeds):
        raise ValueError("engineering runner accepts seeds 500-519 only")
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    cal_dir = out / "calibration"
    try:
        write_calibration(cal_dir)
        regenerated = True
    except Exception:
        regenerated = False
    cal = load_calibration(cal_dir)
    rows = []
    with tempfile.TemporaryDirectory() as d:
        store = Store(str(Path(d) / "goal0seq.db"))
        auth = Authority(store)
        budgets = Budgets(store)
        runner = SequentialGoal0(store, budgets, auth, "operator", cal)
        try:
            for i, seed in enumerate(seeds):
                cell = CELLS[i % len(CELLS)]
                for arm in ("G0-none", "G0-scheduled", "G1", "G2", "D1", "Random"):
                    r = runner.run(cell, seed, arm)
                    r["seed"] = seed
                    rows.append(r)
        finally:
            store.close()
    report = {"rows": rows, "calibration_regenerated": regenerated,
              "protocol": "engineering validation only (docs 49-50)"}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print("episodes", len(rows))
    return report


if __name__ == "__main__":
    main()
