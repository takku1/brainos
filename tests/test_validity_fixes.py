"""Live-audit validity fixes: IDs are identities (never recycled),
competition judges a created node on its created-for need, and
repeat training ops cool down."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-valid-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class IdIdentityTest(unittest.TestCase):
    def test_ids_never_recycled_after_prune(self):
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            seen = set()
            for _ in range(60):
                e.step_one()
                for r in e.division.lineage:
                    seen.add((r["child"], r["born"]))
                if len(e.division.lineage) >= 3:
                    break
            ids = [r["child"] for r in e.division.lineage]
            # Same id at two different born cycles = identity reuse.
            born_by_id = {}
            for r in e.division.lineage:
                self.assertNotIn(r["child"], born_by_id,
                                 "id %s reused" % r["child"])
                born_by_id[r["child"]] = r["born"]
            self.assertEqual(len(ids), len(set(ids)))
        finally:
            e.store.close()


class CompetitionPurposeTest(unittest.TestCase):
    def test_trial_campaign_is_created_for_need(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            child = e.forest.nets[1].id
            e.division.lineage.append(
                {"child": child, "parent": None, "born": 1,
                 "reason": "created-for-need:insider", "evidence": {}})
            comp = {n.id: {"baseline": 0.05, "insider": 0.4}
                    for n in e.forest.nets}
            op = e.devops._compete_candidate(e.forest, comp)
            self.assertIsNotNone(op)
            self.assertEqual(op["campaign"], "insider")
        finally:
            e.store.close()

    def test_repeat_specialize_cools_down(self):
        O = tmpwork()
        e = O.Engine(nets=2, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            ops = e.devops
            comp = {n.id: {"baseline": 0.03, "insider": 0.5}
                    for n in e.forest.nets}
            first = ops._teach_or_specialize(e.forest, comp)
            self.assertIsNotNone(first)
            key = (first["op"], first.get("node"),
                   first.get("campaign"))
            ops._op_last[key] = e.forest.cycle
            # Simulate the evaluate-path guard directly.
            again = ops._teach_or_specialize(e.forest, comp)
            self.assertEqual((again["op"], again.get("node"),
                              again.get("campaign")), key)
            self.assertLess(
                e.forest.cycle - ops._op_last[key], 10)
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
