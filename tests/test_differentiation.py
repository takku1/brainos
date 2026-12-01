"""Functional differentiation measurement (core apparatus):
uniform competence -> D~0, concentrated -> high, and D is never
reported without absolute competence beside it."""
import unittest

from brainos.ecology.complement import differentiation_index


class DifferentiationTest(unittest.TestCase):
    def test_uniform_vs_concentrated(self):
        uniform = {"a": {"r1": 0.10, "r2": 0.10, "r3": 0.10},
                   "b": {"r1": 0.10, "r2": 0.10, "r3": 0.10}}
        out = differentiation_index(uniform)
        self.assertAlmostEqual(out["per_cell"]["a"]["D"], 0.0, places=6)
        conc = {"a": {"r1": 0.01, "r2": 20.0, "r3": 20.0},
                "b": {"r1": 20.0, "r2": 0.01, "r3": 20.0}}
        out = differentiation_index(conc)
        self.assertGreater(out["per_cell"]["a"]["D"], 0.2)
        self.assertEqual(out["per_cell"]["a"]["best_requirement"], "r1")
        self.assertGreater(out["mean_D"], 0.2)

    def test_one_trick_terrible_cell_exposed_by_mean_q(self):
        # Highly 'differentiated' but absolutely incompetent: D is
        # high, mean_q is low — the apparatus forces both readings.
        out = differentiation_index(
            {"bad": {"r1": 5.0, "r2": 50.0, "r3": 50.0},
             "good": {"r1": 0.05, "r2": 0.06, "r3": 0.05}})
        self.assertGreater(out["per_cell"]["bad"]["D"], 0.1)
        self.assertLess(out["per_cell"]["bad"]["mean_q"],
                        out["per_cell"]["good"]["mean_q"] * 0.2)

    def test_unknown_stays_unknown(self):
        out = differentiation_index({"a": {"r1": 0.1, "r2": None},
                                     "b": {"r1": 0.2, "r2": 0.3}})
        self.assertIsNone(out["per_cell"]["a"]["D"])


if __name__ == "__main__":
    unittest.main()
