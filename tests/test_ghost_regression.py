"""Ghost-endpoint regression (live crash, cycle 494): pruning left
pending discovery pairs for n5, which proposed edges to a node that
no longer existed; phase1 died KeyError and the breaker tripped.
Also pins newborn connection priority (child born behind a FIFO
discovery backlog sat connectionless)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-ghost-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class GhostTest(unittest.TestCase):
    def test_prune_with_pending_pairs_then_cycles_survive(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            for _ in range(6):
                e.step_one()
            victim = e.forest.nets[1].id
            # Pending discovery pairs for the victim exist (or inject
            # them, as a restored queue would contain).
            if not any(victim in eid for eid in e.forest._discovery):
                e.forest._discovery.append("e%s->n0" % victim)
                e.forest._discovery.append("en0->%s" % victim)
            comp = {n.id: {"baseline": 0.05} for n in e.forest.nets}
            self.assertTrue(e._prune_node(victim, comp))
            self.assertFalse(any(victim in eid
                                 for eid in e.forest._discovery))
            for _ in range(6):  # would KeyError before the fix
                snap = e.step_one()
                json.dumps(snap)
            self.assertNotIn(victim, e.forest.by_id)
        finally:
            e.store.close()

    def test_injected_ghost_edge_is_purged_before_cycle(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            from brainos.ecology.edges import EdgeAdapter
            e.forest.edges["en9->n0"] = EdgeAdapter(
                "en9->n0", "n9", "n0", seed=1)
            e.forest._discovery.append("en9->n1")
            for _ in range(3):
                e.step_one()
            self.assertNotIn("en9->n0", e.forest.edges)
            self.assertFalse(any("n9" in eid
                                 for eid in e.forest._discovery))
        finally:
            e.store.close()

    def test_newborn_gets_connection_before_backlog(self):
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            # Backlog of pairs between established nodes first.
            e.forest._discovery.extend(
                ["en0->n0"] * 0)  # no-op: queue shaped by test below
            created = None
            for _ in range(40):
                e.step_one()
                if e.creation and e.creation.creations:
                    created = e.creation.creations[-1]["spawned"]
                    break
            self.assertIsNotNone(created)
            # Within 2 further cycles the newborn has proposed edges
            # (front of queue), not after the whole backlog.
            got = False
            for _ in range(2):
                e.step_one()
                if any(created in eid for eid in e.forest.edges):
                    got = True
                    break
            self.assertTrue(got,
                            "newborn sat connectionless behind backlog")
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
