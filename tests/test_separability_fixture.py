"""Separability fixture smoke + positive-control pin: prescribed
specialists must beat the generalist in the separable family
(the control that validates the environment), and must not in
the homogeneous family."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import separability_fixture as FX  # noqa: E402


class SeparabilityTest(unittest.TestCase):
    def test_specialists_pay_only_where_separable(self):
        solo = FX._run("A", "separable", "ample", 500)
        spec = FX._run("S", "separable", "ample", 500)
        self.assertLess(spec["combined_mse"], solo["combined_mse"])
        solo_h = FX._run("A", "homogeneous", "scarce", 500)
        spec_h = FX._run("S", "homogeneous", "scarce", 500)
        self.assertLess(solo_h["combined_mse"],
                        spec_h["combined_mse"])


if __name__ == "__main__":
    unittest.main()
