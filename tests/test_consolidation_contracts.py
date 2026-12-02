"""M1 regressions for A03 failure settlement and A04 joint feasibility."""
import copy
import itertools
import sys
import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from brainos.app.runtime import Runtime
from brainos.cognition.regulation import Regulator
from brainos.ecology.valuation import candidate
from brainos.kernel.governance import governed
from brainos.kernel.proposals import knapsack_reference


def option(operation, value, cost):
    return candidate(operation, "purpose", "gap", "test",
                     benefit=value + cost, uncertainty=1, cost_now=cost)


class FailureSettlementTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="brainos-m1-")
        self.rt = Runtime(Path(self.directory.name) / "kernel.db",
                          capacity={"flops": 100, "ticks": 10})
        self.error = RuntimeError("work failed")

    def tearDown(self):
        self.rt.close()
        self.directory.cleanup()

    def run_failure(self, price, *, error=None):
        error = self.error if error is None else error

        def fail():
            raise error

        with self.assertRaises(type(error)) as caught:
            governed(self.rt.store, self.rt.budgets, self.rt.authority,
                     self.rt.principal, self.rt.budget_id,
                     kind="task", target="worker", operation="probe",
                     cap={"flops": 40, "ticks": 4}, do=fail, fail_cost=price)
        self.assertIs(caught.exception, error)
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)["balanced"])
        self.assertFalse([h for h in self.rt.store.find("holding")
                          if h["state"] == "HELD"])
        self.rt.store.verify()
        return self.rt.store.get("budget", self.rt.budget_id)

    def test_callable_receives_original_exception_and_charges_once(self):
        seen = []

        def price(error):
            seen.append(error)
            return {"flops": 12, "ticks": 2}

        budget = self.run_failure(price)
        self.assertEqual(seen, [self.error])
        self.assertEqual(budget["spent"], {"flops": 12, "ticks": 2})
        self.assertEqual(budget["available"], {"flops": 88, "ticks": 8})

    def test_callable_zero_cost_releases_entire_reservation(self):
        budget = self.run_failure(lambda error: 0)
        self.assertEqual(budget["spent"], {"flops": 0, "ticks": 0})
        self.assertEqual(budget["available"], {"flops": 100, "ticks": 10})

    def test_callable_cost_is_capped_per_reserved_unit(self):
        budget = self.run_failure(lambda error: {"flops": 400, "ticks": 2, "other": 9})
        self.assertEqual(budget["spent"], {"flops": 40, "ticks": 2})
        self.assertEqual(budget["available"], {"flops": 60, "ticks": 8})

    def test_pricing_failure_preserves_work_error_and_charges_cap(self):
        def broken_price(error):
            raise ValueError("meter failed")

        budget = self.run_failure(broken_price)
        self.assertEqual(budget["spent"], {"flops": 40, "ticks": 4})
        self.assertEqual(budget["available"], {"flops": 60, "ticks": 6})
        self.assertIn("ValueError", " ".join(self.error.__notes__))

    def test_invalid_pricing_result_conservatively_charges_cap(self):
        budget = self.run_failure(lambda error: float("nan"))
        self.assertEqual(budget["spent"], {"flops": 40, "ticks": 4})

    def test_interrupted_work_settles_before_propagation(self):
        error = KeyboardInterrupt("interrupted")
        seen = []

        def price(cause):
            seen.append(cause)
            return 12

        budget = self.run_failure(price, error=error)
        self.assertEqual(seen, [error])
        self.assertEqual(budget["spent"], {"flops": 12, "ticks": 0})


