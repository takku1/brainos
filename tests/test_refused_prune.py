"""Refused structural removal (live crash, cycle 237): with the budget
exhausted, _prune_node's governor raised Refused through step_one
and the breaker counted an engine fault, after the node had already
been written to the archive. A refused prune must leave the node
alive, records untouched, journal the refusal, and never let a
consolidation claim an absorption that did not happen."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.kernel.contracts import Refused  # noqa: E402


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-refused-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class RefusedPruneTest(unittest.TestCase):
    def test_unfunded_prune_is_refused_cleanly(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            for _ in range(3):
                e.step_one()

            def broke(*a, **kw):
                raise Refused("insufficient budget")
            e.budgets.hold = broke
            victim = e.forest.nets[1].id
            archived = len(e.devops.archive)
            comp = {n.id: {"baseline": 0.05} for n in e.forest.nets}
            self.assertFalse(e._prune_node(victim, comp))
            self.assertIn(victim, e.forest.by_id)
            self.assertEqual(len(e.devops.archive), archived)
            bodies = [r[0] for r in e.store.db.execute(
                "SELECT body FROM events").fetchall()]
            self.assertTrue(any("structure-refused" in b
                                for b in bodies))
            e.step_one()  # the engine keeps running
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
