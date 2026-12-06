"""The live cyber demo develops through src ForestDevelopment by default."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "demo")]


def engine(**kw):
    import observatory_server as O
    t = Path(tempfile.mkdtemp(prefix="obs-measured-"))
    O.WORK, O.DB_PATH, O.CKPT_DIR = t, t / "live.db", t / "ck"
    kw.setdefault("nets", 1)
    return O.Engine(env_name="cyber", edge_mode="dynamic", **kw)


class MeasuredDevelopmentDemoTest(unittest.TestCase):
    def test_growth_deferral_keeps_bounded_development_available(self):
        e = engine()
        try:
            e.forest.cycle = e.dev_every
            e.organ_reg.auto_regulate = True
            e.organ_reg.defer_growth = True
            report = dict(entry={}, refused=None, ran=False, spawned=[], retired=[])
            with patch.object(e.develop, 'step', return_value=report) as step:
                self.assertEqual(e._measured_development_step(), report)
            step.assert_called_once()
            self.assertEqual(e.develop.loop.max_cells, len(e.forest.nets))
        finally:
            e.store.close()

    def test_router_capacity_request_cannot_bypass_comparative_owner(self):
        e = engine()
        try:
            net = e.forest.nets[0]
            hidden = net.n_hidden
            move = dict(op='grow', cell=net.id, regime=e._regime(),
                        why='repeated prediction shortfall', to=[net.id], **{'from': [net.id]})
            with patch.object(e.router, 'rebalance', return_value=move):
                snap = e.step_one()
            self.assertEqual(net.n_hidden, hidden)
            self.assertEqual(snap['development']['needs'][-1]['target'], net.id)
            self.assertEqual(snap['development']['needs'][-1]['status'], 'awaiting-diagnosis')
            self.assertTrue(e.budgets.audit(e.forest.budget_id)['balanced'])
        finally:
            e.store.close()

    def test_default_is_measured_and_structure_develops_governed(self):
        e = engine()
        try:
            self.assertEqual(e.development, "measured")
            self.assertIsNone(e.devops)
            self.assertIsNotNone(e.develop)
            for _ in range(96):
                snap = e.step_one()
            json.dumps(snap)
            dev = snap["development"]
            self.assertEqual(snap["development_mode"], "measured")
            self.assertTrue(any(w["ran"] for w in dev["windows"]))
            self.assertGreater(dev["flops_charged"], 0)
            kept = [w for w in dev["windows"] if w["kept"]]
            self.assertTrue(kept, "a single overloaded founder must develop")
            # Every structural change went through the governed API.
            kinds = [k for (k,) in e.store.db.execute(
                "SELECT json_extract(body, '$.kind') FROM events")]
            self.assertTrue({"cell-spawned", "cell-retired"} & set(kinds))
            # Router owners only name live cells.
            live = {n.id for n in e.forest.nets}
            for cells in e.router.owners.values():
                self.assertTrue(set(cells) <= live)
            self.assertTrue(e.budgets.audit(e.forest.budget_id)["balanced"])
        finally:
            e.store.close()

    def test_checkpoint_keeps_developed_cells_and_loop_state(self):
        e = engine()
        try:
            for _ in range(96):
                e.step_one()
            ids = sorted(n.id for n in e.forest.nets)
            hw = e.develop.highwater
            e._save_checkpoint("md")
        finally:
            e.store.close()
        import observatory_server as O
        e2 = O.Engine(nets=1, env_name="cyber", edge_mode="dynamic")
        try:
            e2._restore_checkpoint("md")
            self.assertEqual(sorted(n.id for n in e2.forest.nets), ids)
            self.assertEqual(e2.develop.highwater, hw)
            for _ in range(13):
                e2.step_one()
            used = set(ids)
            for r in e2.develop.history[-1:]:
                for cid in r["spawned"]:
                    self.assertNotIn(cid, used)   # ids never reused
        finally:
            e2.store.close()

    def test_legacy_arm_still_available(self):
        e = engine(development="legacy")
        try:
            self.assertIsNone(e.develop)
            self.assertIsNotNone(e.devops)
            snap = e.step_one()
            self.assertIsNone(snap["development"])
            self.assertEqual(snap["development_mode"], "legacy")
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
