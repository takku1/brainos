"""Demo configuration coverage: environments, dynamic topology, growth.

The demo wraps the engine with selectable demand environments (Seasons
+ 1B-C control envs), edge modes (including dynamic discovery with
retirement) and evidence-gated growth. These tests pin the plumbing:
config reaches the engine, new structural events serialize, and
checkpoints preserve the configuration.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-cfg-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class EnvConfigTest(unittest.TestCase):
    def test_control_env_population_runs_and_reports(self):
        """A product-environment population steps, reports its env and
        schedule, and serializes every snapshot."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=4, capacity=2000000, env_name="product",
                   edge_mode="dynamic", growth=True)
        try:
            self.assertEqual(e.forest.seasons.name, "product")
            for _ in range(4):
                s = e.step_one()
                json.dumps(s)
            snap = e.readouts.snapshot(e._regime(), [], {})
            self.assertEqual(snap["env"], "product")
            self.assertEqual(snap["schedule"], ["main"])
            self.assertEqual(snap["config"]["edge_mode"], "dynamic")
            self.assertTrue(snap["config"]["growth"])
            self.assertIn("hidden", snap["nets"][0])
            self.assertIn("streak", snap["edges"][0])
            self.assertIn("discovery", snap)
        finally:
            e.store.close()

    def test_dynamic_discovery_proposes_and_journals(self):
        """Dynamic mode starts empty and proposes pairs up front,
        journaled as edge-discovery with finite fields."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=4, capacity=8000000, env_name="seasons",
                   edge_mode="dynamic", growth=False)
        try:
            self.assertEqual(len(e.forest.edges), 0)
            e.step_one()
            self.assertGreater(len(e.forest.edges), 0)
            # The snapshot tail is already consumed by the step itself;
            # the cumulative journal counter is the stable assertion.
            self.assertGreater(
                e.tally.gov_counts.get("edge-discovery", 0), 0)
        finally:
            e.store.close()

    def test_pin_rejects_unknown_regime_for_env(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000, env_name="product")
        try:
            with self.assertRaises(ValueError):
                e.control("pin", {"regime": "g1-season"})
            e.control("pin", {"regime": "main"})
            self.assertEqual(e.pinned, "main")
        finally:
            e.store.close()

    def test_verdict_age_and_history_are_surfaced(self):
        """Gate verdicts (with age + spend) and born cycles reach the
        snapshot, and the per-entity journal readout serves them."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000)
        try:
            f = e.forest
            train, probe = f.seasons.train_block("stationary", 1001)
            extreme = [(x, 1e308) for x, _ in probe]
            f.run_custom_cycle(train, extreme, regime="stationary")
            # Doc 94: ingestion is a cycle action; rendering is observational.
            e.tally.last_events = e.tally.tail()
            snap = e.readouts.snapshot("stationary", [], {})
            json.dumps(snap)
            div_edges = [x for x in snap["edges"] if x["divs"] > 0]
            self.assertTrue(div_edges)
            v = div_edges[0]["verdict"]
            self.assertIsNotNone(v)
            self.assertIn("verdict", v)
            self.assertIn("born", div_edges[0])
            hist = e.entity_history(div_edges[0]["id"])
            self.assertTrue(any(r["kind"] == "edge-divergent"
                                for r in hist))
            json.dumps(hist)
        finally:
            e.store.close()

    def test_ledger_audit_balanced(self):
        """The conservation audit runs on the live training budget."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000)
        try:
            for _ in range(3):
                e.step_one()
            snap = e.readouts.snapshot("stationary", [], {})
            json.dumps(snap)
            audit = snap["resources"]["audit"]
            self.assertTrue(audit["balanced"])
        finally:
            e.store.close()

    def test_restore_preserves_configuration(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000, env_name="overlap",
                   edge_mode="dynamic", growth=True)
        try:
            e.control("save", {"name": "cfg"})
            e.control("fresh", {"env": "seasons", "edge_mode": "learned",
                                "growth": False})
            self.assertEqual(e.env_name, "seasons")
            e.control("restore", {"name": "cfg"})
            self.assertEqual(e.env_name, "overlap")
            self.assertEqual(e.edge_mode, "dynamic")
            self.assertTrue(e.growth)
            self.assertEqual(e.forest.seasons.name, "overlap")
            json.dumps(e.readouts.snapshot(e._regime(), [], {}))
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
