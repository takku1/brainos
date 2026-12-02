"""Domain-free source contracts; no demo imports or cybersecurity scenarios."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from brainos.app.runtime import Runtime
from brainos.capabilities.primitives import Primitive, PrimitiveExecutor
from brainos.cognition.acquisition import AcquisitionLearner
from brainos.kernel.contracts import Refused


class AcquisitionPolicyTest(unittest.TestCase):
    def test_source_and_action_values_depend_on_net_outcomes(self):
        policy = AcquisitionLearner()
        for _ in range(100):
            policy.observe("instrument-a", {"reading": 1}, "take",
                           utility_gain=8, cost=3)
            policy.observe("instrument-a", {"reading": 1}, "leave",
                           utility_gain=0, cost=3)
            policy.observe("instrument-b", None, "take", utility_gain=1, cost=3)
        self.assertEqual(policy.choose_source(["instrument-a", "instrument-b"]),
                         AcquisitionLearner.NO_INFORMATION)
        # Give the abstention alternative equal evidence; informative data wins.
        for _ in range(100):
            policy.observe(policy.NO_INFORMATION, None, "take", utility_gain=0, cost=0)
        self.assertEqual(policy.choose_source(["instrument-a", "instrument-b"]),
                         "instrument-a")
        self.assertEqual(policy.choose_action("instrument-a", {"reading": 1},
                                              ["take", "leave"]), "take")
        self.assertAlmostEqual(policy.queries["instrument-a"][1], 1.0)

    def test_json_observation_order_does_not_invent_new_context(self):
        policy = AcquisitionLearner()
        policy.observe("instrument", {"x": 1, "y": 2}, "take", utility_gain=3, cost=1)
        policy.observe("instrument", {"y": 2, "x": 1}, "take", utility_gain=3, cost=1)
        self.assertEqual(len(policy.actions), 1)
        self.assertEqual(next(iter(policy.actions.values()))["take"], [2, 2.0])

    def test_invalid_values_do_not_poison_memory(self):
        policy = AcquisitionLearner()
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.assertRaises(ValueError):
                policy.observe("s", None, "a", utility_gain=value, cost=1)
        with self.assertRaises(ValueError):
            policy.observe("s", None, "a", utility_gain=1, cost=-1)
        with self.assertRaises(ValueError):
            policy.observe("s", None, "a", utility_gain=-1e308, cost=1e308)
        self.assertEqual(policy.steps, 0)

    def test_snapshot_and_restore_are_independent_copies(self):
        policy = AcquisitionLearner()
        policy.observe("instrument", 5, "take", utility_gain=3, cost=1)
        state = json.loads(json.dumps(policy.snapshot()))
        restored = AcquisitionLearner.restore(state)
        state["queries"]["instrument"][1] = -99
        self.assertEqual(restored.queries["instrument"][1], 2)
        copy = policy.snapshot()
        copy["queries"]["instrument"][1] = -99
        self.assertEqual(policy.queries["instrument"][1], 2)
        self.assertEqual(policy.choose_source(["instrument", "other"]),
                         restored.choose_source(["instrument", "other"]))

    def test_large_finite_outcomes_keep_the_running_mean_finite(self):
        policy = AcquisitionLearner()
        policy.observe("instrument", None, "take", utility_gain=1e308, cost=0)
        policy.observe("instrument", None, "take", utility_gain=-1e308, cost=0)
        self.assertEqual(policy.queries["instrument"], [2, 0.0])


class PrimitiveExecutionTest(unittest.TestCase):
    def setUp(self):
        (ROOT / "results").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / "results")
        self.rt = Runtime(str(Path(self.tmp.name) / "generic.db"), capacity={"units": 5})

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def test_non_cyber_capability_is_charged_and_journaled(self):
        port = PrimitiveExecutor(self.rt, {
            "measure": Primitive(lambda args: {"length": len(args["sample"])}, 2)},
            target="laboratory", utility_per_unit=0.5)
        result = port.perform("measure", sample="abc")
        self.assertEqual(result["observation"], {"length": 3})
        self.assertEqual(result["utility_cost"], 1)
        result["observation"]["length"] = 99
        self.assertEqual(port.receipts[0]["observation"]["length"], 3)
        event = json.loads(self.rt.store.db.execute(
            "SELECT body FROM events ORDER BY seq DESC LIMIT 1").fetchone()[0])
        self.assertEqual(event["kind"], "primitive-executed")
        self.assertEqual(event["units"], 2)
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)["balanced"])

    def test_failure_consumes_declared_cost(self):
        def fail(args):
            raise RuntimeError("measurement failed")
        port = PrimitiveExecutor(self.rt, {"measure": Primitive(fail, 2)},
                                 target="laboratory")
        with self.assertRaises(RuntimeError):
            port.perform("measure")
        self.assertEqual(self.rt.store.get("budget", self.rt.budget_id)["spent"],
                         {"units": 2})
        self.assertEqual(port.receipts, [])
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)["balanced"])

    def test_allowlist_and_funding_prevent_execution(self):
        calls = []
        specs = {"measure": Primitive(lambda args: calls.append(1), 6)}
        port = PrimitiveExecutor(self.rt, specs, target="laboratory", allowed=[])
        with self.assertRaises(Refused):
            port.perform("measure")
        funded = PrimitiveExecutor(self.rt, specs, target="laboratory")
        with self.assertRaises(Refused):
            funded.perform("measure")
        self.assertEqual(calls, [])
        self.assertEqual(self.rt.store.get("budget", self.rt.budget_id)["spent"],
                         {"units": 0})

    def test_nonfinite_utility_conversion_refuses_before_execution(self):
        calls = []
        port = PrimitiveExecutor(self.rt, {
            "measure": Primitive(lambda args: calls.append(1), 2)},
            target="laboratory", utility_per_unit=1e308)
        with self.assertRaises(Refused):
            port.perform("measure")
        self.assertEqual(calls, [])
