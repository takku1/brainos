"""Per-cell operational record (doc 72): core rules + demo wording."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))

from brainos.ecology import operational as op  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
import cyber as CY  # noqa: E402
import operational as OPV  # noqa: E402

COMP = {"a": {"s1": 0.10, "s2": 0.50},
        "b": {"s1": 0.30, "s2": 0.20},
        "c": {"s1": 0.31, "s2": 0.205}}


class LeadsTest(unittest.TestCase):
    def test_clear_best_leads(self):
        leads = op.competence_leads(COMP)
        self.assertEqual(leads["a"], ["s1"])

    def test_near_tie_leads_nobody(self):
        # b is best on s2 but within 5% of c: redundancy, not a niche.
        leads = op.competence_leads(COMP)
        self.assertEqual(leads["b"], [])
        self.assertEqual(leads["c"], [])

    def test_lone_measured_cell_leads(self):
        self.assertEqual(op.competence_leads({"a": {"s": 0.9}})["a"], ["s"])

    def test_none_values_ignored(self):
        leads = op.competence_leads({"a": {"s": None}, "b": {"s": 0.2}})
        self.assertEqual(leads, {"a": [], "b": ["s"]})


class ContributionTest(unittest.TestCase):
    def test_states_name_the_instrument(self):
        self.assertEqual(op.contribution_from_competence("a", {})["state"],
                         "not measured")
        self.assertEqual(op.contribution_from_share(None)["state"],
                         "not yet measured")
        self.assertEqual(op.contribution_from_share(0.25)["state"],
                         "measured")

    def test_redundant_cell_is_measured_not_unknown(self):
        c = op.contribution_from_competence("b", COMP)
        self.assertEqual(c["state"], "measured")
        self.assertEqual(c["led"], [])

    def test_leader_detail(self):
        c = op.contribution_from_competence("a", COMP)
        self.assertIn("s1", c["detail"])


class RecordTest(unittest.TestCase):
    def _ok(self, **kw):
        args = dict(cell_id="a", purpose="p", objective="o", action="train",
                    selected_by="scheduler",
                    contribution=op.contribution_from_share(0.1))
        args.update(kw)
        return op.record(**args)

    def test_missing_action_refused(self):
        # Unknown contribution never implies unknown activity.
        with self.assertRaises(Refused):
            self._ok(action="",
                     contribution=op.contribution_from_competence("a", {}))

    def test_bad_contribution_state_refused(self):
        with self.assertRaises(Refused):
            self._ok(contribution={"state": "unknown"})

    def test_bad_selector_refused(self):
        with self.assertRaises(Refused):
            self._ok(selected_by="vibes")

    def test_action_choice_does_not_prove_a_selected_commitment(self):
        for selector in op.SELECTORS:
            with self.subTest(selector=selector):
                self.assertIsNone(self._ok(selected_by=selector)["intent"])

    def test_explicit_intention_is_independent_of_action_selector(self):
        for selector in op.SELECTORS:
            with self.subTest(selector=selector):
                record=self._ok(selected_by=selector,intention_id="investigate-permissions")
                self.assertEqual(record["intention_id"],"investigate-permissions")
                self.assertEqual(record["intent"],"o")
                self.assertEqual(record["action"]["selected_by"],selector)

    def test_invalid_commitment_reference_is_refused(self):
        for reference in ("", "   ", True, 42, {}, "x"*257):
            with self.subTest(reference=reference), self.assertRaises(Refused):
                self._ok(intention_id=reference)

    def test_legacy_readout_does_not_gain_an_invented_reference(self):
        record=self._ok()
        self.assertNotIn("intention_id",record)
        self.assertEqual(set(record),{"cell","purpose","objective","objective_basis",
                                     "intent","action","contribution"})


class DemoWordingTest(unittest.TestCase):
    def _nets(self):
        return [{"id": "a", "status": "learning", "idle_cycles": 0},
                {"id": "b", "status": "starving", "idle_cycles": 14}]

    def test_cyber_objective_names_campaign(self):
        tactics = {r: v["tactic"] for r, v in CY.INTEL.items()}
        nets = OPV.attach(self._nets(), "cyber", "phishing", COMP, tactics)
        rec = nets[0]["operational"]
        self.assertTrue(rec["objective"].startswith(
            "detect the phishing campaign"))
        self.assertEqual(rec["purpose"], "protect the simulated estate")
        self.assertIn("idle 14", nets[1]["operational"]["action"]
                      ["description"])

    def test_every_node_has_objective_even_blank(self):
        nets = OPV.attach(self._nets(), "seasons", "winter", None)
        for n in nets:
            self.assertIn("winter", n["operational"]["objective"])
            self.assertEqual(n["operational"]["contribution"]["state"],
                             "not measured")

    def test_operator_intent_switches_to_share(self):
        nets = self._nets()
        nets[0]["intent_contrib"] = 0.4
        OPV.attach(nets, "intent", "r", None,
                   operator_intent="maintain service availability")
        self.assertIn("maintain service availability",
                      nets[0]["operational"]["objective"])
        self.assertEqual(nets[1]["operational"]["contribution"]["state"],
                         "not yet measured")

    def test_soc_sensor_goal_is_objective(self):
        nets = OPV.attach([{"id": "a", "status": "idle", "mse": 0.2,
                            "gains": [0.5] * 4}], "cyber", "ddos", COMP,
                          {r: v["tactic"] for r, v in CY.INTEL.items()})
        soc = CY.soc_block({"env": "cyber", "regime": "ddos", "nets": nets,
                            "metrics": {"avg_mse": 0.2}, "edges": [],
                            "science": {"competence": COMP}})
        self.assertTrue(soc["sensors"][0]["goal"].startswith(
            "detect the ddos campaign"))


class ObservatorySurfaceTest(unittest.TestCase):
    """Every node in the live snapshot carries an operational record."""

    def _snap(self, env):
        import json
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_observatory_http import get, start_server, tmpwork
        O = tmpwork()
        e, httpd, port = start_server(O, env_name=env)
        try:
            for _ in range(3):
                e.step_one()
            status, body = get(port, "/api/snapshot")
            self.assertEqual(status, 200)
            return json.loads(body)
        finally:
            httpd.shutdown()
            e.store.close()

    def test_cyber_nodes_have_objective_not_unknown(self):
        snap = self._snap("cyber")
        for n in snap["nets"]:
            rec = n["operational"]
            self.assertTrue(rec["objective"].startswith("detect the "))
            self.assertTrue(rec["action"]["description"])
            self.assertIn(rec["contribution"]["state"],
                          op.CONTRIBUTION_STATES)
        for s in snap["cyber"]["sensors"]:
            self.assertNotIn("not yet formed", s["goal"])

    def test_intent_env_uses_operator_objective(self):
        snap = self._snap("intent")
        for n in snap["nets"]:
            self.assertIn("maintain service availability",
                          n["operational"]["objective"])


if __name__ == "__main__":
    unittest.main()
