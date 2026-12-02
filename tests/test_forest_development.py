"""ForestDevelopment: the general DevelopmentLoop governing a live Forest."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from brainos.app.runtime import Runtime  # noqa: E402
from brainos.ecology.forest_development import ForestDevelopment  # noqa: E402
from brainos.ecology.seasons import Seasons  # noqa: E402


class ForestDevelopmentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(str(Path(self.tmp.name) / "fd.db"), capacity={"ticks": 100})
        self.forest, self.bid = self.rt.open_forest(
            n_nets=3, hidden=6, capacity={"flops": 50_000_000}, seed=11,
            seasons=Seasons())
        self.regimes = sorted(set(self.forest.seasons.schedule()))

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def data(self, key, tag, n, window):
        seed = 5000 + 17 * window + {"dev-train": 1, "dev-eval": 2}.get(tag, 3)
        train, probe = self.forest.seasons.train_block(key, seed)
        return (train if tag == "dev-train" else probe)[:n]

    def dev(self, **kw):
        d = ForestDevelopment(self.forest, self.rt, self.data, probe_n=20, **kw)
        d.note_ids(n.id for n in self.forest.nets)
        return d

    def overloaded(self):
        ids = [n.id for n in self.forest.nets]
        return {r: [ids[0]] for r in self.regimes}

    def test_window_is_charged_and_budget_stays_balanced(self):
        d = self.dev()
        before = self.rt.store.get("budget", self.bid)["spent"].get("flops", 0)
        report = d.step(0, self.overloaded())
        self.assertTrue(report["ran"])
        spent = self.rt.store.get("budget", self.bid)["spent"].get("flops", 0)
        self.assertGreater(spent, before)
        self.assertEqual(d.flops_charged + d.flops_unfunded, report["flops"])
        self.assertTrue(self.rt.budgets.audit(self.bid)["balanced"])
        self.assertEqual(self.rt.store.find("holding")
                         and [h for h in self.rt.store.find("holding")
                              if h["state"] == "HELD"], [])

    def test_structure_changes_only_through_governed_api_with_new_ids(self):
        d = self.dev(persist=1)
        owners, seen = self.overloaded(), {n.id for n in self.forest.nets}
        changed = []
        for w in range(6):
            r = d.step(w, owners)
            owners = r["owners"] or owners
            changed += r["spawned"] + r["retired"]
            for cid in r["spawned"]:
                self.assertNotIn(cid, seen)          # ids never reused
                seen.add(cid)
                self.assertIn(cid, self.forest.by_id)
            for cid in r["retired"]:
                self.assertNotIn(cid, self.forest.by_id)
                self.assertTrue(self.rt.store.get("archive", cid))
            self.assertTrue(set().union(*owners.values()) <= set(self.forest.by_id))
        self.assertTrue(changed, "an overloaded single owner must develop")
        events = [e for (e,) in self.rt.store.db.execute("SELECT body FROM events")]
        self.assertTrue(any("cell-spawned" in e or "cell-retired" in e for e in events))
        self.assertTrue(self.rt.budgets.audit(self.bid)["balanced"])

    def test_refused_reserve_runs_nothing(self):
        d = self.dev(budget_fraction=1.0)
        rec = self.rt.store.get("budget", self.bid)
        hold = self.rt.budgets.hold(self.bid, self.rt.principal,
                                    {"flops": rec["available"]["flops"]})
        report = d.step(0, self.overloaded())
        self.assertFalse(report["ran"])
        self.assertIsNotNone(report["refused"])
        self.rt.budgets.release(hold)

    def test_state_round_trip(self):
        d = self.dev()
        d.step(0, self.overloaded())
        state = d.snapshot_state()
        again = self.dev()
        again.restore_state(state)
        self.assertEqual(again.snapshot_state(), state)


if __name__ == "__main__":
    unittest.main()
