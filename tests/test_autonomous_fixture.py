"""Autonomous allocation smoke: intent traces are structured
records of actual selections, and assigned allocation (E) beats
identical training (C) in the separable control."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import autonomous_fixture as FX  # noqa: E402


class AutonomousTest(unittest.TestCase):
    def test_intent_traces_recorded_for_autonomous_arms(self):
        row = FX._run("F", "separable", 500)
        self.assertTrue(row["intent_traces"])
        tr = row["intent_traces"][0]
        for field in ("observations", "candidate_scores",
                      "selected_objective", "activity", "authority",
                      "expected_outcome"):
            self.assertIn(field, tr)

    def test_assigned_beats_identical_in_separable(self):
        e = FX._run("E", "separable", 500)
        c = FX._run("C", "separable", 500)
        self.assertLess(e["combined_mse"], c["combined_mse"])


if __name__ == "__main__":
    unittest.main()
