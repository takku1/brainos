"""Smoke checks for the docs 136-138 research fixtures (H1-H4, H3/H3.1,
harmonic line). They had no tests, so a change in src could break them
silently. These run tiny worlds only: they check that each fixture still
imports and executes, never its frozen results (results/* are not
regenerated or compared here)."""
import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

FIXTURES = ("composition_fixture", "coordination_fixture",
            "coordination_ablation_fixture", "organizational_memory_fixture",
            "temporal_coordination_fixture", "decentral_coordination_fixture",
            "harmonic_coupling_fixture", "emergent_hub_fixture")

try:
    import numpy  # noqa: F401
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False


@unittest.skipUnless(HAVE_NUMPY, "research fixtures need the [research] extra")
class ResearchFixtureSmoke(unittest.TestCase):
    def test_all_import_with_entry_points(self):
        for name in FIXTURES:
            m = importlib.import_module(name)
            self.assertTrue(callable(getattr(m, "main", None)), name)

    def _short(self, mod, fn):
        saved = mod.T_SIM
        mod.T_SIM = 200
        try:
            return fn()
        finally:
            mod.T_SIM = saved

    def test_temporal_runs_every_arm(self):
        m = importlib.import_module("temporal_coordination_fixture")
        env, seed, out = self._short(m, lambda: m.run(("concurrent", 7000, False)))
        self.assertEqual(set(k.split("|")[0] for k in out), set(m.GRID))
        for r in out.values():
            self.assertTrue(0.0 <= r["utility"] <= 1.0)

    def test_decentral_runs_every_arm(self):
        m = importlib.import_module("decentral_coordination_fixture")
        env_name = next(iter(m.ENVS))
        env, seed, out = self._short(m, lambda: m.run((env_name, 8000, False)))
        self.assertEqual(set(k.split("|")[0] for k in out), set(m.GRID))

    def test_composition_seed_runs_small(self):
        m = importlib.import_module("composition_fixture")
        out = m.run_seed(1, n_local=100, n_train=300, n_test=100)
        self.assertTrue(out)

    def test_emergent_hub_seed_runs_small(self):
        m = importlib.import_module("emergent_hub_fixture")
        out = m.run_seed(1, epochs=2)
        self.assertEqual(out["seed"], 1)


if __name__ == "__main__":
    unittest.main()
