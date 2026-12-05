"""Offline DRCF paired-receipt arithmetic; no qualification or causal claim.

Usage: py tools/drcf_compare.py receipts.json
Input is a nonempty list of pairs with this shape (repeat for each task/seed):
  {"task": "complementary", "seed": 1,
   "integrated": {"protocol": "frozen-v1", "cost_model": "utility-units-v1",
     "configuration": "arm-f-v1", "horizon": 10, "budget": 100,
     "status": "completed", "utility": 8,
     "costs": {"local": 1, "translation": 0, "communication": 0,
       "memory": 0, "verification": 0, "coordination": 0}},
   "control": { ... same receipt fields, its own configuration and outcomes ... }}

All costs and budget use the declared frozen scalar cost model; the caller
must include failed attempts, fitting and developmental costs. Failed/aborted
receipts require measured utility too and remain in the comparison. Equal
ceilings are checked, not equal spend. Inputs are assertions, not attestations.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import fmean

COSTS = {"local", "translation", "communication", "memory", "verification", "coordination"}
MATCH = ("protocol", "cost_model", "horizon", "budget")


def _number(value, name, *, minimum=None):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (minimum is not None and value < minimum)):
        raise ValueError(f"{name} must be finite" + (
            f" and >= {minimum}" if minimum is not None else ""))
    return value


def _receipt(receipt):
    if not isinstance(receipt, dict):
        raise ValueError("receipt must be an object")
    for name in ("protocol", "cost_model", "configuration"):
        if not isinstance(receipt.get(name), str) or not receipt[name].strip():
            raise ValueError(f"{name} must be a nonempty identifier")
    _number(receipt.get("horizon"), "horizon", minimum=0)
    if receipt["horizon"] == 0:
        raise ValueError("horizon must be positive")
    budget = _number(receipt.get("budget"), "budget", minimum=0)
    if receipt.get("status") not in ("completed", "failed", "aborted"):
        raise ValueError("explicit completed/failed/aborted status required")
    utility = _number(receipt.get("utility"), "utility")
    costs = receipt.get("costs")
    if not isinstance(costs, dict) or set(costs) != COSTS:
        raise ValueError("all six cost categories required; unknown costs cannot be zero-filled")
    spend = math.fsum(_number(costs[k], k, minimum=0) for k in sorted(COSTS))
    if spend > budget:
        raise ValueError("spend exceeds declared budget")
    return _number(utility - spend, "net utility"), spend


def compare(pairs):
    """Validate matching and retain every supplied outcome, including failures."""
    if not isinstance(pairs, list) or not pairs:
        raise ValueError("nonempty list of paired receipts required")
    rows, seen = [], set()
    reference = None
    configurations = None
    for pair in pairs:
        if not isinstance(pair, dict):
            raise ValueError("pair must be an object")
        task, seed = pair.get("task"), pair.get("seed")
        if not isinstance(task, str) or not task.strip() or type(seed) is not int:
            raise ValueError("task identifier and integer seed required")
        if (task, seed) in seen:
            raise ValueError("duplicate task/seed pair")
        seen.add((task, seed))
        integrated, control = pair.get("integrated"), pair.get("control")
        left, left_spend = _receipt(integrated)
        right, right_spend = _receipt(control)
        signature = tuple(integrated[k] for k in MATCH)
        if signature != tuple(control[k] for k in MATCH):
            raise ValueError("pair must match protocol, cost model, horizon and budget")
        configs = (integrated["configuration"], control["configuration"])
        if reference is not None and (signature != reference or configs != configurations):
            raise ValueError("mixed experiment configurations; compare strata separately")
        reference, configurations = signature, configs
        rows.append(dict(task=task, seed=seed,
                         integrated_status=integrated["status"], control_status=control["status"],
                         integrated_spend=left_spend, control_spend=right_spend,
                         delta=_number(left - right, "paired delta")))
    return dict(pairs=rows, n=len(rows), mean_delta=fmean(r["delta"] for r in rows),
                protocol=reference[0], cost_model=reference[1], horizon=reference[2],
                budget=reference[3], configurations=list(configurations),
                qualification="not assessed; descriptive paired utility only")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", type=Path)
    args = parser.parse_args()
    try:
        result = compare(json.loads(args.receipts.read_text(encoding="utf-8")))
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(2, f"invalid receipts: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
