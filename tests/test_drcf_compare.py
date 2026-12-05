"""Accounting and experiment-matching checks, not DRCF qualification."""
import copy
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from drcf_compare import compare


def pair():
    receipt = dict(protocol="p1", cost_model="units-v1", configuration="f1",
                   horizon=10, budget=20, status="completed", utility=10,
                   costs=dict(local=2, translation=1, communication=1,
                              memory=1, verification=1, coordination=1))
    control = copy.deepcopy(receipt)
    control.update(configuration="c1", utility=8)
    control["costs"].update(translation=0, communication=0, coordination=0)
    return dict(task="complementary", seed=1, integrated=receipt, control=control)


class DrcfComparisonTest(unittest.TestCase):
    def test_gross_gain_can_lose_after_full_costs(self):
        result = compare([pair()])
        self.assertEqual(result["mean_delta"], -1)
        self.assertEqual(result["pairs"][0]["integrated_spend"], 7)

    def test_failed_and_aborted_outcomes_remain(self):
        a, b = pair(), pair()
        b["seed"] = 2
        b["integrated"].update(status="aborted", utility=0)
        b["control"].update(status="failed", utility=0)
        result = compare([a, b])
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["mean_delta"], -2)

    def test_invalid_or_unmatched_receipts_refused(self):
        mutations = [
            lambda p: p["control"].update(budget=21),
            lambda p: p["control"].update(protocol="different"),
            lambda p: p["control"].update(cost_model="different"),
            lambda p: p["control"].update(horizon=11),
            lambda p: p["integrated"]["costs"].pop("memory"),
            lambda p: p["integrated"]["costs"].update(local=-1),
            lambda p: p["integrated"]["costs"].update(local=21),
            lambda p: p["integrated"].update(utility=math.nan),
            lambda p: p["integrated"].update(utility=True),
            lambda p: p["integrated"].update(status="unknown"),
            lambda p: p["integrated"].pop("utility"),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                item = pair()
                mutate(item)
                with self.assertRaises(ValueError):
                    compare([item])

    def test_duplicates_and_mixed_configurations_refused(self):
        with self.assertRaises(ValueError):
            compare([pair(), pair()])
        other = pair()
        other["seed"] = 2
        other["integrated"]["configuration"] = "tuned-on-holdout"
        with self.assertRaises(ValueError):
            compare([pair(), other])
        with self.assertRaises(ValueError):
            compare([])


if __name__ == "__main__":
    unittest.main()
