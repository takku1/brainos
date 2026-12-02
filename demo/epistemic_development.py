"""Run doc-93 acquisition controls without touching the live Observatory.

Usage: py demo/epistemic_development.py --steps 250 --seeds 7101 7102 7103
Outputs raw per-decision traces, finite-budget journals and policy snapshots.
All reported comparisons are exploratory engineering results.
"""
import argparse
import json
import statistics
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))
import _provenance

_provenance.assert_brainos_origin(ROOT / "src")

from discovery.environment import Estate, PrimitivePort
from discovery.learner import AcquisitionLearner

from brainos.app.runtime import Runtime
from brainos.kernel.contracts import Refused


def run_arm(directory, seed, strategy, steps, capacity, utility_per_unit=0.1):
    world = Estate(seed)
    runtime = Runtime(str(directory / f"{seed}-{strategy}.db"),
                      capacity={"units": capacity})
    # Policy randomness is independent of the hidden simulator seed.
    agent = AcquisitionLearner(seed=1, strategy=strategy)
    port = PrimitivePort(world, runtime, utility_per_unit=utility_per_unit)
    rows = []
    failure = None
    try:
        for _ in range(steps):
            try:
                rows.append(agent.step(port))
            except Refused as exc:
                failure = str(exc)
                break
        record = runtime.store.get("budget", runtime.budget_id)
        audit = runtime.budgets.audit(runtime.budget_id)
        (directory / f"{seed}-{strategy}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        (directory / f"{seed}-{strategy}-policy.json").write_text(
            json.dumps(agent.snapshot()), encoding="utf-8")
        last = rows[-max(1, len(rows) // 4):]
        return {"seed": seed, "strategy": strategy, "completed": len(rows),
                "refusal": failure, "spent_units": record["spent"]["units"],
                "audit_balanced": audit["balanced"],
                # Include acquisitions in an unfinished/refused decision too.
                "net_improvement": (sum(r["improvement"] for r in rows)
                                    - record["spent"]["units"] * utility_per_unit),
                "total_utility_cost": record["spent"]["units"] * utility_per_unit,
                "mean_net_service_utility": (
                    (sum(r["service_after"] for r in rows)
                     - record["spent"]["units"] * utility_per_unit) / len(rows)
                    if rows else None),
                "mean_service": (statistics.mean(r["service_after"] for r in rows)
                                 if rows else None),
                "last_quarter_mean_service": (
                    statistics.mean(r["service_after"] for r in last) if last else None),
                "query_values": agent.queries,
                "trace": f"{seed}-{strategy}.jsonl"}
    finally:
        runtime.store.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--steps", type=int, default=250)
    ap.add_argument("--seeds", type=int, nargs="+", default=[7101, 7102, 7103])
    ap.add_argument("--capacity", type=int, default=10000)
    ap.add_argument("--utility-per-unit", type=float, default=0.1)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.steps < 1 or args.capacity < 1 or len(set(args.seeds)) != len(args.seeds):
        ap.error("positive steps/capacity and unique seeds required")
    if not 0 <= args.utility_per_unit < float("inf"):
        ap.error("utility conversion must be finite and nonnegative")
    out = args.out or ROOT / "results" / "epistemic-development" / (
        time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6])
    out.mkdir(parents=True, exist_ok=False)
    results = []
    strategies = ("learned", "no-information", "random")
    for i, seed in enumerate(args.seeds):
        # Counterbalance execution order; each arm has a fresh learner/world.
        for strategy in strategies[i % 3:] + strategies[:i % 3]:
            result = run_arm(out, seed, strategy, args.steps, args.capacity,
                             args.utility_per_unit)
            results.append(result)
            print(json.dumps(result), flush=True)
    report = {"status": "exploratory engineering controls; not a frozen experiment",
              "config": {"steps": args.steps, "seeds": args.seeds,
                         "capacity": args.capacity,
                         "utility_per_unit": args.utility_per_unit,
                         "world_version": 1, "learner_version": 1,
                         "policy_seed": 1},
              "limitations": ["engineered informative channel",
                              "supplied tabular representation and UCB policy",
                              "no cell specialization or research-method invention",
                              "no held-out generalization claim"],
              "arms": results}
    (out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("artifacts:", out)


if __name__ == "__main__":
    main()
