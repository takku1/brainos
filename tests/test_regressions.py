"""P2 regression tests for accepted optimizations (doc 49 s4):
pearson/fsum numerics, TinyNet deterministic training equivalence,
scheduler deterministic trace. No bit-identity is claimed for fsum
beyond the tolerances asserted here."""
import math
import tempfile
import unittest
from pathlib import Path

from brainos.ecology.cell import Cell
from brainos.ecology.complement import pearson
from brainos.ecology.nets import TinyNet
from brainos.kernel.resources import Budgets
from brainos.ecology.scheduler import Scheduler
from brainos.kernel.store import Store


def _pearson_legacy(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((v - ma) ** 2 for v in a)
    vb = sum((v - mb) ** 2 for v in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


class TestRegressions(unittest.TestCase):
    def test_pearson_matches_legacy_within_tolerance(self):
        a = [0.1 * i - 3 for i in range(50)]
        b = [((i * 7) % 13) - 6 + 0.05 * i for i in range(50)]
        self.assertAlmostEqual(pearson(a, b), _pearson_legacy(a, b),
                               places=12)

    def test_tinynet_training_deterministic(self):
        data = [([0.1 * k, 0.2, -0.1, 0.3], 0.5 - 0.1 * k)
                for k in range(8)]
        losses = []
        for _ in range(2):
            n = TinyNet("t", 4, 6, 42)
            losses.append(n.train(data, 5, 0.05))
        self.assertEqual(losses[0], losses[1])
        self.assertLess(losses[0], 1.0)

    def test_tinynet_gain_cache_matches_uncached_math(self):
        # After training, predictions must equal a recomputation
        # using current gains (the cache only skips recomputation).
        data = [([0.3, -0.2, 0.1, 0.4], 0.2)] * 6
        n = TinyNet("t", 4, 4, 3)
        n.train(data, 3, 0.05)
        g = n.gains()
        self.assertEqual(n.predict(data[0][0]),
                         n._forward(data[0][0], gains=g)[0])


    def test_scheduler_deterministic_trace(self):
        # Queued-set optimization must not change scheduling outcomes:
        # same fake clock + seeded sunlight -> identical tick trace.
        traces = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as d:
                store = Store(str(Path(d) / "s.db"))
                now = [0.0]
                budgets = Budgets(store)
                bid = budgets.create("operator", {"flops": 10 ** 6})
                from brainos.ecology.valuation import ThompsonSunlight
                import random as _r
                sched = Scheduler(store, budgets, bid, "operator",
                                  clock=lambda: now[0],
                                  sunlight=ThompsonSunlight(_r.Random(7)))
                for i, period in enumerate((1.0, 2.0, 3.0)):
                    sched.add_cell(Cell("c%d" % i, period))
                trace = []
                for step in range(6):
                    now[0] = float(step)
                    trace.append(tuple(sched.step(slots=2)))
                traces.append(trace)
                store.close()
        self.assertEqual(traces[0], traces[1])
        self.assertTrue(any(traces[0]))


if __name__ == "__main__":
    unittest.main()
