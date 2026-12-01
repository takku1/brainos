"""Regression: checkpoint restore must keep the learned edge topology.

Before the fix, restore only updated edges that already existed in a
freshly built forest. In dynamic mode a fresh forest has none, so every
restart dropped all learned connections and nodes rediscovered them.
"""
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_observatory_http import tmpwork  # noqa: E402


class RestoreEdgesTest(unittest.TestCase):
    def test_dynamic_edges_survive_save_restore(self):
        O = tmpwork()
        e = O.Engine(nets=4, capacity=1000000, env_name="seasons",
                     edge_mode="dynamic")
        try:
            for _ in range(8):
                e.step_one()
            before = {k: (x.state, x.w) for k, x in e.forest.edges.items()}
            self.assertTrue(before, "fixture must have grown edges")
            e._save_checkpoint("t")
            saved = e._ckpt_path("t")
        finally:
            e.store.close()
        import shutil
        O2 = tmpwork()
        O2.CKPT_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy(saved, O2.CKPT_DIR / "t.json")
        e2 = O2.Engine(nets=4, capacity=1000000, env_name="seasons",
                       edge_mode="dynamic")
        try:
            e2._restore_checkpoint("t")
            after = {k: (x.state, x.w) for k, x in e2.forest.edges.items()}
            self.assertEqual(after, before)
            retired = {k for k, (s, _) in before.items() if s == "retired"}
            self.assertTrue(retired <= e2.forest._retired)
            self.assertEqual(Counter(s for s, _ in after.values()),
                             Counter(s for s, _ in before.values()))
        finally:
            e2.store.close()


if __name__ == "__main__":
    unittest.main()
