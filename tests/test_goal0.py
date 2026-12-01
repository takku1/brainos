"""Goal-0 v1.1/v1.2 mechanics (docs 37+46+47): seals, calibration
artifact integrity, arm mappings, ceilings, paired scoring."""
import tempfile
import unittest
from pathlib import Path

from brainos.ecology.complement import pearson
from brainos.experiments.goal0 import (CEILING, INVEST_CAP, action_value,
                           features_of, fit_calibration,
                           generate_episode, load_calibration,
                           run_episode, run_evaluation,
                           write_calibration)


class TestGoal0(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cal = fit_calibration()

    def test_sealed_seeds_refused(self):
        for s in (9021, 9022):
            with self.assertRaises(ValueError):
                generate_episode("quiet", s)

    def test_episode_deterministic_and_shaped(self):
        a1, o1 = generate_episode("shift", 31)
        a2, o2 = generate_episode("shift", 31)
        self.assertEqual((a1, o1), (a2, o2))
        self.assertEqual(len(a1), 100)
        # level shift is present in the actual series
        self.assertGreater(sum(a1[50:]) / 50, sum(a1[:25]) / 25 + 10)

    def test_features_never_see_cause(self):
        f = features_of(*generate_episode("over-capacity", 33))
        self.assertGreater(f["wilson_exceed"], 0.5)
        self.assertIn("probe_gain", f)

    def test_g1_quiet_does_nothing(self):
        r = run_episode("quiet", 40, "G1", self.cal)
        self.assertEqual(r["resolution"], "do-nothing")
        self.assertFalse(r["negative_control_fail"])

    def test_ceilings_hold_for_all_arms(self):
        for arm in ("G0-none", "G0-scheduled", "G1", "G2", "D1", "Random"):
            r = run_episode("shift", 41, arm, self.cal)
            self.assertLessEqual(r["spend"], CEILING + 4000, arm)
            self.assertLessEqual(r["invest_spend"], INVEST_CAP, arm)

    def test_g2_requires_calibration(self):
        with self.assertRaises(ValueError):
            run_episode("shift", 42, "G2", None)

    def test_g2_unknown_defers_not_trains(self):
        # unidentifiable challenge: defer/none is correct, training fails
        rs = [run_episode("unidentifiable", s, "G2", self.cal)
              for s in range(50, 60)]
        self.assertTrue(all(r["resolution"] != "train" for r in rs))

    def test_action_value_units(self):
        post = {"stale-capability": 1.0}
        v, b = action_value(post, "train")
        self.assertEqual(b, 1.0)
        self.assertEqual(v, 2500 - 2000)  # W*B - C, flop-equivalents

    def test_calibration_artifact_roundtrip_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                load_calibration(d)
            write_calibration(d)
            cal = load_calibration(d)
            self.assertIn("stale-capability", cal["causes"])
            p = Path(d) / "calibration.json"
            p.write_text(p.read_text().replace("0.5", "0.9", 1))
            with self.assertRaises(ValueError):
                load_calibration(d)

    def test_evaluation_paired_and_primary_denominator(self):
        rep = run_evaluation(self.cal, seeds=range(31, 47))
        s = rep["summary"]
        self.assertEqual(s["G2"]["n"], 16)
        self.assertEqual(s["G2"]["n_primary"], 12)  # 6/8 cells clean
        self.assertIn("G2-minus-G1", rep["paired"])
        # negative controls: scheduled training must be caught
        self.assertGreater(s["G0-scheduled"]["negative_control_fails"], 0)


class TestComplementFix(unittest.TestCase):
    def test_pearson_length_mismatch_raises(self):
        with self.assertRaises(ValueError):
            pearson([1, 2], [1])

    def test_pearson_controls(self):
        self.assertAlmostEqual(pearson([1, 2, 3], [1, 2, 3]), 1.0)
        self.assertAlmostEqual(pearson([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertEqual(pearson([1, 1, 1], [1, 2, 3]), 0.0)


if __name__ == "__main__":
    unittest.main()
