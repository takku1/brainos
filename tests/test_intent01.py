"""Intent-0.1 gates: attribution reconciles, seals hold, configs
distinct, fresh held-out stays clean."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

import intent01  # noqa: E402
import intent0_env as env  # noqa: E402


def tmpdir():
    return tempfile.mkdtemp()


class AttributionTest(unittest.TestCase):
    def test_categories_reconcile_to_budget(self):
        d = tmpdir()
        arms = intent01.build01(
            d, {"C": None, "D": intent01.CONFIGS["D"]}, 500_000)
        try:
            intent01.run01(arms, ("steady", "surge"), 7, "train",
                           train=True)
            for name, arm in arms.items():
                rep = intent01.attribute(arm.store)
                self.assertEqual(rep["unattributed_events"], 0,
                                 (name, rep))
                self.assertTrue(rep["reconciled"], (name, rep))
        finally:
            intent01._close(arms)

    def test_sealed_train_seed_refuses(self):
        arms = intent01.build01(
            tmpdir(), {"C": None}, 500_000)
        try:
            with self.assertRaises(ValueError):
                intent01.run01(arms, ("steady",), env.SEALED_SEEDS[0],
                               "train", train=True)
        finally:
            intent01._close(arms)


class ProtocolTest(unittest.TestCase):
    def test_fresh_seals_disjoint_and_refused(self):
        # Confirmatory seals are fresh relative to everything
        # Intent-0 ever used or sealed; train_block refuses them.
        self.assertFalse(set(intent01.FRESH_SEALED) & {9001, 9002, 7})
        self.assertTrue(set(intent01.FRESH_SEALED)
                        <= set(env.SEALED_SEEDS))
        for s in intent01.FRESH_SEALED:
            with self.assertRaises(ValueError):
                env.train_block("flash-crowd", s)

    def test_configs_distinct(self):
        cfgs = [intent01.CONFIGS[n] for n in
                ("D", "E-edges", "E-growth", "E-teach", "E-full")]
        self.assertEqual(len(set(cfgs)), 5)

    def test_heldout_trains_nothing_fresh_seal(self):
        arms = intent01.build01(
            tmpdir(), {"D": intent01.CONFIGS["D"]}, 500_000)
        try:
            cycles_before = arms["D"].forest.cycle
            intent01.run01(arms, env.HELDOUT_SCHEDULE,
                           intent01.FRESH_SEALED[0], "heldout",
                           train=False)
            self.assertEqual(arms["D"].forest.cycle, cycles_before)
        finally:
            intent01._close(arms)


if __name__ == "__main__":
    unittest.main()
