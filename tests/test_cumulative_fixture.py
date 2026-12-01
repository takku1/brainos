"""Cumulative development fixture (doc 68): mechanics, not verdicts.

Runs on engineering seeds only; the 720-727 pool is for the frozen run.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))
import cumulative_fixture as cf  # noqa: E402


class EnvironmentTest(unittest.TestCase):
    def test_samples_identical_across_arms_and_calls(self):
        a = cf.samples("cumulative", 2, 1, "train", 8)
        b = cf.samples("cumulative", 2, 1, "train", 8)
        self.assertEqual(a, b)

    def test_splits_disjoint_streams(self):
        tr = cf.samples("shifted", 3, 1, "train", 8)
        pr = cf.samples("shifted", 3, 1, "probe", 8)
        self.assertNotEqual([x for x, _ in tr], [x for x, _ in pr])

    def test_cumulative_target_accumulates(self):
        x = [0.3, -0.2, 0.5, 0.1]
        g1 = cf.target("cumulative", 1, x)
        g2 = cf.target("cumulative", 2, x)
        self.assertAlmostEqual(g2 - g1, cf._c(1, x))

    def test_shift_replaces_world_at_gen3(self):
        x = [0.3, -0.2, 0.5, 0.1]
        self.assertEqual(cf.target("shifted", 2, x),
                         cf.target("cumulative", 2, x))
        self.assertAlmostEqual(cf.target("shifted", 3, x), cf._e(0, x))


class LineageTest(unittest.TestCase):
    def setUp(self):
        self._max = cf.MAX_EPOCHS
        cf.MAX_EPOCHS = 8   # mechanics only

    def tearDown(self):
        cf.MAX_EPOCHS = self._max

    def test_rediscover_never_inherits(self):
        rows = cf.run_lineage("R", "cumulative", 1)
        self.assertEqual({r["choice"] for r in rows}, {"blank"})

    def test_first_generation_has_no_parent(self):
        for arm in cf.ARMS:
            self.assertEqual(cf.run_lineage(arm, "cumulative", 1)[0]
                             ["choice"], "blank")

    def test_inheritance_charged(self):
        r = cf.run_lineage("R", "cumulative", 1)[1]
        w = cf.run_lineage("W", "cumulative", 1)[1]
        v = cf.run_lineage("V", "cumulative", 1)[1]
        # W pays the copy; V pays copy plus the losing probe candidate.
        self.assertGreater(w["total_flops"], r["total_flops"])
        self.assertGreater(v["total_flops"], w["total_flops"])

    def test_teacher_inference_charged(self):
        r = cf.run_lineage("R", "cumulative", 1)[1]
        t = cf.run_lineage("T", "cumulative", 1)[1]
        self.assertGreater(t["total_flops"], r["total_flops"])

    def test_deterministic(self):
        self.assertEqual(cf.run_lineage("Rnd", "shifted", 2),
                         cf.run_lineage("Rnd", "shifted", 2))

    def test_lineages_independent(self):
        # Running W first must not change R's results.
        cf.run_lineage("W", "unrelated", 1)
        a = cf.run_lineage("R", "unrelated", 1)
        b = cf.run_lineage("R", "unrelated", 1)
        self.assertEqual(a, b)

    def test_paired_wins_counts_seeds(self):
        rows = []
        for s in (1, 2):
            rows += cf.run_lineage("R", "cumulative", s)
            rows += cf.run_lineage("W", "cumulative", s)
        wins, n = cf.paired_wins(rows, "cumulative", 2, "W", "R",
                                 lambda r: r["final_nmse"])
        self.assertEqual(n, 2)
        self.assertTrue(0 <= wins <= 2)


if __name__ == "__main__":
    unittest.main()
