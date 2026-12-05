"""Live concept discovery runs beside the cyber forest, governed and bounded."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "demo")]


def engine(env="cyber", cyber_mode=None):
    import observatory_server as O
    t = Path(tempfile.mkdtemp(prefix="obs-disc-"))
    O.WORK, O.DB_PATH, O.CKPT_DIR = t, t / "live.db", t / "ck"
    return O.Engine(nets=1, env_name=env, edge_mode="dynamic", cyber_mode=cyber_mode)


class LiveDiscoveryTest(unittest.TestCase):
    def test_steps_are_governed_and_truth_stays_out_of_the_journal(self):
        import observatory.discovery as D
        # ADR 0024 preserves the taught route in the explicit fixture control.
        e = engine(cyber_mode="fixture")
        try:
            for _ in range(40):
                snap = e.step_one()
            d = snap["concept_discovery"]
            json.dumps(d)
            self.assertEqual(d["steps"], 40 * D.STEPS_PER_CYCLE)
            self.assertGreater(d["routes"]["task"], 0)
            self.assertGreater(d["routes"]["inquiry"], 0)
            self.assertGreater(d["units"]["spent"], 0)
            self.assertTrue(d["balanced"])
            world = e.discovery["world"]
            bodies = [b for (b,) in e.store.db.execute("SELECT body FROM events")]
            executed = [json.loads(b) for b in bodies
                        if '"primitive-executed"' in b]
            self.assertTrue(executed)
            # D0: hidden drivers and the useful-source identity never reach
            # the operation journal (only the readout's external check).
            for b in bodies:
                self.assertNotIn('"driver"', b)
                self.assertNotIn("_useful", b)
            self.assertEqual(d["external"]["useful_source"], world._useful)
        finally:
            e.store.close()

    def test_memory_is_bounded(self):
        import observatory.discovery as D
        e = engine()
        try:
            e.discovery["port"]._executor.keep = 10
            for _ in range(int(D.KEEP * 2.5 / D.STEPS_PER_CYCLE) + 1):
                e._discovery_step()
            d = e.discovery
            self.assertLessEqual(len(d["recent"]), D.KEEP)
            self.assertLessEqual(len(d["world"].records), D.KEEP)
            self.assertLessEqual(len(d["eval"].log), D.KEEP * 4)
            self.assertLessEqual(len(d["port"].receipts), 10)
            for rows in d["agent"].concepts.samples.values():
                self.assertLessEqual(len(rows), d["agent"].concepts.max_samples)
        finally:
            e.store.close()

    def test_checkpoint_continues_the_same_learner_and_world(self):
        e = engine()
        try:
            for _ in range(30):
                e.step_one()
            steps, tick = e.discovery["agent"].steps, e.discovery["world"].tick
            concepts = e.discovery["agent"].concepts.snapshot()["concepts"]
            bid = e.discovery["budget_id"]
            e._save_checkpoint("disc")
        finally:
            e.store.close()
        import observatory_server as O
        e2 = O.Engine(nets=1, env_name="cyber", edge_mode="dynamic")
        try:
            e2._restore_checkpoint("disc")
            d = e2.discovery
            self.assertEqual(d["agent"].steps, steps)
            self.assertEqual(d["world"].tick, tick)
            self.assertEqual(d["budget_id"], bid)
            self.assertEqual(d["agent"].concepts.snapshot()["concepts"], concepts)
            e2.step_one()
            self.assertGreater(d["agent"].steps, steps)
        finally:
            e2.store.close()

    def test_only_cyber_runs_discovery(self):
        e = engine("seasons")
        try:
            self.assertIsNone(e.discovery)
            self.assertIsNone(e.step_one()["concept_discovery"])
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
