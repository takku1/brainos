"""Forest gates: learning, discovery, promotion discipline, budgets."""
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority
from brainos.kernel.contracts import Refused
from brainos.ecology.forest import Forest, run_arm
from brainos.ecology.nets import TinyNet
from brainos.kernel.resources import Budgets
from brainos.ecology.seasons import Seasons, QUAL_SEEDS, MEASURE_SEEDS
from brainos.kernel.store import Store


def tmpdb(name):
    return str(Path(tempfile.mkdtemp()) / name)


class NetTest(unittest.TestCase):
    def test_net_learns(self):
        s = Seasons(n_train=60, n_qual=20)
        train, _ = s.train_block("stationary", 11)
        net = TinyNet("t", 4, 6, 3)
        before = net.evaluate(train)["mse"]
        net.train(train, 20, 0.1)
        self.assertLess(net.evaluate(train)["mse"], before * 0.7)

    def test_masks_differentiate_with_training(self):
        s = Seasons(n_train=60, n_qual=20)
        train, _ = s.train_block("g1-season", 11)
        net = TinyNet("m", 4, 4, 5)
        net.train(train, 10, 0.05)
        g = net.gains()
        self.assertTrue(all(0.0 < v < 1.0 for v in g))
        self.assertGreater(max(g) - min(g), 0.0)


class GateTest(unittest.TestCase):
    def test_regression_holds_old_weights(self):
        store = Store(tmpdb("g.db"))
        auth = Authority(store)
        bud = Budgets(store)
        bid = bud.create("operator", {"flops": 10 ** 9})
        f = Forest(store, auth, bud, bid, "operator", n_nets=1,
                   hidden=3, arm="C")
        net = f.nets[0]
        net.experience = 10 ** 6  # not young: no canopy allowance
        before = net.snapshot()
        # pure noise cannot be learned: fit train noise all you like,
        # a genuinely held-back probe must not improve.
        import random
        rng = random.Random(0)
        noise = [([rng.uniform(-1, 1)] * 4, rng.gauss(0, 5)) for _ in range(30)]
        probe = [([rng.uniform(-1, 1)] * 4, rng.gauss(0, 5)) for _ in range(30)]
        f.epochs = 30
        delta, promoted, ran = f._train_slot(net, noise, probe)
        self.assertFalse(promoted)
        self.assertEqual(net.snapshot()["w1"], before["w1"])
        store.close()

    def test_budget_exhaustion_skips_slot(self):
        store = Store(tmpdb("b.db"))
        auth = Authority(store)
        bud = Budgets(store)
        bid = bud.create("operator", {"flops": 10})
        f = Forest(store, auth, bud, bid, "operator", n_nets=1,
                   hidden=6, arm="C")
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        # governed skip, never a crash: slot refused, weights untouched
        before = f.nets[0].snapshot()
        delta, promoted, ran = f._train_slot(f.nets[0], train, probe)
        self.assertFalse(promoted)
        self.assertEqual(f.nets[0].snapshot()["w1"], before["w1"])
        store.close()

    def test_qual_seeds_sealed(self):
        s = Seasons()
        for q in QUAL_SEEDS:
            with self.assertRaises(ValueError):
                s.train_block("stationary", q)


class EmergenceTest(unittest.TestCase):
    def test_metrics_and_ensemble_bound(self):
        out = run_arm("F0", train_seeds=(11,), tmpdir=tempfile.mkdtemp(),
                      capacity=10 ** 9)
        forest = out["forest"]
        qual = forest.seasons.qual_set("stationary", 501)  # MEASURE, not QUAL
        m = forest.emergence(qual)
        self.assertLessEqual(m["routed_ensemble"], m["best_solo"])
        self.assertEqual(len(m["masks"]), 8)
        out["store"].verify()
        out["store"].close()


if __name__ == "__main__":
    unittest.main()
