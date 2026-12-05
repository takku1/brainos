"""Task-learning layer (demo-only): simulated estate, earned unlocks,
governed execution. Real connectors must refuse, never fake."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import tasks as TSK  # noqa: E402


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-task-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class ConnectorTest(unittest.TestCase):
    def test_simulated_deterministic_and_real_refuses(self):
        sim = TSK.SimulatedConnector()
        a = sim.execute("triage-alert", "phishing", 0.8, salt=3)
        b = sim.execute("triage-alert", "phishing", 0.8, salt=3)
        self.assertEqual(a, b)
        self.assertIn("simulated", a["detail"])
        # Better detection -> not worse outcomes over a fixed series.
        good = sum(sim.execute("isolate-endpoint", "ransomware", 0.95,
                               salt=s)["ok"] for s in range(30))
        bad = sum(sim.execute("isolate-endpoint", "ransomware", 0.05,
                              salt=s)["ok"] for s in range(30))
        self.assertGreater(good, bad)
        with self.assertRaises(TSK.ConnectorRefused):
            TSK.RealConnector("router", configured=False).execute(
                "throttle-traffic", "ddos", 0.9)
        with self.assertRaises(TSK.ConnectorRefused):
            TSK.RealConnector("router", configured=True,
                              target="10.0.0.1").execute(
                "throttle-traffic", "ddos", 0.9)

    def test_skill_learning_and_earned_unlock(self):
        learner = TSK.TaskLearner()
        self.assertFalse(learner.unlocked("isolate-endpoint"))
        # Prove a low-risk skill, then high-risk unlocks.
        for _ in range(3):
            learner.observe("triage-alert", {"ok": True,
                                             "latency_ms": 30}, 300)
        self.assertGreaterEqual(learner.stats["triage-alert"]["skill"],
                                TSK.UNLOCK_SKILL)
        self.assertTrue(learner.unlocked("isolate-endpoint"))
        self.assertIn("isolate-endpoint",
                      learner.block()["capabilities_earned"])
        json.dumps(learner.block())


    def test_denominators_reconciled(self):
        # Executions, completed outcomes, blocked, pending are
        # distinct bases; success rate is completed-only.
        learner = TSK.TaskLearner()
        learner.observe("open-ticket", {"ok": True, "latency_ms": 10}, 200)
        learner.observe("open-ticket", {"ok": False, "latency_ms": 10}, 200)
        learner.record_blocked()
        d = learner.block()["denominators"]
        self.assertEqual(d["completed_outcomes"], 2)
        self.assertEqual(d["successes"], 1)
        self.assertEqual(d["blocked_before_outcome"], 1)
        self.assertEqual(d["executions_started"], 3)
        self.assertEqual(d["pending"], 0)
        self.assertAlmostEqual(d["success_rate_completed"], 0.5)


class GovernedExecutionTest(unittest.TestCase):
    def test_engine_executes_tasks_journaled_and_balanced(self):
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber",
                     edge_mode="dynamic", cyber_mode="fixture")  # ADR 0024 task control
        try:
            for _ in range(8):
                snap = e.step_one()
                json.dumps(snap)
            self.assertIsNotNone(snap["tasks"])
            self.assertGreater(snap["tasks"]["total_executions"], 0)
            kinds = [json.loads(b)["kind"] for _, b in e.store.db.execute(
                "SELECT seq, body FROM events")]
            self.assertIn("task-executed", kinds)
            self.assertTrue(e.budgets.audit(e.budget_id)["balanced"])
            recent = snap["tasks"]["recent"]
            self.assertTrue(all(r["connector"] == "sim-estate"
                                for r in recent))
        finally:
            e.store.close()

    def test_tasks_only_in_cyber_demo(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="seasons")
        try:
            self.assertIsNone(e.task_learner)
            snap = e.step_one()
            self.assertIsNone(snap["tasks"])
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
