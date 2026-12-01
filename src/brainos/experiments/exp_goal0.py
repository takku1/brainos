"""Goal-0 evidence run: executes docs 37 + 46 (v1.1).

Calibration is fitted on C0 (seed family 21) and hash-frozen
before any test episode; the evaluator refuses missing/mismatched
artifacts and sealed seeds (9021/9022). Test: 64 paired episodes,
seeds 31-94. Writes results/goal0/report.json.
"""
import json
from pathlib import Path

from .goal0 import load_calibration, run_evaluation, write_calibration


def main(outdir="results/goal0"):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    h = write_calibration(out)
    cal = load_calibration(out)
    report = run_evaluation(cal)
    report["calibration_sha256"] = h
    (out / "report.json").write_text(json.dumps(
        {"summary": report["summary"], "paired": report["paired"],
         "protocol": report["protocol"],
         "calibration_sha256": h}, indent=1))
    print(json.dumps(report["summary"], indent=1))
    return report


if __name__ == "__main__":
    main()
