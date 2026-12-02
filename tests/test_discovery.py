"""Behavioral contracts for the isolated doc-93 discovery environment."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))
from discovery.environment import Estate, PrimitivePort
from discovery.learner import AcquisitionLearner
from epistemic_development import run_arm

from brainos.app.runtime import Runtime
from brainos.kernel.contracts import Refused


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        (ROOT / "results").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / "results")
        self.path = Path(self.tmp.name)
        self.runtimes = []

    def tearDown(self):
        for rt in self.runtimes:
            rt.store.close()
        self.tmp.cleanup()

    def port(self, seed=7101, capacity=1000, allowed=None):
        rt = Runtime(str(self.path / f"test{len(self.runtimes)}.db"),
                     capacity={"units": capacity})
        self.runtimes.append(rt)
        world = Estate(seed)
        return world, PrimitivePort(world, rt, allowed=allowed), rt

    def test_no_truth_labels_in_interface_or_operation_journal(self):
        _, port, rt = self.port()
        public = [port.purpose(), port.perform("search"),
                  port.perform("query", endpoint="e0", source="r0"),
                  port.perform("execute", endpoint="e0", action="wait"),
                  port.perform("read", limit=1)]
        journal = rt.store.db.execute("SELECT body FROM events").fetchall()
        text = json.dumps([public, journal]).lower()
        for secret in ("_drivers", "_useful", "_codes", '"seed"',
                       "malware", "legitimate", "misconfiguration", "best_action"):
            self.assertNotIn(secret, text)
        self.assertEqual(public[2]["observation"].keys(),
                         {"endpoint", "source", "value", "tick"})

    def test_refusals_do_not_mutate_world_or_spend(self):
        world, port, rt = self.port(allowed={"search", "execute"})
        before = copy.deepcopy(world.__dict__)
        for op, args in [("query", {"endpoint": "e0", "source": "r0"}),
                         ("execute", {"endpoint": "e0", "action": "shell"}),
                         ("execute", {"endpoint": "other", "action": "wait"})]:
            with self.assertRaises(Refused):
                port.perform(op, **args)
        self.assertEqual(world.__dict__, before)
        self.assertEqual(rt.store.get("budget", rt.budget_id)["spent"], {"units": 0})

    def test_exhaustion_refuses_before_intervention(self):
        world, port, rt = self.port(capacity=2)
        before = copy.deepcopy(world.__dict__)
        with self.assertRaises(Refused):
            port.perform("execute", endpoint="e0", action="allocate")
        self.assertEqual(world.__dict__, before)
        self.assertTrue(rt.budgets.audit(rt.budget_id)["balanced"])

    def test_actions_have_consequences_without_revealing_labels(self):
        world, port, _ = self.port()
        for driver, action in enumerate(("allocate", "refresh", "restrict"), 1):
            world._drivers = {e: 0 for e in world.endpoints}
            world._drivers["e0"] = driver
            world._damage = {e: 0 for e in world.endpoints}
            result = port.perform("execute", endpoint="e0", action=action)["observation"]
            self.assertEqual(result["improvement"], 8)
        world._drivers["e0"] = 1
        world._damage["e0"] = 0
        result = port.perform("execute", endpoint="e0", action="refresh")["observation"]
        self.assertEqual(result["improvement"], -2)

    def test_same_inputs_reproduce_public_trace(self):
        _, a, _ = self.port()
        _, b, _ = self.port()
        for i in range(8):
            for op, args in [("search", {}),
                             ("query", {"endpoint": "e0", "source": f"r{i % 6}"}),
                             ("execute", {"endpoint": "e0", "action": "wait"})]:
                self.assertEqual(a.perform(op, **args), b.perform(op, **args))

    def test_memory_only_remembers_acquired_receipts_and_returns_copies(self):
        _, port, rt = self.port()
        acquired = port.perform("query", endpoint="e0", source="r0")
        original = copy.deepcopy(acquired)
        acquired["observation"]["value"] = 999
        a = port.perform("remember", receipt=0)["observation"]["key"]
        b = port.perform("remember", receipt=0)["observation"]["key"]
        compared = port.perform("compare", left=a, right=b)["observation"]
        self.assertTrue(compared["equal"])
        self.assertEqual(compared["left"], original["observation"])
        with self.assertRaises(Refused):
            port.perform("remember", receipt=999)
        with self.assertRaises(Refused):
            port.perform("read", limit=100000)
        budget = rt.store.get("budget", rt.budget_id)
        self.assertEqual(budget["spent"]["units"], 5)
        self.assertTrue(rt.budgets.audit(rt.budget_id)["balanced"])

    def test_learner_policy_round_trip_preserves_next_decision(self):
        world, port, _ = self.port(capacity=10000)
        agent = AcquisitionLearner()
        for _ in range(20):
            agent.step(port)
        restored = AcquisitionLearner.restore(json.loads(json.dumps(agent.snapshot())))
        other_world, other_port, _ = self.port(capacity=10000)
        other_world.__dict__ = copy.deepcopy(world.__dict__)
        self.assertEqual(agent.step(port), restored.step(other_port))
        self.assertEqual(agent.snapshot(), restored.snapshot())

    def test_unresolved_state_and_event_history_persist(self):
        world, port, _ = self.port()
        world._drivers['e0'] = 1
        for _ in range(3):
            port.perform("execute", endpoint="e0", action="wait")
        self.assertEqual(world._drivers['e0'], 1)
        self.assertEqual(len(port.perform("read", limit=3)["observation"]["records"]), 3)

    def test_controls_report_all_costs_and_exhausted_runs(self):
        for strategy in ("learned", "random", "no-information"):
            result = run_arm(self.path, 7101, strategy, 8, 10)
            self.assertLess(result["completed"], 8)
            self.assertIsNotNone(result["refusal"])
            self.assertTrue(result["audit_balanced"])
            self.assertLessEqual(result["spent_units"], 10)
            self.assertTrue((self.path / result["trace"]).exists())
            trace = [json.loads(line) for line in
                     (self.path / result["trace"]).read_text().splitlines()]
            self.assertAlmostEqual(result["net_improvement"],
                                   sum(r["improvement"] for r in trace)
                                   - result["spent_units"] * 0.1)


if __name__ == "__main__":
    unittest.main()
