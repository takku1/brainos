"""Cyber-1a emergence (docs 73-75): AMI correctness, environment
contract, and a pinned developmental outcome."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.ecology.complement import adjusted_mutual_info as ami  # noqa: E402
import cyber1_env as ENV  # noqa: E402
import emergence_fixture as FX  # noqa: E402


class AMITest(unittest.TestCase):
    def test_identity_relabeling_and_chance(self):
        a = {i: i % 3 for i in range(12)}
        self.assertAlmostEqual(ami(a, a), 1.0)
        self.assertAlmostEqual(ami(a, {i: (i % 3 + 1) % 3
                                       for i in range(12)}), 1.0)
        rs = [ami(a, {i: random.Random(s * 100 + i).randrange(3)
                      for i in range(12)}) for s in range(200)]
        self.assertLess(abs(sum(rs) / len(rs)), 0.03)

    def test_known_value(self):
        self.assertAlmostEqual(
            ami({"a": 0, "b": 0, "c": 1, "d": 1},
                {"a": 0, "b": 1, "c": 0, "d": 1}), -0.5)

    def test_mismatched_items_refused(self):
        with self.assertRaises(ValueError):
            ami({"a": 0}, {"b": 0})


class EnvironmentTest(unittest.TestCase):
    def test_deterministic_partial_and_reference_maps_complete(self):
        a = ENV.samples("phishing", 30, 1, "k")
        self.assertEqual(a, ENV.samples("phishing", 30, 1, "k"))
        self.assertTrue(all(len(x) == ENV.N_IN for x, _ in a))
        many = ENV.samples("ransomware", 400, 2, "k")
        self.assertTrue(any(x[8] == x[9] == x[10] == 0.0
                            for x, _ in many))     # missing source
        self.assertEqual(set(ENV.LATENT), set(ENV.TECHNIQUES))
        self.assertEqual(set(ENV.HUMAN), set(ENV.TECHNIQUES))


class EmergenceTest(unittest.TestCase):
    def test_developmental_organization_tracks_latent_and_pays(self):
        mono = FX.run("MONO", 800)
        dev = FX.run("DEV", 800)
        self.assertGreater(dev["n_cells"], 1)
        self.assertGreater(dev["ami_latent"], 0.3)
        self.assertLess(dev["combined_mse"], mono["combined_mse"])
        self.assertGreater(dev["flops"], mono["flops"])  # priced


if __name__ == "__main__":
    unittest.main()
