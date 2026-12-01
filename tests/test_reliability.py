"""Epistemic reliability primitives (doc 77) + fixture mechanics."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))

from brainos.cognition import reliability as R  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402


class ClaimTest(unittest.TestCase):
    def test_copying_never_upgrades(self):
        c = R.claim("hypothesis", "x causes y", "n1")
        for i in range(500):
            c = R.propagate(c, "n%d" % (i + 2))
        self.assertEqual(c["kind"], "hypothesis")
        self.assertEqual(len(c["lineage"]), 501)

    def test_consensus_cannot_verify(self):
        c = R.claim("inference", "x", "n1")
        for g in ("consensus", "self-assessment"):
            with self.assertRaises(Refused):
                R.verify(c, g, {"votes": 500})

    def test_external_grounding_verifies_with_evidence(self):
        c = R.claim("hypothesis", "x", "n1")
        v = R.verify(c, "controlled-experiment", {"run": 1})
        self.assertEqual(v["kind"], "verified")
        with self.assertRaises(Refused):
            R.verify(c, "controlled-experiment", {})

    def test_new_claims_cannot_start_verified(self):
        with self.assertRaises(Refused):
            R.claim("verified", "x", "n1")


class LedgerTest(unittest.TestCase):
    def _fill(self, led, node, p_right, n=60, ctx="A", seed=0):
        rng = random.Random(seed)
        for _ in range(n):
            y = rng.randint(0, 1)
            p = p_right if y == 1 else 1 - p_right
            led.observe_outcome(ctx, y)
            led.record(node, ctx, p, y)

    def test_confidently_wrong_scores_below_zero_and_flags(self):
        led = R.ReliabilityLedger(window=40)
        self._fill(led, "bad", 0.1)
        self.assertLess(led.skill("bad", "A"), 0)
        self.assertTrue(led.flagged("bad", "A"))
        self.assertEqual(led.weight("bad", "A"), 0.0)

    def test_good_node_earns_weight_not_flag(self):
        led = R.ReliabilityLedger(window=40)
        self._fill(led, "good", 0.9)
        self.assertGreater(led.weight("good", "A"), 0.5)
        self.assertFalse(led.flagged("good", "A"))

    def test_no_evidence_no_flag(self):
        led = R.ReliabilityLedger(window=40)
        self._fill(led, "x", 0.1, n=10)
        self.assertFalse(led.flagged("x", "A"))

    def test_calibration_error(self):
        led = R.ReliabilityLedger()
        for _ in range(50):
            led.record("over", "A", 0.9, 0)
            led.record("over", "A", 0.9, 1)
        self.assertAlmostEqual(led.calibration_error("over", "A"), 0.4)

    def test_outcome_must_be_verified_binary(self):
        with self.assertRaises(Refused):
            R.ReliabilityLedger().record("n", "A", 0.5, None)


class IndependenceTest(unittest.TestCase):
    def test_effective_n_formula(self):
        nodes = ["n%d" % i for i in range(30)]
        corr = {(a, b): 1.0 if a == b else 0.5
                for a in nodes for b in nodes}
        self.assertAlmostEqual(R.effective_n(nodes, corr),
                               30 / (1 + 29 * 0.5), places=6)

    def test_conditional_correlation_separates_shared_from_independent(self):
        rng = random.Random(3)
        led = R.ReliabilityLedger()
        for _ in range(400):
            y = rng.randint(0, 1)
            shared = rng.gauss(0, 1)
            for k, noise in (("a", shared), ("b", shared),
                             ("c", rng.gauss(0, 1))):
                s = (2 * y - 1) + noise + rng.gauss(0, 0.1)
                led.record(k, "A", 1 / (1 + 2.718 ** (-s)), y)
        corr = R.error_correlation(led, ["a", "b", "c"], "A")
        self.assertGreater(corr[("a", "b")], 0.8)
        self.assertLess(abs(corr[("a", "c")]), 0.2)
        n_eff = R.effective_n(["a", "b", "c"], corr)
        self.assertTrue(1.8 < n_eff < 2.4)


class PoolTest(unittest.TestCase):
    def test_zero_weight_has_no_opinion(self):
        self.assertEqual(R.pool_log_odds({"a": 0.99}, {"a": 0.0}), 0.5)

    def test_weighted_pool_follows_earned_weight(self):
        p = R.pool_log_odds({"a": 0.9, "b": 0.1}, {"a": 1.0, "b": 0.0})
        self.assertGreater(p, 0.85)

    def test_lineage_pool_keeps_ungrouped_nodes(self):
        # A node with no dependency group is its own witness, not dropped.
        probs = {"a": 0.9, "b": 0.9, "c": 0.1}
        w = {"a": 1.0, "b": 1.0, "c": 1.0}
        only_ab = R.lineage_pool(probs, w, {"a": "g1", "b": "g1"})
        self.assertLess(only_ab, 0.7)      # c still votes
        self.assertGreater(only_ab, 0.3)
        self.assertAlmostEqual(R.lineage_pool(probs, w, {}),
                               R.pool_log_odds(probs, w))

    def test_majority_vote_share(self):
        self.assertEqual(R.majority({"a": 0.9, "b": 0.8, "c": 0.1}), 2 / 3)


class FixtureMechanicsTest(unittest.TestCase):
    """Engineering seed only; the 740-747 pool is for the frozen run."""

    def test_runs_and_is_deterministic(self):
        import reliability_fixture as F
        a = F.run("major", 1)
        self.assertEqual(a, F.run("major", 1))
        for arm in F.ARMS:
            self.assertTrue(0 <= a[arm]["acc"] <= 1)

    def test_clean_world_is_mostly_independent(self):
        import reliability_fixture as F
        self.assertGreater(F.run("clean", 1)["n_eff_A"], 5.0)


if __name__ == "__main__":
    unittest.main()
