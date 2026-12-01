"""Critical inheritance (docs 84/85): core primitive + fixture mechanics."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))

from brainos.ecology.inheritance import critical_adopt  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402


class Toy:
    def __init__(self, err, rate):
        self.err, self.rate, self.flops = err, rate, 0

    def step(self):
        self.err *= self.rate
        self.flops += 10


class CriticalAdoptTest(unittest.TestCase):
    def _run(self, copy, thr=0.5):
        return critical_adopt(copy, lambda: Toy(1.0, 0.9),
                              lambda n: n.step(), lambda n: n.err,
                              check_after=2, stall_threshold=thr,
                              cost=lambda n: n.flops)

    def test_progressing_copy_is_kept_without_blank_cost(self):
        copy = Toy(0.4, 0.9)
        kept, rec = self._run(copy)
        self.assertIs(kept, copy)
        self.assertEqual(rec["choice"], "inherit")
        self.assertEqual(rec["discarded_cost"], 0)
        self.assertEqual(rec["steps_used"], 2)

    def test_stalled_copy_is_reset_and_its_spend_kept(self):
        copy = Toy(2.0, 1.0)              # stale: does not improve
        kept, rec = self._run(copy)
        self.assertIsNot(kept, copy)
        self.assertEqual(rec["choice"], "reset")
        self.assertEqual(rec["discarded_cost"], 20)   # conservation

    def test_no_predecessor_starts_blank_unchecked(self):
        kept, rec = self._run(None)
        self.assertEqual(rec["choice"], "blank")
        self.assertFalse(rec["checked"])

    def test_check_needs_at_least_one_step(self):
        with self.assertRaises(Refused):
            critical_adopt(Toy(1, 1), lambda: Toy(1, 1), lambda n: None,
                           lambda n: 0, check_after=0, stall_threshold=1)


class FixtureMechanicsTest(unittest.TestCase):
    """Engineering seed only; 760-767 is the frozen pool."""

    def setUp(self):
        import cumulative_fixture as cf
        self.cf = cf
        self._max = cf.MAX_EPOCHS
        cf.MAX_EPOCHS = 6

    def tearDown(self):
        self.cf.MAX_EPOCHS = self._max

    def test_frozen_inheritance_keeps_hidden_layer(self):
        import critical_inheritance_fixture as F
        rows = F.run_lineage("F", "cumulative", 1)
        self.assertEqual([r["choice"] for r in rows],
                         ["blank", "inherit", "inherit", "inherit"])
        net, _ = F.run_generation("F", "cumulative", 2, 1,
                                  F.run_generation("R", "cumulative", 1,
                                                   1, None)[0])
        before = [list(r) for r in net.net.w1]
        net.train(self.cf.samples("cumulative", 2, 1, "train", 8), 2, 0.2)
        self.assertEqual(before, net.net.w1)

    def test_deterministic_and_charged(self):
        import critical_inheritance_fixture as F
        a = F.run_lineage("CF", "shifted", 1)
        self.assertEqual(a, F.run_lineage("CF", "shifted", 1))
        r = F.run_lineage("R", "shifted", 1)
        self.assertGreater(a[1]["total_flops"], 0)
        self.assertEqual(len(a), len(r))


if __name__ == "__main__":
    unittest.main()
