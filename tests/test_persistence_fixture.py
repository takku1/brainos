"""Minimal persistence fixture (Track B4, engineering only).

An acquired capability must: survive checkpoint/restore byte-for-byte,
remain available after subsequent operation on another regime
(via restore), and differ functionally from fresh initialization.
A no-retention control (continued training without restore) shows
what forgetting looks like. Engineering seeds 600+ only.
"""
import tempfile
import unittest
from pathlib import Path

from brainos.nets import TinyNet
from brainos.seasons import Seasons
from brainos.store import Store


class TestPersistenceFixture(unittest.TestCase):
    def test_retained_capability_survives(self):
        seasons = Seasons()
        trainA, probeA = seasons.train_block("stationary", 601)
        trainB, _ = seasons.train_block("shifted", 602)
        with tempfile.TemporaryDirectory() as d:
            store = Store(str(Path(d) / "p.db"))
            net = TinyNet("p0", 4, 6, 601)
            fresh_mse = net.evaluate(probeA)["mse"]
            net.train(trainA, 6, 0.05)
            learned_mse = net.evaluate(probeA)["mse"]
            self.assertLess(learned_mse, fresh_mse)  # learning happened
            store.put("checkpoint", "p0", net.snapshot())  # checkpoint
            net.train(trainB, 6, 0.05)               # other-regime work
            net.restore(store.get("checkpoint", "p0"))  # restore
            restored_mse = net.evaluate(probeA)["mse"]
            self.assertEqual(restored_mse, learned_mse)  # byte-exact
            fresh = TinyNet("p1", 4, 6, 601)
            self.assertLess(restored_mse,                       # functional
                            fresh.evaluate(probeA)["mse"])
            # no-retention control: same B-training, no restore
            control = TinyNet("p2", 4, 6, 601)
            control.train(trainA, 6, 0.05)
            control.train(trainB, 6, 0.05)
            self.assertNotEqual(control.evaluate(probeA)["mse"],
                                learned_mse)
            store.close()


if __name__ == "__main__":
    unittest.main()