class JointFeasibilityTest(unittest.TestCase):
    def test_keeps_affordable_alternative(self):
        affordable = option("continue", 9, 5)
        picks, total = Regulator().select_joint(
            {"gap": [option("consult", 10, 10), affordable]}, 5)
        self.assertEqual(picks, {"gap": affordable})
        self.assertEqual(total, 9)

    def test_cheaper_alternative_can_enable_a_better_joint_plan(self):
        cheap = option("continue", 8, 4)
        second = option("consult", 8, 6)
        picks, total = Regulator().select_joint(
            {"a": [option("practice", 9, 8), cheap], "b": [second]}, 10)
        self.assertEqual(picks, {"a": cheap, "b": second})
        self.assertEqual(total, 16)

    def test_alternatives_for_one_conflict_are_mutually_exclusive(self):
        picks, total = Regulator().select_joint(
            {"gap": [option("continue", 9, 1), option("consult", 8, 1)]}, 10)
        self.assertEqual(len(picks), 1)
        self.assertEqual(total, 9)

    def test_fractional_cost_is_not_rounded_into_free_work(self):
        self.assertEqual(Regulator().select_joint(
            {"gap": [option("continue", 9, 0.49)]}, 0), ({}, 0))
        self.assertEqual(Regulator().select_joint(
            {"gap": [option("continue", 9, 0.5)]}, 0.5)[1], 9)

    def test_conflict_and_operation_names_cannot_collide(self):
        picks, total = Regulator().select_joint(
            {"a|b": [option("c", 5, 1)], "a": [option("b|c", 6, 1)]}, 2)
        self.assertEqual(set(picks), {"a", "a|b"})
        self.assertEqual(total, 11)

    def test_unknown_and_nonpositive_values_are_not_joint_winners(self):
        unknown = option("consult", 2, 1)
        unknown["benefit"] = None
        self.assertEqual(Regulator().select_joint(
            {"gap": [unknown, option("continue", -1, 0)]}, 10), ({}, 0))

    def test_invalid_budgets_and_costs_are_refused(self):
        for invalid in (-1, True, float("nan"), float("inf")):
            with self.subTest(budget=invalid), self.assertRaises(ValueError):
                Regulator().select_joint({}, invalid)
            bad = option("continue", 9, 1)
            bad["cost_now"] = invalid
            with self.subTest(cost=invalid), self.assertRaises(ValueError):
                Regulator().select_joint({"gap": [bad]}, 10)


class JointReferencePropertiesTest(unittest.TestCase):
    @settings(max_examples=120, deadline=None, derandomize=True)
    @given(st.lists(st.lists(st.tuples(st.integers(0, 8), st.integers(-3, 15)),
                             max_size=3), max_size=3), st.integers(0, 15))
    def test_joint_result_matches_exhaustive_feasible_subsets(self, groups, budget):
        candidates = {str(i): [option(f"operation-{j}", value, cost)
                              for j, (cost, value) in enumerate(group)]
                      for i, group in enumerate(groups)}
        before = copy.deepcopy(candidates)
        picks, actual = Regulator().select_joint(candidates, budget)
        flat = [(str(i), cost, value) for i, group in enumerate(groups)
                for cost, value in group]
        best = 0
        for size in range(len(flat) + 1):
            for subset in itertools.combinations(flat, size):
                if (len({row[0] for row in subset}) == len(subset)
                        and sum(row[1] for row in subset) <= budget):
                    best = max(best, sum(row[2] for row in subset))
        self.assertEqual(actual, best)
        self.assertLessEqual(sum(row["cost_now"] for row in picks.values()), budget)
        self.assertEqual(actual, sum(row["benefit"] - row["cost_now"] for row in picks.values()))
        self.assertEqual(candidates, before)
        for key, picked in picks.items():
            self.assertIn(picked, candidates[key])

    def test_ungrouped_reference_contract_is_preserved(self):
        items = [{"id": "a", "value": 6, "cost": 5},
                 {"id": "b", "value": 10, "cost": 6},
                 {"id": "c", "value": 5, "cost": 4}]
        self.assertEqual(knapsack_reference(items, 10), (["b", "c"], 15))


if __name__ == "__main__":
    unittest.main()
