"""Kernel gates: journal durability, exactly-once effects, epochs, budgets."""
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority, Scope
from brainos.kernel.contracts import Refused
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store


def tmpdb():
    d = tempfile.mkdtemp()
    return str(Path(d) / "k.db")


class JournalTest(unittest.TestCase):
    def test_chain_verifies_and_effect_reconciles_once(self):
        p = tmpdb()
        s = Store(p)
        s.journal_effect("op-1", {"to": "x", "v": 1})
        # Simulate crash: never acked. Reopen, reconcile applies once.
        s.close()
        s2 = Store(p)
        seen = []
        applied = s2.reconcile_effects(lambda op, body: seen.append((op, body)))
        self.assertEqual(applied, ["op-1"])
        self.assertEqual(s2.reconcile_effects(lambda op, b: seen.append(op)), [])
        self.assertEqual(len(seen), 1)
        s2.close()

    def test_exclusive_ownership(self):
        p = tmpdb()
        s = Store(p)
        with self.assertRaises(Refused):
            Store(p)
        s.close()


class AuthorityTest(unittest.TestCase):
    def test_epoch_cut_invalidates_permits(self):
        p = tmpdb()
        s = Store(p)
        a = Authority(s)
        tok = a.issue(Scope("task", "cell-a", "operator", "run"))
        a.check(tok, "operator", "task", "cell-a", "run")
        a.cut_epoch()
        with self.assertRaises(Refused):
            a.check(tok, "operator", "task", "cell-a", "run")
        s.close()

    def test_wrong_principal_refused(self):
        p = tmpdb()
        s = Store(p)
        a = Authority(s)
        tok = a.issue(Scope("task", "cell-a", "operator", "run"))
        with self.assertRaises(Refused):
            a.check(tok, "intruder", "task", "cell-a", "run")
        s.close()


class BudgetTest(unittest.TestCase):
    def test_hold_charge_and_insufficient(self):
        p = tmpdb()
        s = Store(p)
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 4})
        h = b.hold(bid, "operator", {"ticks": 3})
        b.charge(h, {"ticks": 3})
        with self.assertRaises(Refused):
            b.hold(bid, "operator", {"ticks": 2})
        # developmental principal cannot mint
        with self.assertRaises(Refused):
            b.create("cell-x", {"ticks": 9}, issued_by="cell-x")
        s.close()

    def test_carve_funds_child_from_pool(self):
        s = Store(tmpdb())
        b = Budgets(s)
        pool = b.create("operator", {"flops": 1000})
        child = b.carve(pool, "operator", {"flops": 300})
        self.assertEqual(s.get("budget", pool)["available"]["flops"], 700)
        h = b.hold(child, "operator", {"flops": 100})
        b.charge(h, {"flops": 100})
        rec = s.get("budget", child)
        self.assertEqual(rec["available"]["flops"], 200)
        self.assertEqual(rec["spent"]["flops"], 100)
        self.assertEqual(rec["parent"], pool)
        s.close()

    def test_carve_refuses_overdraft_and_cross_unit(self):
        s = Store(tmpdb())
        b = Budgets(s)
        pool = b.create("operator", {"flops": 100})
        with self.assertRaises(Refused):
            b.carve(pool, "operator", {"flops": 101})
        with self.assertRaises(Refused):
            b.carve(pool, "operator", {"ticks": 10})
        with self.assertRaises(Refused):
            b.carve(pool, "intruder", {"flops": 10})
        s.close()

    def test_audit_balances_nested_pool_with_live_hold(self):
        s = Store(tmpdb())
        b = Budgets(s)
        pool = b.create("operator", {"flops": 1000})
        mid = b.carve(pool, "operator", {"flops": 600})
        leaf = b.carve(mid, "operator", {"flops": 200})
        h1 = b.hold(leaf, "operator", {"flops": 50})
        b.charge(h1, {"flops": 50})       # leaf: avail 150 spent 50
        h2 = b.hold(mid, "operator", {"flops": 100})  # live hold: 100
        rep = b.audit(pool)
        self.assertTrue(rep["balanced"], rep)
        self.assertEqual(rep["budgets"], 3)
        self.assertEqual(rep["detail"]["flops"]["held"], 100)
        self.assertEqual(rep["detail"]["flops"]["accounted"], 900)
        b.release(h2)
        self.assertTrue(b.audit(pool)["balanced"])
        s.close()

    def test_audit_legacy_minted_root_balances(self):
        s = Store(tmpdb())
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 4})
        h = b.hold(bid, "operator", {"ticks": 3})
        b.charge(h, {"ticks": 2})
        rep = b.audit(bid)  # holding keeps 1, available 1, spent 2
        self.assertTrue(rep["balanced"], rep)
        s.close()


if __name__ == "__main__":
    unittest.main()
