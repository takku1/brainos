"""Task C split feasibility and exact label checks for small-table probes."""
import itertools
import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

HAS_TORCH = importlib.util.find_spec("torch") is not None
if HAS_TORCH:
    import numpy as np
    from spiral_bench import data as D


@unittest.skipUnless(HAS_TORCH, "torch not installed")
class PointerTests(unittest.TestCase):
    def tearDown(self):
        D.configure_pointer(10)

    def test_exhausted_probe_split_fails_instead_of_hanging(self):
        D.configure_pointer(5)
        hashes = set()
        for seed in (7003, 9003):
            _, h = D.pointer_test_sets(seed, 64)
            hashes |= h
        self.assertEqual(len(hashes), 24)
        with self.assertRaisesRegex(ValueError, "No training cycles remain"):
            D.sample_pointer_train(np.random.default_rng(2), 4, hashes)

    def test_one_remaining_cycle_is_sampled_with_correct_labels(self):
        D.configure_pointer(5)
        tables = []
        for tail in itertools.permutations(range(1, 5)):
            order = np.array((0,) + tail)
            f = np.empty(5, np.int64)
            f[order] = np.roll(order, -1)
            tables.append(f)
        exclude = {D._table_hash(f) for f in tables[1:]}
        ks = np.arange(1, 33)
        b = D.gen_pointer(np.random.default_rng(3), len(ks), ks, exclude)
        for i, (start, k) in enumerate(zip(b.meta["start"], ks)):
            np.testing.assert_array_equal(b.meta["f"][i], tables[0])
            answer = start
            for _ in range(k):
                answer = tables[0][answer]
            self.assertEqual(b.y[i].item(), answer)

    def test_invalid_sizes_leave_configuration_unchanged(self):
        for n in (0, 1, 129, True, 5.0):
            with self.assertRaises(ValueError):
                D.configure_pointer(n)
        self.assertEqual(D.C_N, 10)

    def test_diagnostic_split_and_hold_encoding(self):
        from spiral_bench.probe import split_tables, inputs
        train, val = split_tables(8)
        train_hashes = {D._table_hash(f) for f in train}
        val_hashes = {D._table_hash(f) for f in val}
        self.assertFalse(train_hashes & val_hashes)
        self.assertEqual(len(train_hashes | val_hashes), 5040)
        starts = np.arange(8)
        tables = val[:8]
        x, y = inputs(tables, starts, 32)
        self.assertTrue((x[0, :, -1] == 1).all())
        self.assertTrue((x[1:, :, -1] == 0).all())
        np.testing.assert_array_equal(x[0, :, 64:72].argmax(-1), starts)
        np.testing.assert_array_equal(y, tables[np.arange(8), starts])
        np.testing.assert_array_equal(x[0, :, :-1], x[-1, :, :-1])

    def test_multihop_labels_and_flags(self):
        from spiral_bench.probe import inputs
        f = np.array([[1, 2, 3, 4, 0]] * 5)
        starts = np.arange(5)
        for hops in (1, 2, 3, 4, 5, 7):
            x, y = inputs(f, starts, 9, hops)
            np.testing.assert_array_equal(y, (starts + hops) % 5)
            self.assertTrue((x[:hops, :, -1] == 1).all())
            self.assertTrue((x[hops:, :, -1] == 0).all())
        for hops in (0, 10):
            with self.assertRaises(ValueError):
                inputs(f, starts, 9, hops)
