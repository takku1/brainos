"""Endogenous functional fission: core measurement correctness
(gradient vs finite differences, affinity bounds, lookahead
restores state but keeps expenditure) and the demo controller's
pinned behaviour (divides where division pays, never keeps a
division where it does not)."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.ecology.complement import (lookahead_affinity,  # noqa: E402
                                        task_affinity)
from brainos.ecology.nets import TinyNet  # noqa: E402
import fission_fixture as FX  # noqa: E402


def _data(seed, fn, n=40):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x = [rng.uniform(-1, 1) for _ in range(4)]
        out.append((x, fn(x)))
    return out


class CoreMeasurementTest(unittest.TestCase):
    def test_loss_gradient_matches_finite_difference(self):
        net = TinyNet("n", 4, 3, 7)
        data = _data(1, lambda x: x[0] * x[1] - x[2])
        g = net.loss_gradient(data)
        self.assertEqual(len(g), 4 * 3 + 3 + 3 + 1)
        eps = 1e-5
        # Spot-check w1[1][2] (flat index 1*4+2) and b2 (last).
        for idx, get, put in (
                (6, lambda: net.w1[1][2],
                 lambda v: net.w1[1].__setitem__(2, v)),
                (len(g) - 1, lambda: net.b2,
                 lambda v: setattr(net, "b2", v))):
            base = get()
            put(base + eps)
            up = net.evaluate(data)["mse"]
            put(base - eps)
            dn = net.evaluate(data)["mse"]
            put(base)
            self.assertAlmostEqual(g[idx], (up - dn) / (2 * eps), places=5)

    def test_gradient_measurement_is_charged(self):
        net = TinyNet("n", 4, 3, 7)
        before = net.flops
        net.loss_gradient(_data(1, lambda x: x[0]))
        self.assertEqual(net.flops - before, 40 * net.n_params())

    def test_task_affinity_bounds(self):
        a = task_affinity({"p": [1.0, 2.0], "q": [2.0, 4.0],
                           "r": [-1.0, -2.0], "z": [0.0, 0.0]})
        self.assertAlmostEqual(a["pairs"][("p", "q")], 1.0)
        self.assertAlmostEqual(a["pairs"][("p", "r")], -1.0)
        self.assertEqual(a["pairs"][("p", "z")], 0.0)
        self.assertAlmostEqual(a["min_value"], -1.0)

    def test_lookahead_restores_weights_keeps_expenditure(self):
        net = TinyNet("n", 4, 3, 7)
        snap = net.snapshot()
        before = net.flops
        aff = lookahead_affinity(
            net, {"A": _data(1, lambda x: x[0]),
                  "B": _data(2, lambda x: -x[0])}, 0.05)
        self.assertEqual(net.w1, snap["w1"])
        self.assertEqual(net.mask, snap["mask"])
        self.assertGreater(net.flops, before)
        # Opposite targets: a step on one must hurt the other.
        self.assertLess(aff["min_transfer"], 0.0)


class FissionControllerTest(unittest.TestCase):
    def test_partition_two_labels(self):
        self.assertEqual(FX.partition({("A", "B"): -1.0,
                                       ("B", "A"): -1.0}, ["A", "B"]),
                         (("A",), ("B",)))

    def test_partition_groups_compatible_labels(self):
        t = {("A", "B"): 0.9, ("B", "A"): 0.9, ("A", "C"): -1.0,
             ("C", "A"): -1.0, ("B", "C"): -0.8, ("C", "B"): -0.8}
        self.assertEqual(FX.partition(t, ["A", "B", "C"]),
                         (("A", "B"), ("C",)))

    def test_divides_where_division_pays(self):
        g = FX.run("G", "separable", "ample", 610)
        f = FX.run("F", "separable", "ample", 610)
        self.assertTrue(f["divided"])
        self.assertLess(f["combined_mse"], 0.5 * g["combined_mse"])
        # Trial compute is charged, never hidden.
        self.assertGreater(f["flops"], g["flops"])

    def test_never_keeps_division_where_it_does_not_pay(self):
        for family in ("homogeneous", "entangled"):
            f = FX.run("F", family, "scarce", 610)
            self.assertFalse(f["divided"], family)
            self.assertTrue(all(not t["accepted"] for t in f["trials"]))


if __name__ == "__main__":
    unittest.main()
