"""Tests for the Observatory functional visibility & live core wiring."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def _engine(**kw):
    import observatory_server as O
    t = Path(tempfile.mkdtemp(prefix="obs-spec-"))
    O.WORK, O.DB_PATH, O.CKPT_DIR = t, t / "live.db", t / "ck"
    return O.Engine(**kw)


class ObservatorySpecTest(unittest.TestCase):
    def test_runtime_scheduler_medium_lifecycle_are_live(self):
        e = _engine(nets=3, capacity=4_000_000, env_name="cyber",
                    edge_mode="dynamic")
        try:
            for _ in range(6):
                snap = e.step_one()
            rt = snap["runtime"]
            self.assertIsNotNone(rt)
            self.assertEqual(rt["scheduler_cells"], len(e.forest.nets))
            self.assertGreater(rt["scheduler_ticks_total"], 0)
            self.assertGreater(rt["tick_budget_spent"], 0)
            self.assertIn("regime", rt["medium"]["topics"])
            self.assertGreater(rt["lifecycle"]["assessments"], 0)
            cov = {r["module"]: r["status"] for r in snap["coverage"]}
            for m in ("runtime (Runtime)", "scheduler (Scheduler)",
                      "medium (Medium)", "lifecycle (Lifecycle)",
                      "cell (Cell)", "cognition.regulation (Regulator)"):
                self.assertEqual(cov[m], "live")
            json.dumps(snap)
        finally:
            e.store.close()

    def test_health_metabolism_signals_functional_matrix_and_regulation(self):
        e = _engine(nets=3, capacity=2_000_000, env_name="cyber",
                    edge_mode="dynamic")
        try:
            for _ in range(8):
                snap = e.step_one()
            h = snap["health"]
            self.assertIn("metabolism", h)
            self.assertIn("charged", h["metabolism"])
            self.assertIn("metered", h["metabolism"])
            self.assertIn("signals", h)
            self.assertEqual(len(h["functional_health"]), 10)
            reg = h["regulation"]
            self.assertIn("auto_regulate", reg)
            self.assertIn("conditions", reg)
            self.assertIn("disagreement", reg)
            self.assertIsNotNone(reg["disagreement"])
            self.assertIn(reg["disagreement"]["diagnosis"],
                          ("conserve", "alternative-approach",
                           "seek-information", "reweight",
                           "specialize", "unresolved"))
            e.control("auto_regulate", {"on": False})
            self.assertFalse(e.auto_regulate)
            e.control("auto_regulate", {"on": True})
            self.assertTrue(e.auto_regulate)
            json.dumps(snap)
        finally:
            e.store.close()

    def test_intent_view_science_registry_cyber_estate_and_cycle_history(self):
        e = _engine(nets=3, capacity=4_000_000, env_name="cyber",
                    edge_mode="dynamic")
        try:
            for _ in range(5):
                snap = e.step_one()
            self.assertIsNone(snap["intent"])
            iv = snap["intent_view"]
            self.assertTrue(iv["hierarchy"])
            self.assertTrue(iv["proposals"])
            self.assertTrue(snap["science_registry"])
            self.assertTrue(snap["capabilities"])
            self.assertIn("estate", snap["cyber"])
            self.assertIn("task_economics", snap["cyber"])
            hist = e.readouts.cycle_history(2)
            self.assertEqual(hist["requested_cycle"], 2)
            self.assertIsNotNone(hist["record"])
            json.dumps(hist)
        finally:
            e.store.close()

    def test_self_regulation_handles_none_outcome_bounds(self):
        e = _engine(nets=3, capacity=2_000_000, env_name="cyber",
                    edge_mode="dynamic")
        try:
            e.organ_reg.outcomes["comm-crowding"] = {
                "status": "not measured", "before": 0.75, "after": None,
                "action": "throttled", "evaluated_cycle": 1}
            e.organ_reg.outcomes["unproductive-edges"] = {
                "status": "cleared", "before": 2.0, "after": None,
                "action": "retired", "evaluated_cycle": 1}
            for _ in range(3):
                snap = e.step_one()
            json.dumps(snap["health"]["regulation"])
        finally:
            e.store.close()

    def test_structural_add_refused_on_low_budget_does_not_crash(self):
        e = _engine(nets=1, capacity=200, env_name="cyber", development="legacy",
                    edge_mode="dynamic")
        try:
            e.sun_on = False
            e.measurement.science = {"competence": {"n0": {"phishing": 0.9, "baseline": 0.1}}}
            e.measurement.science_cycle = e.forest.cycle
            op = e.devops.evaluate(e.forest, e.measurement.science["competence"])
            self.assertIsNotNone(op)
            self.assertEqual(op["op"], "create-rejected")
            self.assertEqual(op["outcome"], "deferred")
            self.assertIn("budget", op["refused"].lower())
            self.assertEqual(len(e.forest.nets), 1)
            snap = e.step_one()
            json.dumps(snap)
        finally:
            e.store.close()

    def test_regulator_pending_persists_and_proposals_stay_honest(self):
        e = _engine(nets=3, capacity=4_000_000, env_name="cyber", development="legacy",
                    edge_mode="dynamic")
        try:
            e.organ_reg.pending["comm-crowding"] = {
                "cycle": 1, "before": 0.72, "op": "throttle",
                "regime": "baseline"}
            snap_reg = e.organ_reg.snapshot_state()
            self.assertIn("comm-crowding", snap_reg["pending"])
            e.control("save", {"name": "regck"})
            e.organ_reg.pending.clear()
            e.control("restore", {"name": "regck"})
            self.assertIn("comm-crowding", e.organ_reg.pending)
            # Verify restore_state restores defer_growth & streaks directly
            # A certified cycle marker distinguishes this state from legacy
            # poll-counted snapshots (doc 94); keep all original assertions.
            certified_state = e.organ_reg.snapshot_state()
            certified_state.update({
                "defer_growth": True,
                "streaks": {"comm-crowding": 4},
            })
            e.organ_reg.restore_state(certified_state)
            self.assertTrue(e.organ_reg.defer_growth)
            self.assertEqual(e.organ_reg.streaks.get("comm-crowding"), 4)
            for _ in range(5):
                snap = e.step_one()
            reg_props = [p for p in snap["intent_view"]["proposals"]
                         if p["id"].startswith("reg:")]
            diag = ((snap.get("health") or {}).get("regulation")
                    or {}).get("disagreement") or {}
            for p in reg_props:
                # Honest: "committed" only for the selected operation, and
                # only when its actuator actually executed.
                if p["status"] == "committed":
                    self.assertTrue(diag.get("executed"))
                    self.assertEqual(p["action"], diag.get("selected"))
        finally:
            e.store.close()

    def test_regulator_governed_edge_retirement_and_defer_growth(self):
        from brainos.ecology.edges import EdgeAdapter
        e = _engine(nets=1, capacity=8_000_000, env_name="cyber", development="legacy",
                    edge_mode="dynamic")
        try:
            # Governed edge retirement through OrganismRegulator
            edge = EdgeAdapter("en0->n0", "n0", "n0", seed=1, born_cycle=1)
            edge.state = "active"
            e.forest.edges[edge.id] = edge
            e.organ_reg.streaks["unproductive-edges"] = 3
            health = {
                "spend": {"share": {"cell_train": 0.5, "edge_total": 0.2}},
                "budget": {"reserves": 4_000_000, "fraction": 0.5},
                "activity": {"learning_fraction": 0.8},
                "communication": {
                    "no_value": 1,
                    "edges": [{"id": edge.id, "delta": -0.05, "flops": 5000}],
                },
                "organization": {"diversity": 0.05},
                "learning": [],
                "findings": [],
            }
            e.organ_reg.step(e, health, probe=None)
            self.assertEqual(edge.state, "retired")
            kinds = [json.loads(b)["kind"] for _, b in e.store.db.execute(
                "SELECT seq, body FROM events")]
            self.assertIn("edge-retired", kinds)

            # allow_growth=False suppresses creation while permitting cleanup
            e.measurement.science = {"competence": {"n0": {"phishing": 0.9, "baseline": 0.1}}}
            op = e.devops.evaluate(e.forest, e.measurement.science["competence"],
                                   allow_growth=False)
            self.assertIsNone(op)
            self.assertEqual(len(e.forest.nets), 1)
            # Reclaim cleans terminal holdings without breaking audit
            e.budgets.reclaim()
            self.assertTrue(e.budgets.audit(e.budget_id)["balanced"])
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
