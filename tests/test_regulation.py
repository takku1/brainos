"""Developmental regulation v0 (doc 77): each disagreement type is
diagnosed from measurements on a synthetic case whose true type is
known; growth needs G > 0, persistence, affordability and no cheaper
fix; coherent action keeps dissent."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.cognition.regulation import (Regulator, coherent_action,  # noqa: E402
                                          diagnose, growth_value,
                                          propose)

N = 200


def act(p):
    return p > 0.5


def world(seed):
    rng = random.Random(seed)
    xs = [rng.random() for _ in range(N)]
    ctx = ["a" if rng.random() < 0.5 else "b" for _ in range(N)]
    return rng, xs, ctx


class DiagnoseTest(unittest.TestCase):
    def test_conserve_numeric_difference_without_consequence(self):
        rng, xs, _ = world(1)
        y = [1.0 if x > 0.5 else 0.0 for x in xs]
        preds = {"A": [0.9 if v else 0.1 for v in y],
                 "B": [0.8 if v else 0.2 for v in y]}
        self.assertEqual(diagnose(preds, y, act)["diagnosis"], "conserve")

    def test_agree_but_wrong_needs_alternative(self):
        rng, xs, _ = world(2)
        y = [1.0 if x > 0.5 else 0.0 for x in xs]
        preds = {"A": [0.9 if v else 0.1 for v in y[::-1]],
                 "B": [0.8 if v else 0.2 for v in y[::-1]]}
        self.assertEqual(diagnose(preds, y, act)["diagnosis"],
                         "alternative-approach")

    def test_missing_outcomes_seek_information(self):
        rng, xs, _ = world(3)
        y = [x if i % 4 == 0 else None for i, x in enumerate(xs)]
        preds = {"A": xs, "B": [1 - x for x in xs]}
        self.assertEqual(diagnose(preds, y, act)["diagnosis"],
                         "seek-information")

    def test_one_reliable_cell_reweight(self):
        rng, xs, _ = world(4)
        y = xs
        preds = {"A": [x + rng.gauss(0, 0.02) for x in xs],
                 "B": [x + rng.gauss(0, 0.35) for x in xs]}
        self.assertEqual(diagnose(preds, y, act)["diagnosis"], "reweight")

    def test_context_dependent_specialize(self):
        rng, xs, ctx = world(5)
        y = xs
        preds = {"A": [x if c == "a" else 1 - x for x, c in zip(xs, ctx)],
                 "B": [1 - x if c == "a" else x for x, c in zip(xs, ctx)]}
        d = diagnose(preds, y, act, contexts=ctx)
        self.assertEqual(d["diagnosis"], "specialize")
        self.assertEqual(d["evidence"]["context_best"], {"a": "A", "b": "B"})

    def test_everyone_wrong_and_disagreeing_unresolved(self):
        rng, xs, _ = world(6)
        y = xs
        preds = {"A": [rng.random() for _ in xs],
                 "B": [rng.random() for _ in xs]}
        self.assertEqual(diagnose(preds, y, act)["diagnosis"], "unresolved")


class SelectTest(unittest.TestCase):
    def diag(self, kind):
        return {"diagnosis": kind, "evidence": {"reason": kind}}

    def test_growth_value(self):
        self.assertEqual(growth_value(100, 30, 20), 50)

    def test_cheaper_fix_wins_over_spawn(self):
        r = Regulator(persist=1)
        r.observe("k", self.diag("unresolved"))
        c = propose(self.diag("unresolved"), "p", {
            "seek-information": {"benefit": 80, "uncertainty": 10,
                                 "cost_now": 10},
            "spawn-experimental": {"benefit": 100, "uncertainty": 30,
                                   "cost_now": 60, "cost_future": 20}})
        choice, _ = r.select("k", c, available=1000)
        self.assertEqual(choice["operation"], "seek-information")

    def test_spawn_needs_persistence_then_g_positive(self):
        r = Regulator(persist=3)
        est = {"seek-information": {"benefit": 0, "uncertainty": 1,
                                    "cost_now": 10},
               "spawn-experimental": {"benefit": 200, "uncertainty": 50,
                                      "cost_now": 60, "cost_future": 20}}
        d = self.diag("unresolved")
        for i in range(2):
            r.observe("k", d)
            choice, reason = r.select("k", propose(d, "p", est), 1000)
            self.assertIsNone(choice)
            self.assertIn("not yet persistent", reason)
        r.observe("k", d)
        choice, reason = r.select("k", propose(d, "p", est), 1000)
        self.assertEqual(choice["operation"], "spawn-experimental")

    def test_unaffordable_or_negative_growth_conserves(self):
        r = Regulator(persist=1)
        d = self.diag("unresolved")
        r.observe("k", d)
        est = {"seek-information": {"benefit": 0, "uncertainty": 1,
                                    "cost_now": 10},
               "spawn-experimental": {"benefit": 50, "uncertainty": 5,
                                      "cost_now": 60, "cost_future": 20}}
        choice, reason = r.select("k", propose(d, "p", est), 1000)
        self.assertIsNone(choice)                       # G < 0
        est["spawn-experimental"]["benefit"] = 500
        choice, _ = r.select("k", propose(d, "p", est), available=30)
        self.assertIsNone(choice)                       # unaffordable

    def test_unknown_value_gets_bounded_trial_not_growth(self):
        r = Regulator(persist=1)
        d = self.diag("unresolved")
        r.observe("k", d)
        choice, reason = r.select("k", propose(d, "p", {
            "seek-information": {"cost_now": 5}}), available=1000)
        self.assertEqual(choice["operation"], "seek-information")
        self.assertIn("bounded trial", reason)


class CoherenceTest(unittest.TestCase):
    def test_action_chosen_dissent_kept(self):
        out = coherent_action({"A": 0.9, "B": 0.8, "C": 0.1},
                              {"A": 1.0, "B": 0.5, "C": 2.0}, act)
        self.assertFalse(out["action"])       # C's weight carries it
        self.assertEqual(set(out["dissent"]), {"A", "B"})
        self.assertAlmostEqual(out["support"], 2.0 / 3.5)


if __name__ == "__main__":
    unittest.main()


class JointSelectTest(unittest.TestCase):
    def c(self, op, benefit, cost):
        return propose({"diagnosis": "reweight",
                        "evidence": {"reason": "t"}}, "p",
                       {"reweight": {"benefit": benefit, "uncertainty": 1,
                                     "cost_now": cost}})[0] | {
            "operation": op}

    def test_budget_and_one_per_key(self):
        r = Regulator(persist=1)
        picks, total = r.select_joint({
            "k1": [self.c("reweight", 100, 60), self.c("specialize", 90, 10)],
            "k2": [self.c("reweight", 70, 50)],
            "k3": [self.c("reweight", 65, 45)]}, budget=100)
        self.assertLessEqual(sum(p["cost_now"] for p in picks.values()), 100)
        self.assertEqual(len(picks), len(set(picks)))
        # Best per key: k1 specialize (net 80, cost 10), k2 (20, 50),
        # k3 (20, 45). All three cost 105 > 100, so the exact selector
        # keeps k1 plus one of k2/k3: total net 100.
        self.assertIn("k1", picks)
        self.assertEqual(picks["k1"]["operation"], "specialize")
        self.assertAlmostEqual(total, 80 + 20)

    def test_growth_needs_persistence_in_joint_mode(self):
        r = Regulator(persist=2)
        g = self.c("spawn-experimental", 500, 10)
        picks, _ = r.select_joint({"k": [g]}, budget=100)
        self.assertEqual(picks, {})
        r.observe("k", {"diagnosis": "unresolved", "evidence": {}})
        r.observe("k", {"diagnosis": "unresolved", "evidence": {}})
        picks, _ = r.select_joint({"k": [g]}, budget=100)
        self.assertEqual(picks["k"]["operation"], "spawn-experimental")
