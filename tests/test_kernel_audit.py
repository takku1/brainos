"""Gate A kernel regression tests (doc 53): conservation, atomicity,
refusal semantics, reconciliation, replay. Deterministic; no seeds."""
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority, Scope
from brainos.kernel.contracts import Refused
from brainos.kernel.development import spending
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store


def _harness():
    d = tempfile.mkdtemp()
    store = Store(str(Path(d) / "k.db"))
    auth = Authority(store)
    budgets = Budgets(store)
    return store, auth, budgets


class TestKernelAudit(unittest.TestCase):
    def test_carve_conserves_parent_pool(self):
        store, _, budgets = _harness()
        root = budgets.create("operator", {"flops": 1000})
        child = budgets.carve(root, "operator", {"flops": 300})
        self.assertTrue(budgets.audit(root)["balanced"])
        self.assertTrue(budgets.audit(child)["balanced"])
        store.close()

    def test_multikey_charge_is_atomic(self):
        store, _, budgets = _harness()
        bid = budgets.create("operator", {"flops": 100, "ticks": 100})
        hold = budgets.hold(bid, "operator", {"flops": 60, "ticks": 60})
        with self.assertRaises(Refused):
            budgets.charge(hold, {"flops": 60, "ticks": 61})
        rec = store.get("budget", bid)
        self.assertEqual(rec["available"], {"flops": 40, "ticks": 40})
        self.assertEqual(rec["spent"], {"flops": 0, "ticks": 0})
        h = store.get("holding", hold)
        self.assertEqual(h["state"], "HELD")
        self.assertEqual(h["remaining"], {"flops": 60, "ticks": 60})
        store.close()

    def test_spending_releases_on_compute_failure(self):
        store, _, budgets = _harness()
        bid = budgets.create("operator", {"flops": 100})
        hold = budgets.hold(bid, "operator", {"flops": 40})
        def fail():
            raise RuntimeError("boom")
        with self.assertRaises(RuntimeError):
            with spending(budgets, hold, {"flops": 40}, lambda: None):
                fail()
        rec = store.get("budget", bid)
        self.assertEqual(rec["available"], {"flops": 100})
        self.assertEqual(rec["spent"], {"flops": 0})
        store.close()

    def test_permit_scope_mismatch_refuses(self):
        store, auth, _ = _harness()
        tok = auth.issue(Scope("effect", "goal0", "operator", "train"))
        with self.assertRaises(Refused):
            auth.check(tok, "operator", "effect", "goal0", "other-op")
        with self.assertRaises(Refused):
            auth.check(tok, "intruder", "effect", "goal0", "train")
        store.close()

    def test_reconcile_applies_pending_once(self):
        store, _, _ = _harness()
        store.journal_effect("op-1", {"x": 1})
        applied = []
        self.assertEqual(store.reconcile_effects(lambda op, body: applied.append(op)), ["op-1"])
        self.assertEqual(applied, ["op-1"])
        self.assertEqual(store.reconcile_effects(lambda op, body: applied.append(op)), [])
        store.close()

    def test_fund_tops_up_in_place(self):
        store, _, budgets = _harness()
        bid = budgets.create("operator", {"flops": 100})
        hold = budgets.hold(bid, "operator", {"flops": 30})
        budgets.charge(hold, {"flops": 30})
        avail = budgets.fund(bid, "operator", {"flops": 500})
        self.assertEqual(avail, {"flops": 570})
        rec = store.get("budget", bid)
        self.assertEqual(rec["capacity"], {"flops": 600})
        self.assertEqual(rec["spent"], {"flops": 30})
        self.assertTrue(budgets.audit(bid)["balanced"])
        store.close()

    def test_fund_rejects_non_operator(self):
        store, _, budgets = _harness()
        bid = budgets.create("operator", {"flops": 100})
        with self.assertRaises(Refused):
            budgets.fund(bid, "operator", {"flops": 10},
                         issued_by="intruder")
        store.close()

    def test_spending_charges_consumed_cost_on_failure(self):
        from brainos.kernel.development import spending
        store, _, budgets = _harness()
        bid = budgets.create("operator", {"flops": 100})
        hold = budgets.hold(bid, "operator", {"flops": 40})
        with self.assertRaises(RuntimeError):
            with spending(budgets, hold, {"flops": 40}, lambda: None,
                           fail_cost={"flops": 40}):
                raise RuntimeError("mid-train failure")
        rec = store.get("budget", bid)
        self.assertEqual(rec["spent"], {"flops": 40})
        self.assertEqual(rec["available"], {"flops": 60})
        # no stranded HELD reservation
        holds = [h for h in store.find("holding")
                 if h.get("state") == "HELD"]
        self.assertEqual(holds, [])
        self.assertTrue(budgets.audit(bid)["balanced"])
        store.close()

    def test_journal_chain_detects_tamper(self):
        store, _, _ = _harness()
        store.event("probe", v=1)
        store.db.execute("UPDATE events SET body='{\"tampered\":true}' WHERE seq=1")
        with self.assertRaises(Refused):
            store.verify()
        store.close()


if __name__ == "__main__":
    unittest.main()
