"""Doc 99 D0 harness contracts on a short run (engineering evidence only)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))
from discovery import gates  # noqa: E402
from discovery.development import DevelopmentalAgent  # noqa: E402

SHORT = dict(gates.CONFIG, train_ticks=80, heldout_ticks=20)


class Doc99GateHarnessTest(unittest.TestCase):
    def run_arm(self, **arm):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(gates.CONFIG, SHORT):
            return gates.run_seed(7101, Path(tmp), **arm)

    def test_d0_one_learner_runs_both_routes_with_governed_spend(self):
        row = self.run_arm(tasks=True)
        self.assertEqual(row["routes"], {"task": 20, "inquiry": 80})
        self.assertTrue(row["budget_balanced"])
        self.assertFalse(row["labels_in_journal"])
        self.assertIn("taught", row["provenance"])

    def test_inquiry_only_never_receives_supplied_tasks(self):
        row = self.run_arm(tasks=False)
        self.assertEqual(row["routes"]["task"], 0)
        self.assertNotIn("taught", row["provenance"])

    def test_agent_interface_has_no_evaluator_or_simulator_handle(self):
        agent = DevelopmentalAgent()
        names = set(vars(agent)) | set(vars(agent.values)) | set(vars(agent.concepts))
        self.assertFalse(names & {"world", "evaluator", "_world", "log"})

    def test_ari_is_permutation_invariant_and_chance_corrected(self):
        self.assertEqual(gates.ari([0, 0, 1, 1], ["x", "x", "y", "y"]), 1.0)
        self.assertLess(abs(gates.ari([0, 1, 0, 1], [0, 0, 1, 1])), 0.6)
        self.assertEqual(gates._finite({"a": [float("nan"), 1.0]}), {"a": [None, 1.0]})


if __name__ == "__main__":
    unittest.main()
