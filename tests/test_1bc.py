"""1B-C regressions: control environments, asymmetry harness.

QUAL 903/904 never touched. Analytic bounds are computed from the
drawn samples, not from trained nets, so these are fast and exact.
"""
import math
import unittest

from brainos.ecology.controls import ENVS, Irrelevant, Product, mask_data
from brainos.ecology.seasons import QUAL_SEEDS


def mean(xs):
    return sum(xs) / len(xs)


def corr(a, b):
    n = len(a)
    ma, mb = mean(a), mean(b)
    va = sum((v - ma) ** 2 for v in a)
    vb = sum((v - mb) ** 2 for v in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


class AnalyticBoundsTest(unittest.TestCase):
    def test_product_solo_bound(self):
        # E[y|x1] = 0: constant-0 predictor pays Var(x1*x2) + noise^2.
        env = Product(n_qual=5000)
        q = env.qual_set(501)
        mse0 = mean([t * t for _, t in q])
        self.assertGreater(mse0, 0.09)
        self.assertLess(mse0, 0.14)
        self.assertAlmostEqual(env.SOLO_MSE, 1.0 / 9.0)

    def test_irrelevant_is_unit_variance(self):
        env = Irrelevant(n_qual=5000)
        q = env.qual_set(501)
        mse0 = mean([t * t for _, t in q])
        self.assertGreater(mse0, 0.90)
        self.assertLess(mse0, 1.10)

    def test_overlap_cross_view_correlation(self):
        from brainos.ecology.controls import Overlap
        env = Overlap(n_qual=2000)
        q = env.qual_set(502)
        r = corr([x[0] for x, _ in q], [x[2] for x, _ in q])
        self.assertGreater(r, 0.55)
        self.assertLess(r, 0.85)

    def test_views_split_information(self):
        env = Product()
        train, _ = env.train_block("main", 21)
        a = env.solo_view(train, "A")
        b = env.solo_view(train, "B")
        # A keeps x0,x1 and zeroes x2,x3; B the mirror.
        self.assertTrue(all(x[2] == 0.0 and x[3] == 0.0 for x, _ in a))
        self.assertTrue(all(x[0] == 0.0 and x[1] == 0.0 for x, _ in b))
        self.assertTrue(all(x[1] != 0.0 for x, _ in a))

    def test_all_envs_seal_qual_and_reproduce(self):
        for name, cls in ENVS.items():
            env = cls()
            for q in QUAL_SEEDS:
                with self.assertRaises(ValueError, msg=name):
                    env.train_block("main", q)
            d1, p1 = env.train_block("main", 21)
            d2, p2 = env.train_block("main", 21)
            self.assertEqual(d1, d2, msg=name)
            d3, _ = env.train_block("main", 21, salt=1)
            self.assertNotEqual(d1, d3, msg=name)


class ThreeComplementaritiesTest(unittest.TestCase):
    def test_product_control_separates_routing_from_composition(self):
        # Analytic product control: solos predict 0 (MSE 1/9), joint
        # reaches the noise floor. Routing captures nothing;
        # composition captures everything. Same gap, same scale.
        from brainos.ecology.complement import (compositional_index,
                                        developmental_index,
                                        routing_index)
        solo, noise, oracle = 1.0 / 9.0 + 0.0025, 0.0025, 0.0025
        self.assertAlmostEqual(routing_index(solo, solo, oracle), 0.0)
        self.assertAlmostEqual(compositional_index(solo, noise, oracle),
                               1.0)
        # teaching halfway: student closes half the gap alone
        taught = (solo + oracle) / 2
        self.assertAlmostEqual(developmental_index(solo, taught, oracle),
                               0.5)
        # degenerate: no oracle gap -> all read 0, never divide by zero
        self.assertEqual(routing_index(1.0, 1.0, 1.0), 0.0)
        self.assertEqual(compositional_index(1.0, 0.5, 1.0), 0.0)
        self.assertEqual(developmental_index(1.0, 0.5, 1.0), 0.0)


class HarnessTest(unittest.TestCase):
    def _forest(self, **kw):
        import tempfile
        from pathlib import Path
        from brainos.kernel.authority import Authority
        from brainos.ecology.controls import Product
        from brainos.ecology.forest import Forest
        from brainos.kernel.resources import Budgets
        from brainos.kernel.store import Store
        store = Store(str(Path(tempfile.mkdtemp()) / "c.db"))
        auth = Authority(store)
        bud = Budgets(store)
        bid = bud.create("operator", {"flops": 10 ** 9})
        kw.setdefault("seasons", Product())
        kw.setdefault("hidden", 4)
        f = Forest(store, auth, bud, bid, "operator", seed=5,
                   n_nets=4, arm="F0", edge_mode="none", **kw)
        return f, store

    def test_injectable_seasons(self):
        from brainos.ecology.seasons import Seasons
        f, store = self._forest()
        self.assertEqual(f.seasons.name, "product")
        f.run_cycle("main", 21)
        self.assertGreater(sum(f.slot_counts.values()), 0)
        store.close()

    def test_hidden_list(self):
        f, store = self._forest(hidden=[3, 3, 9, 9])
        self.assertEqual([n.n_hidden for n in f.nets], [3, 3, 9, 9])
        self.assertEqual(f.by_id["n2"].n_params(),
                         4 * 9 + 2 * 9 + 1 + 4)
        store.close()

    def test_custom_cycle_trainees_subset(self):
        f, store = self._forest()
        env = f.seasons
        train, probe = env.train_block("main", 21)
        f.run_custom_cycle(train, probe, trainees=["n0", "n1"])
        self.assertGreater(f.slot_counts["n0"], 0)
        self.assertGreater(f.slot_counts["n1"], 0)
        self.assertEqual(f.slot_counts["n2"], 0)
        self.assertEqual(f.slot_counts["n3"], 0)
        store.close()

    def test_b1_identical_histories_even_profiles(self):
        # Same block for all nets: probe profiles match up to init noise,
        # and repeated identical cycles keep every net eligible.
        f, store = self._forest()
        env = f.seasons
        for salt in range(3):
            train, probe = env.train_block("main", 21, salt=salt)
            f.run_custom_cycle(train, probe, regime="main",
                               trainees=[n.id for n in f.nets])
        self.assertEqual(sum(f.slot_counts.values()), 12)
        store.close()


if __name__ == "__main__":
    unittest.main()
