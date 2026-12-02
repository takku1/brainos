"""Consolidation trial (doc 59): absorption for true duplicates,
rejection as safe default, originals preserved unless evidence
promotes a candidate. Never weight averaging."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-cons-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class ConsolidationTest(unittest.TestCase):
    def test_clone_pair_absorbs_and_journals(self):
        O = tmpwork()
        e = O.Engine(nets=2, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            for _ in range(4):
                e.step_one()
            keep, drop = e.forest.nets[0], e.forest.nets[1]
            drop.restore(keep.snapshot())  # true duplicate
            op = {"op": "consolidate", "keep": keep.id,
                  "node": drop.id, "evidence": {}}
            outcome = e._consolidation_trial(op, {})
            self.assertEqual(outcome, "absorption")
            self.assertNotIn(drop.id, e.forest.by_id)
            self.assertEqual(op["outcome"], "absorption")
            kinds = [json.loads(b)["kind"] for _, b in
                     e.store.db.execute("SELECT seq, body FROM events")]
            self.assertIn("consolidation-absorption", kinds)
            self.assertTrue(e.budgets.audit(e.budget_id)["balanced"])
        finally:
            e.store.close()

    def test_rejection_is_safe_default(self):
        O = tmpwork()
        e = O.Engine(nets=2, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            keep = e.forest.nets[0]
            op = {"op": "consolidate", "keep": keep.id,
                  "node": keep.id, "evidence": {}}
            self.assertEqual(e._consolidation_trial(op, {}),
                             "rejection")
            self.assertIn(keep.id, e.forest.by_id)
        finally:
            e.store.close()

    def test_catalogue_names_all_outcomes(self):
        import devops as DV
        self.assertIn("consolidation trial",
                      DV.OPERATIONS["merge"]["does"])
        for word in ("absorption", "fusion", "factorization",
                     "rejection"):
            self.assertIn(word, DV.OPERATIONS["merge"]["does"])


if __name__ == "__main__":
    unittest.main()
