"""Self-directed creation (demo-only): need -> research -> n-node
agreement -> spawn blank -> train. No need, no creation; no quorum,
no spawn; child starts blank and is governed-trained."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import creation as CR  # noqa: E402


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-create-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class QuorumTest(unittest.TestCase):
    def test_n_agreeing_scales_with_population(self):
        self.assertEqual(CR.quorum_required(1), 1)   # lone founder
        self.assertEqual(CR.quorum_required(2), 2)
        self.assertEqual(CR.quorum_required(4), 2)
        self.assertEqual(CR.quorum_required(5), 3)   # majority
        self.assertEqual(CR.quorum_required(8), 5)


class CreationFlowTest(unittest.TestCase):
    def test_population_creates_blank_child_for_demonstrated_need(self):
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            self.assertIsNotNone(e.creation)
            created = None
            for _ in range(40):
                snap = e.step_one()
                json.dumps(snap)
                if e.creation.creations:
                    created = e.creation.creations[-1]
                    break
            self.assertIsNotNone(created, "no creation in 40 cycles")
            child_id = created["spawned"]
            child = e.forest.by_id[child_id]
            # Spawned blank: no parent (copies no weights/identity);
            # curriculum is the researched need. (Experience grows
            # only via the governed training that follows.)
            self.assertIsNone(e.division.lineage[-1]["parent"])
            self.assertIn("sponsor", created)
            self.assertEqual(created["curriculum"],
                             created["need"]["campaign"])
            self.assertGreaterEqual(created["agreed"],
                                    created["quorum"])
            self.assertTrue(all(
                isinstance(v, bool) for v in created["votes"].values()))
            # Governed training happened (or was journaled blocked),
            # and the budget ledger still balances.
            kinds = [json.loads(b)["kind"] for _, b in
                     e.store.db.execute("SELECT seq, body FROM events")]
            self.assertTrue(any(k.startswith("operator-devop-")
                                for k in kinds), kinds[-8:])
            self.assertTrue("creation-training" in kinds
                            or "creation-training-blocked" in kinds)
            self.assertTrue(e.budgets.audit(e.budget_id)["balanced"])
            self.assertIn("creations", snap)
        finally:
            e.store.close()

    def test_no_need_no_creation_and_disagreement_spawns_nothing(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            ctrl = e.creation
            ctrl.last_attempt = -100
            # Every node already competent everywhere: no need.
            comp = {n.id: {"insider": 0.01, "baseline": 0.01}
                    for n in e.forest.nets}
            self.assertIsNone(ctrl.attempt(e.forest, comp))
            # Need exists (median weak) but only one node is
            # confidently deficient: quorum rejects, no spawn.
            vals = [0.9, 0.20, 0.18]
            comp = {n.id: {"insider": v}
                    for n, v in zip(e.forest.nets, vals)}
            before = len(e.forest.nets)
            prop = ctrl.attempt(e.forest, comp)
            self.assertIsNotNone(prop)
            self.assertIsNone(prop["spawned"])
            self.assertLess(prop["agreed"], prop["quorum"])
            self.assertEqual(len(e.forest.nets), before)
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
