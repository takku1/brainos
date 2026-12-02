"""Domain-free contracts for held-out concept refinement (doc 99 section 4)."""
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from brainos.cognition.acquisition import AcquisitionLearner  # noqa: E402
from brainos.cognition.concepts import ConceptRefiner  # noqa: E402

ACTIONS = ("a", "b", "c")


def feed(refiner, scope, best_action_of, n=200, seed=3, noise=0.3):
    """Outcomes depend on the hidden state named by best_action_of[value]."""
    rng = random.Random(seed)
    values = sorted(best_action_of)
    for _ in range(n):
        v = rng.choice(values)
        action = rng.choice(ACTIONS)
        outcome = (4.0 if action == best_action_of[v] else -1.0) + rng.gauss(0, noise)
        refiner.record(scope, v, action, outcome)


class ConceptRefinerTest(unittest.TestCase):
    def test_informative_scope_splits_and_uninformative_stays_coarse(self):
        r = ConceptRefiner()
        feed(r, "informative", {0: "a", 1: "a", 2: "b", 3: "c"})
        feed(r, "noise", {0: "a", 1: "a", 2: "a", 3: "a"}, seed=4)
        changes = r.refine()
        self.assertEqual([c["scope"] for c in changes], ["informative"])
        groups = sorted(c["members"] for c in r.active("informative"))
        self.assertEqual(groups, [["0", "1"], ["2"], ["3"]])
        self.assertEqual(len(r.active("noise")), 1)
        self.assertTrue(all(c["provenance"] == "induced" for c in r.active()))
        self.assertTrue(all(c["evidence"]["heldout_gain"] > 0
                            for c in r.active("informative")))

    def test_complexity_cost_blocks_splits_that_do_not_pay(self):
        r = ConceptRefiner(complexity_cost=1000.0)
        feed(r, "s", {0: "a", 1: "b"})
        self.assertEqual(r.refine(), [])
        self.assertEqual(len(r.active("s")), 1)

    def test_too_little_evidence_changes_nothing(self):
        r = ConceptRefiner(min_samples=24)
        feed(r, "s", {0: "a", 1: "b"}, n=10)
        self.assertEqual(r.refine(), [])

    def test_merge_consolidates_a_distinction_without_predictive_value(self):
        r = ConceptRefiner()
        r.teach("s", [0])
        r.teach("s", [1])
        feed(r, "s", {0: "a", 1: "a"})
        changes = r.refine()
        self.assertEqual(len(changes), 1)
        self.assertEqual(len(r.active("s")), 1)
        retired = [c for c in r.concepts.values() if c["status"] == "retired"]
        self.assertEqual({c["provenance"] for c in retired}, {"taught"})

    def test_unseen_value_joins_oldest_concept_and_lineage_is_kept(self):
        r = ConceptRefiner()
        self.assertIsNone(r.concept_of("s", 0))
        feed(r, "s", {0: "a", 1: "b"})
        first = r.concept_of("s", 0)
        r.refine()
        self.assertNotEqual(r.concept_of("s", 0), r.concept_of("s", 1))
        new = r.concepts[r.concept_of("s", 0)]
        self.assertEqual(new["parents"], [first])
        self.assertEqual(r.concepts[first]["status"], "retired")
        self.assertIn(r.concept_of("s", 99), {c["id"] for c in r.active("s")})

    def test_snapshot_round_trip_through_json(self):
        r = ConceptRefiner()
        feed(r, "s", {0: "a", 1: "b", 2: "c"})
        r.refine()
        state = r.snapshot()
        again = ConceptRefiner.restore(json.loads(json.dumps(state)))
        self.assertEqual(again.snapshot(), state)
        self.assertEqual(again.concept_of("s", 2), r.concept_of("s", 2))

    def test_invalid_inputs_refused(self):
        r = ConceptRefiner()
        with self.assertRaises(ValueError):
            r.record("", 0, "a", 1.0)
        with self.assertRaises(ValueError):
            r.record("s", 0, "a", float("nan"))
        with self.assertRaises(ValueError):
            r.teach("s", [])
        with self.assertRaises(ValueError):
            ConceptRefiner(complexity_cost=-1)

    def test_forget_source_resets_only_that_estimate(self):
        learner = AcquisitionLearner(seed=1)
        learner.observe("x", 0, "a", utility_gain=1.0, cost=0.0)
        learner.observe("y", 0, "a", utility_gain=1.0, cost=0.0)
        self.assertTrue(learner.forget_source("x"))
        self.assertFalse(learner.forget_source("x"))
        self.assertEqual(set(learner.queries), {"y"})


if __name__ == "__main__":
    unittest.main()
