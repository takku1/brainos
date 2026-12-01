"""Coordinated allocation: coverage+commitments must approach
assigned allocation in separable env, and intent traces must
keep declared intent distinct from acquired competence."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import coordinated_fixture as FX  # noqa: E402


class CoordinationTest(unittest.TestCase):
    def test_commitments_prevent_herding(self):
        d = FX._run("D", "separable", 500)
        b = FX._run("B", "separable", 500)
        self.assertLess(d["combined_mse"], b["combined_mse"])
        self.assertLess(d["redundant_cycles"],
                        b["redundant_cycles"])

    def test_intent_trace_distinguishes_commitment_from_competence(self):
        row = FX._run("D", "separable", 500)
        tr = row["intent_traces"][0]
        self.assertIn("commitment", tr)
        self.assertIn("observations_own", tr)
        self.assertIn("peer_coverage", tr)
        self.assertNotEqual(tr["commitment"]["regime"], None)


if __name__ == "__main__":
    unittest.main()
