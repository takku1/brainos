"""Adaptive population cap: earns slow increases, never unblocked."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from population_cap import AdaptiveCap  # noqa: E402

HEALTHY = {"has_data": True, "audit_balanced": True, "fault": None,
           "reserves_frac": 0.6, "utilisation": 0.9,
           "child_survival": 0.9}


class CapTest(unittest.TestCase):
    def test_ramps_slowly_and_never_exceeds_ceiling(self):
        cap = AdaptiveCap()
        self.assertEqual(cap(), 8)
        cycle = 0
        for expected in (10, 12, 14):
            cycle += AdaptiveCap.REVIEW_EVERY
            self.assertEqual(cap.review(cycle, dict(HEALTHY)), expected)
        for _ in range(30):
            cycle += AdaptiveCap.REVIEW_EVERY
            cap.review(cycle, dict(HEALTHY))
        self.assertEqual(cap(), AdaptiveCap.CEILING)

    def test_failed_gate_holds_and_overload_steps_back(self):
        cap = AdaptiveCap()
        weak = dict(HEALTHY, reserves_frac=0.1)  # below floor, not crit
        self.assertEqual(cap.review(50, weak), 8)   # hold, no increase
        cap.review(100, dict(HEALTHY))
        cap.review(150, dict(HEALTHY))
        self.assertEqual(cap(), 12)
        cap.review(200, dict(HEALTHY, fault={"x": 1},
                             reserves_frac=0.01))
        self.assertEqual(cap(), 10)                 # step back
        for c in range(250, 800, 50):
            cap.review(c, dict(HEALTHY, fault={"x": 1}))
        self.assertGreaterEqual(cap(), AdaptiveCap.INITIAL)  # floor

    def test_no_data_holds(self):
        cap = AdaptiveCap()
        self.assertEqual(cap.review(100, {"has_data": False}), 8)


class EngineCapTest(unittest.TestCase):
    def test_engine_blocks_creation_at_current_cap(self):
        import observatory_server as O
        tmp = Path(tempfile.mkdtemp(prefix="obs-cap-"))
        O.WORK = tmp
        O.DB_PATH = tmp / "live.db"
        O.CKPT_DIR = tmp / "checkpoints"
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            self.assertEqual(e.pop_cap(), 8)
            self.assertEqual(e.creation.cap(), 8)
            for _ in range(12):
                snap = e.step_one()
            self.assertIn("population_cap", snap)
            self.assertEqual(snap["population_cap"]["current"], 8)
            self.assertLessEqual(len(e.forest.nets), 8)
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
