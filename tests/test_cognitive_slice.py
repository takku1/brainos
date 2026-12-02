"""End-to-end causal checks for the isolated M4 engineering slice."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))
from cognitive_slice import choose, engineering_probes, initial_params, run


class CognitiveSliceTest(unittest.TestCase):
    def test_probe_split_has_matched_observation_action_support(self):
        probes = engineering_probes()
        self.assertEqual(set(probes[0::2]), set(probes[1::2]))
        self.assertEqual(len(set(probes[0::2])), 36)

    @classmethod
    def setUpClass(cls):
        cls.concept = run(17201, "concept")
        cls.raw = run(17201, "raw")
        cls.coarse = run(17201, "coarse")

    def test_discovered_distinctions_change_actual_predictions(self):
        self.assertGreater(self.concept["after"], self.concept["before"])
        self.assertEqual(self.concept["after"], 1)
        self.assertEqual(self.concept["concepts"], 3)
        self.assertGreater(self.concept["after"], self.coarse["after"])

    def test_strong_raw_control_gets_same_information_and_cost(self):
        self.assertEqual(self.raw["after"], self.concept["after"])
        self.assertEqual(self.raw["spent"], self.concept["spent"])
        self.assertEqual(self.concept["spent"], 198)

    def test_pending_restart_preserves_results_and_binding_isolation(self):
        self.assertEqual(run(17201, "concept", restart=True), self.concept)
        self.assertEqual(self.concept["work_binding"], {"worked": 30})
        self.assertEqual(self.concept["inquiry_binding"], {})

    def test_null_world_does_not_invent_useful_distinctions(self):
        result = run(17201, "concept", null=True)
        self.assertEqual(result["concepts"], 1)
        self.assertEqual(result["after"], result["before"])

    def test_changed_concept_version_invalidates_old_competence_head(self):
        p = initial_params("raw")
        p.update(head={"0": {"2": 10}}, head_version="retired-version")
        before = deepcopy(p)
        self.assertEqual(choose(p, 0), 0)
        self.assertEqual(p, before)
