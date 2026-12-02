"""Expertise directory (brainos.cognition.directory, doc 103) and the G5
whom-to-ask fixture."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))

from brainos.cognition.directory import Directory  # noqa: E402


class DirectoryTest(unittest.TestCase):
    def test_unknown_is_prior_not_perfect(self):
        d = Directory(prior_error=0.4)
        self.assertEqual(d.estimate("t", "x"), (0.4, 0))
        self.assertEqual(d.score("t", "x"), -math.inf)   # tried first

    def test_untried_candidates_explored_before_exploiting(self):
        d = Directory(seed=1)
        d.record("t", "a", 0.3)
        self.assertEqual(d.choose("t", ["a", "b"]), "b")

    def test_learns_expert_from_verified_outcomes(self):
        d = Directory(explore=0.1, gamma=0.9, seed=2)
        cells = ["a", "b", "c"]
        for _ in range(30):
            c = d.choose("t", cells)
            d.record("t", c, 0.02 if c == "b" else 0.3)
        self.assertEqual(d.expert("t", cells), "b")

    def test_revises_when_competence_changes(self):
        d = Directory(explore=0.1, gamma=0.9, seed=3)
        cells = ["a", "b", "c"]
        for _ in range(40):
            c = d.choose("t", cells)
            d.record("t", c, 0.02 if c == "a" else 0.3)
        self.assertEqual(d.expert("t", cells), "a")
        for _ in range(80):                      # a loses it, c gains it
            c = d.choose("t", cells)
            d.record("t", c, 0.02 if c == "c" else 0.3)
        self.assertEqual(d.expert("t", cells), "c")

    def test_contexts_are_independent(self):
        d = Directory()
        d.record("t1", "a", 0.0)
        self.assertEqual(d.estimate("t2", "a")[1], 0)

    def test_only_offered_candidates_are_chosen(self):
        d = Directory()
        d.record("t", "retired", 0.0)
        for _ in range(5):
            self.assertIn(d.choose("t", ["a", "b"]), ("a", "b"))
        self.assertIsNone(d.choose("t", []))

    def test_rejects_unverifiable_error(self):
        d = Directory()
        for bad in (float("nan"), -1, float("inf"), "0.1"):
            with self.assertRaises(ValueError):
                d.record("t", "a", bad)


class FixtureTest(unittest.TestCase):
    def test_small_run_conserves_and_is_deterministic(self):
        import communication_directory as F
        args = ["--seeds", "1", "--first-seed", "11",
                "--arms", "directory,broadcast"]
        r1, r2 = F.main(args), F.main(args)
        key = lambda r: [(x["arm"], x["err"], x["flops"]) for x in r["rows"]]
        self.assertEqual(key(r1), key(r2))
        for row in r1["rows"]:
            self.assertTrue(row["audit_balanced"])
        by = {x["arm"]: x for x in r1["rows"]}
        # broadcast asks five cells, so it pays about five times as much
        self.assertGreater(by["broadcast"]["flops"][0],
                           4 * by["random"]["flops"][0])


if __name__ == "__main__":
    unittest.main()
