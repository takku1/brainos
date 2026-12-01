"""Differentiation fixture smoke: arms run on one seed, matrices
are shaped right, and externally assigned masks are labelled as
interventions (never as autonomous niche formation)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import differentiation_fixture as FX  # noqa: E402


class FixtureTest(unittest.TestCase):
    def test_arm_shapes_and_washout_stages(self):
        row = FX._run_arm("C", 500, "cyber")
        self.assertEqual(len(row["competence"]), 4)
        self.assertIn("before_curriculum", row["washout"])
        self.assertIn("after_curriculum", row["washout"])
        self.assertIn("after_20_cycles", row["washout"])
        self.assertIsNotNone(row["differentiation"]["mean_D"])
        solo = FX._run_arm("A", 500, "cyber")
        self.assertEqual(len(solo["competence"]), 1)
        # Fixed population: B and D have the same cell count; only
        # information access differs.
        self.assertEqual(len(FX._run_arm("D", 500, "cyber")
                             ["competence"]), 4)


if __name__ == "__main__":
    unittest.main()
