"""Kernel gates: journal durability, exactly-once effects, epochs, budgets."""
import tempfile
import unittest
from pathlib import Path

from brainos.authority import Authority, Scope
from brainos.contracts import Refused
from brainos.resources import Budgets
from brainos.store import Store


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


if __name__ == "__main__":
    unittest.main()
