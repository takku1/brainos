"""Regressions for the engine-foundation repairs (doc 123).

Each test pins one defect found by profiling a copy of the live store:
SQL-side record queries, permits from a foreign clock domain, linear
budget audits, one training-budget identity under recurring income,
budget and runtime-clock continuity across restore, and the recent
sender readout.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from brainos.kernel.authority import MAX_TTL, Authority, Scope
from brainos.kernel.contracts import Refused
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class StoreQueryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "s.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_find_filters_match_python_filtering(self):
        with self.store.transaction():
            for i in range(20):
                self.store.put("thing", f"t{i}", {
                    "id": f"t{i}", "state": ("A", "B")[i % 2],
                    "flag": i % 3 == 0, "n": i})
        everything = self.store.find("thing")
        self.assertEqual(len(everything), 20)
        for state in ("A", "B"):
            self.assertEqual(
                sorted(r["id"] for r in self.store.find("thing", state=state)),
                sorted(r["id"] for r in everything if r["state"] == state))
        self.assertEqual(
            sorted(r["id"] for r in self.store.find("thing", flag=True, state="A")),
            sorted(r["id"] for r in everything if r["flag"] and r["state"] == "A"))
        self.assertEqual(self.store.find("thing", n=7)[0]["id"], "t7")

    def test_find_refuses_unsafe_or_null_filters(self):
        with self.assertRaises(Refused):
            self.store.find("thing", **{"state') OR 1=1 --": "x"})
        with self.assertRaises(Refused):
            self.store.find("thing", state=None)

    def test_counts_and_event_count(self):
        with self.store.transaction():
            self.store.put("a", "1", {"id": "1"})
            self.store.put("a", "2", {"id": "2"})
            self.store.put("b", "1", {"id": "1"})
        self.assertEqual(self.store.count("a"), 2)
        self.assertEqual(self.store.count(), {"a": 2, "b": 1})
        before = self.store.event_count()
        for i in range(5):
            self.store.event("ping", i=i)
        self.assertEqual(self.store.event_count(), before + 5)
        (n,) = self.store.db.execute("SELECT COUNT(*) FROM events").fetchone()
        self.assertEqual(self.store.event_count(), n)


class PermitClockDomainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "s.db")
        self.clock = Clock(100.0)
        self.auth = Authority(self.store, self.clock)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def _forge(self, token, expires, revoked=False):
        with self.store.transaction():
            self.store.put("permit", token, {
                "id": token, "kind": "lifecycle", "target": "x",
                "principal": "operator", "operation": "op",
                "epoch": self.auth.epoch(), "expires": expires,
                "revoked": revoked})

    def test_wall_clock_permit_refused_under_logical_clock(self):
        # A permit stamped by time.time() replayed under a logical clock
        # that restarted near zero would otherwise stay valid for decades.
        self._forge("foreign", 1.79e9)
        with self.assertRaises(Refused):
            self.auth.check("foreign", "operator", "lifecycle", "x", "op")

    def test_normal_permit_still_valid_until_expiry(self):
        tok = self.auth.issue(Scope("lifecycle", "x", "operator", "op"), ttl=MAX_TTL)
        self.auth.check(tok, "operator", "lifecycle", "x", "op")
        self.clock.t += MAX_TTL
        with self.assertRaises(Refused):
            self.auth.check(tok, "operator", "lifecycle", "x", "op")

    def test_reclaim_removes_dead_and_foreign_keeps_live(self):
        live = self.auth.issue(Scope("lifecycle", "x", "operator", "op"), ttl=60)
        self._forge("expired", 50.0)
        self._forge("revoked", 150.0, revoked=True)
        self._forge("foreign", 1.79e9)
        self.assertEqual(self.auth.reclaim(), 3)
        self.assertEqual([p["id"] for p in self.store.find("permit")], [live])
        self.auth.check(live, "operator", "lifecycle", "x", "op")


class BudgetAuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "s.db")
        self.budgets = Budgets(self.store, Clock())

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_audit_covers_exactly_the_subtree(self):
        root = self.budgets.create("operator", {"flops": 1000})
        child = self.budgets.carve(root, "operator", {"flops": 400})
        grandchild = self.budgets.carve(child, "operator", {"flops": 100})
        for _ in range(50):   # unrelated pools must not enter the audit
            self.budgets.create("operator", {"flops": 7})
        hold = self.budgets.hold(grandchild, "operator", {"flops": 30})
        self.budgets.charge(hold, {"flops": 10})
        live = self.budgets.hold(child, "operator", {"flops": 5})
        result = self.budgets.audit(root)
        self.assertTrue(result["balanced"])
        self.assertEqual(result["budgets"], 3)
        self.assertEqual(result["detail"]["flops"]["held"], 25)
        self.budgets.release(live)
        self.assertTrue(self.budgets.audit(root)["balanced"])

    def test_audit_detects_imbalance_and_unknown_root(self):
        root = self.budgets.create("operator", {"flops": 100})
        rec = self.store.get("budget", root)
        rec["available"]["flops"] += 1
        with self.store.transaction():
            self.store.put("budget", root, rec)
        self.assertFalse(self.budgets.audit(root)["balanced"])
        with self.assertRaises(Refused):
            self.budgets.audit("missing")

    def test_retire_closes_pool_but_keeps_history(self):
        root = self.budgets.create("operator", {"flops": 100})
        hold = self.budgets.hold(root, "operator", {"flops": 30})
        with self.assertRaises(Refused):          # live reservation
            self.budgets.retire(root, "operator")
        self.budgets.charge(hold, {"flops": 30})
        self.assertTrue(self.budgets.retire(root, "operator", reason="t"))
        self.assertFalse(self.budgets.retire(root, "operator"))   # idempotent
        for op in (lambda: self.budgets.hold(root, "operator", {"flops": 1}),
                   lambda: self.budgets.fund(root, "operator", {"flops": 1}),
                   lambda: self.budgets.carve(root, "operator", {"flops": 1})):
            with self.assertRaises(Refused):
                op()
        rec = self.store.get("budget", root)
        self.assertEqual((rec["spent"]["flops"], rec["available"]["flops"]), (30, 70))
        self.assertTrue(self.budgets.audit(root)["balanced"])

    def test_subtree_walk_uses_parent_index(self):
        from brainos.kernel.resources import SUBTREE_SQL
        plan = " ".join(row[3] for row in self.store.db.execute(
            "EXPLAIN QUERY PLAN " + SUBTREE_SQL, ("x",)))
        self.assertIn("idx_budget_parent", plan)
        self.assertNotIn("SCAN r", plan)


class ObservatoryContinuityTest(unittest.TestCase):
    def setUp(self):
        import observatory_server as O
        self.O = O
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.config = patch.multiple(O, WORK=root, DB_PATH=root / "live.db",
                                     CKPT_DIR=root / "checkpoints")
        self.config.start()
        self.e = O.Engine(nets=1, env_name="cyber", edge_mode="dynamic")
        self.e.running = True

    def tearDown(self):
        self.e.store.close()
        self.config.stop()
        self.tmp.cleanup()

    def test_recurring_income_keeps_one_budget_identity(self):
        bid = self.e.budget_id
        before = self.e.store.count("budget")
        for _ in range(6):
            self.e.step_one()
        self.assertEqual(self.e.budget_id, bid)
        self.assertEqual(self.e.forest.budget_id, bid)
        self.assertEqual(self.e.store.count("budget"), before)
        self.assertTrue(self.e.budgets.audit(bid)["balanced"])

    def test_restore_resumes_training_budget_and_clock(self):
        for _ in range(4):
            self.e.step_one()
        bid, clock, reserves = self.e.budget_id, self.e._rt_clock, self.e.treasury.reserves()
        budgets_before = self.e.store.count("budget")
        self.e._save_checkpoint("t")
        self.e._restore_checkpoint("t")
        self.assertEqual(self.e.budget_id, bid)
        self.assertEqual(self.e.forest.budget_id, bid)
        self.assertEqual(self.e.treasury.reserves(), reserves)   # no free refill
        self.assertEqual(self.e._rt_clock, clock)        # never resets to 1.0
        self.assertEqual(self.e.store.count("budget"), budgets_before)
        self.e.step_one()
        self.assertGreater(self.e._rt_clock, clock)

    def test_orphan_pools_retired_live_pools_untouched(self):
        orphans = [self.e.budgets.create("operator", {"flops": 50})
                   for _ in range(5)]
        live = self.e.treasury.live_ids()
        self.assertEqual(self.e.treasury.retire_orphans(), 5)
        for bid in orphans:
            self.assertTrue(self.e.store.get("budget", bid)["retired"])
        for bid in live:
            self.assertFalse(self.e.store.get("budget", bid).get("retired"))
        self.assertEqual(self.e.treasury.retire_orphans(), 0)
        self.e.step_one()                       # engine still spends

    def test_restore_keeps_population_order(self):
        from brainos.ecology.nets import TinyNet
        f = self.e.forest
        for cid in ("n9", "n10"):        # id order differs from birth order
            f.add_net(TinyNet(cid, f.nets[0].n_in, self.e.hidden, 1000 + len(f.nets)))
        order = [n.id for n in f.nets]
        self.e._save_checkpoint("t")
        self.e._restore_checkpoint("t")
        self.assertEqual([n.id for n in self.e.forest.nets], order)

    def test_old_checkpoint_clock_is_monotonic(self):
        restored = self.O.Engine._restored_clock
        self.assertEqual(restored({"cycle": 17000}), 17001.0)
        self.assertEqual(restored({"cycle": 10, "rt_clock": 500.0}), 500.0)
        self.assertEqual(restored({"cycle": 10, "rt_clock": 3.0}), 11.0)


class StaleBufferTest(unittest.TestCase):
    def test_remove_net_drops_its_edges_stale_buffers(self):
        import observatory_server as O
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.multiple(O, WORK=root, DB_PATH=root / "live.db",
                                CKPT_DIR=root / "ck"):
                e = O.Engine(nets=3, env_name="seasons", edge_mode="dynamic")
            try:
                f = e.forest
                a, b, c = (n.id for n in f.nets[:3])
                f._stale = {"e%s->%s" % (a, b): [[0.1]], "e%s->%s" % (b, a): [[0.2]],
                            "e%s->%s" % (a, c): [[0.3]]}
                f.remove_net(b)
                self.assertEqual(list(f._stale), ["e%s->%s" % (a, c)])
            finally:
                e.store.close()


class RegulatorStateTest(unittest.TestCase):
    def test_streak_survives_restore_and_history_is_bounded(self):
        from brainos.cognition.regulation import Regulator
        reg = Regulator(persist=3)
        for _ in range(2):
            reg.observe("population", {"diagnosis": "unresolved"})
        for i in range(Regulator.HISTORY_KEEP + 50):
            reg._note(("population", None, str(i)))
        self.assertEqual(len(reg.history), Regulator.HISTORY_KEEP)
        import json
        again = Regulator(persist=3)
        again.restore(json.loads(json.dumps(reg.state())))
        self.assertEqual(again.streak, {"population": 2})
        self.assertEqual(again.history, reg.history)
        again.observe("population", {"diagnosis": "unresolved"})
        self.assertEqual(again.streak["population"], 3)   # growth now eligible


class RecentSenderTest(unittest.TestCase):
    def test_repeat_sender_moves_to_end_and_list_is_bounded(self):
        from observatory.runtime_bridge import _cell_step
        state = {"id": "c", "recent_from": ["a", "b", "c"]}
        state, _ = _cell_step(state, {}, [{"from": "a"}])
        self.assertEqual(state["recent_from"], ["b", "c", "a"])
        state, _ = _cell_step(state, {}, [{"from": f"x{i}"} for i in range(10)])
        self.assertEqual(len(state["recent_from"]), 8)
        self.assertEqual(state["recent_from"][-1], "x9")


class IncrementalJournalVerifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "j.db"
        store = Store(self.path)
        for i in range(20):
            store.event("tick", i=i)
        store.close()

    def tearDown(self):
        self.tmp.cleanup()

    def _open(self):
        return Store(self.path)

    def test_open_hashes_only_new_events(self):
        store = self._open()            # marks tip after full first pass
        for i in range(5):
            store.event("tock", i=i)
        store.close()
        store = self._open()
        self.assertEqual(store.verify(full=False), 0)   # already verified
        self.assertEqual(store.verify(), 25)            # full on demand
        store.close()

    def test_tampered_tip_refused_on_open(self):
        store = self._open()
        store.db.execute("UPDATE events SET body='{}' WHERE seq=20")
        store.close()
        with self.assertRaises(Refused):
            self._open()

    def test_rewritten_chain_refused_on_open(self):
        from brainos.kernel.contracts import digest
        store = self._open()
        prev = "genesis"   # recompute a consistent but different chain
        for seq, body in store.db.execute(
                "SELECT seq, body FROM events ORDER BY seq").fetchall():
            if seq == 3:
                body = '{"kind":"forged"}'
            chk = digest({"seq": seq, "body": body, "previous": prev})
            store.db.execute("UPDATE events SET body=?, previous=?, checksum=?"
                             " WHERE seq=?", (body, prev, chk, seq))
            prev = chk
        store.close()
        with self.assertRaises(Refused):
            self._open()

    def test_old_inplace_edit_needs_full_verify(self):
        store = self._open()
        store.db.execute("UPDATE events SET body='{}' WHERE seq=2")
        with self.assertRaises(Refused):
            store.verify()
        store.close()


if __name__ == "__main__":
    unittest.main()
