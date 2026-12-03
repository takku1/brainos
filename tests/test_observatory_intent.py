"""Observatory intent environment: live intent-directed loop.

The intent service environment runs the governed demand loop live:
cells predict, allocate under permit + budget, outcomes accumulate
against declared targets, and a monolithic reference is computed
without ever acting. Tests pin the snapshot contract, the
unexecuted-reference guarantee, and checkpoint continuity.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-intent-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class IntentEnvTest(unittest.TestCase):
    def test_intent_loop_reports_outcome_and_reference(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=4, capacity=2000000, env_name="intent",
                   edge_mode="dynamic", growth=False)
        try:
            self.assertEqual(e.forest.seasons.name, "intent")
            for _ in range(105):
                s = e.step_one()
                json.dumps(s)
            snap = s
            self.assertIn("intent", snap)
            I = snap["intent"]
            self.assertEqual(
                I["objective"], "maintain service availability")
            self.assertGreaterEqual(I["availability"], 0.0)
            self.assertLessEqual(I["availability"], 1.0)
            self.assertIn("deficit_pp", I)
            self.assertGreater(I["ticks"], 100)
            self.assertIn("reference", I)
            self.assertIn("unexecuted", I["reference"]["rule"])
            self.assertGreaterEqual(
                I["reference"]["availability"], 0.0)
            for n in snap["nets"]:
                self.assertIn("selects", n)
                self.assertIn("intent_contrib", n)
                self.assertIn("slot_basis", n)
            self.assertTrue(all(
                h.get("intent_avail") is None or
                0.0 <= h["intent_avail"] <= 1.0
                for h in e.history))
        finally:
            e.store.close()

    def test_intent_checkpoint_preserves_books(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=4, capacity=2000000, env_name="intent")
        try:
            for _ in range(12):
                e.step_one()
            served_before = e.intent["served"]
            e.control("save", {"name": "ibook"})
            for _ in range(3):
                e.step_one()
            self.assertNotEqual(e.intent["served"], served_before)
            e.control("restore", {"name": "ibook"})
            self.assertAlmostEqual(e.intent["served"], served_before)
            snap = e.readouts.snapshot(e._regime(e.forest), [], {})
            json.dumps(snap)
            self.assertAlmostEqual(
                snap["intent"]["availability"],
                served_before / max(1e-9, e.intent["demanded"]))
        finally:
            e.store.close()

    def test_non_intent_env_has_no_intent_block(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000, env_name="seasons")
        try:
            snap = e.readouts.snapshot("stationary", [], {})
            self.assertIsNone(snap["intent"])
            self.assertIsNone(snap["nets"][0]["intent_contrib"])
            json.dumps(snap)
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
