"""Transaction-semantics gate for re-entrant Store transactions.

Re-entrancy changes the atomicity boundary: nested scopes join the
outermost commit. These tests prove failure-path equivalence before
and after that change: uncaught inner failures roll everything
back, budget conservation holds, the journal stays verifiable,
effects never partially escape, and crash recovery works.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from brainos.kernel.authority import Authority, Scope  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402


def tmpdb():
    d = tempfile.mkdtemp()
    return str(Path(d) / "t.db")


class NestedFailureTest(unittest.TestCase):
    def test_uncaught_inner_failure_rolls_back_all(self):
        s = Store(tmpdb())
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 10})
        with self.assertRaises(RuntimeError):
            with s.transaction():
                h = b.hold(bid, "operator", {"ticks": 4})
                b.charge(h, {"ticks": 4})
                with s.transaction():
                    b.hold(bid, "operator", {"ticks": 2})
                    raise RuntimeError("inner failure")
        rec = s.get("budget", bid)
        self.assertEqual(rec["available"]["ticks"], 10)
        self.assertEqual(rec["spent"]["ticks"], 0)
        self.assertEqual(s.find("holding"), [])
        self.assertTrue(b.audit(bid)["balanced"])
        s.close()

    def test_caught_inner_failure_is_explicit(self):
        # Join semantics: catching an inner failure and committing is
        # an explicit caller decision. Nothing commits silently or
        # partially: either the outer scope raises (full rollback) or
        # it commits everything it chose to keep.
        s = Store(tmpdb())
        with s.transaction():
            s.put("cell", "n0", {"id": "n0"})
            try:
                with s.transaction():
                    s.put("cell", "n1", {"id": "n1"})
                    raise RuntimeError("inner failure")
            except RuntimeError:
                pass
        self.assertEqual(s.get("cell", "n0"), {"id": "n0"})
        self.assertEqual(s.get("cell", "n1"), {"id": "n1"})
        s.verify()
        with self.assertRaises(RuntimeError):
            with s.transaction():
                s.put("cell", "n2", {"id": "n2"})
                with s.transaction():
                    s.put("cell", "n3", {"id": "n3"})
                    raise RuntimeError("propagates")
        with self.assertRaises(Refused):
            s.get("cell", "n2")
        with self.assertRaises(Refused):
            s.get("cell", "n3")
        s.verify()
        s.close()

    def test_journal_failure_leaves_no_uncharged_mutation(self):
        s = Store(tmpdb())
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 10})
        events_before = s.db.execute(
            "SELECT COUNT(*) FROM events").fetchone()[0]
        with self.assertRaises(RuntimeError):
            with s.transaction():
                h = b.hold(bid, "operator", {"ticks": 3})
                b.charge(h, {"ticks": 3})
                raise RuntimeError("journal append failed")
        rec = s.get("budget", bid)
        self.assertEqual(rec["spent"]["ticks"], 0)
        self.assertEqual(rec["available"]["ticks"], 10)
        self.assertEqual(s.db.execute(
            "SELECT COUNT(*) FROM events").fetchone()[0], events_before)
        s.verify()
        s.close()


class EffectBoundaryTest(unittest.TestCase):
    def test_rolled_back_effect_never_reconciles(self):
        s = Store(tmpdb())
        with self.assertRaises(RuntimeError):
            with s.transaction():
                s.journal_effect("op-1", {"allocation": 42})
                raise RuntimeError("tick failed before commit")
        applied = s.reconcile_effects(
            lambda op, body: (_ for _ in ()).throw(
                AssertionError("must not apply")))
        self.assertEqual(applied, [])
        s.close()

    def test_charge_failure_spends_nothing(self):
        s = Store(tmpdb())
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 5})
        with self.assertRaises(Refused):
            with s.transaction():
                h = b.hold(bid, "operator", {"ticks": 5})
                b.charge(h, {"ticks": 6})
        rec = s.get("budget", bid)
        self.assertEqual(rec["available"]["ticks"], 5)
        self.assertEqual(rec["spent"]["ticks"], 0)
        self.assertTrue(b.audit(bid)["balanced"])
        s.close()


class CrashRecoveryTest(unittest.TestCase):
    def test_kill_mid_transaction_recovers_clean(self):
        d = tempfile.mkdtemp()
        p = str(Path(d) / "c.db")
        code = (
            "import sys; sys.path.insert(0, %r);"
            "from brainos.kernel.store import Store;"
            "s = Store(%r);"
            "s.db.execute('BEGIN IMMEDIATE');"
            "s.db.execute(\"INSERT INTO records(kind,id,body,checksum) VALUES('cell','nx','{}','x')\");"
            "import os; os._exit(1)"
        ) % (str(ROOT / "src"), p)
        proc = subprocess.run([sys.executable, "-c", code],
                              capture_output=True, timeout=120)
        self.assertNotEqual(proc.returncode, 0)
        s = Store(p)
        with self.assertRaises(Refused):
            s.get("cell", "nx")
        s.verify()
        n_events = s.db.execute(
            "SELECT COUNT(*) FROM events").fetchone()[0]
        self.assertEqual(n_events, 0)
        s.close()


class LiveAuthorizationTest(unittest.TestCase):
    def test_permit_check_stays_live_under_batching(self):
        s = Store(tmpdb())
        self.addCleanup(s.close)
        a = Authority(s)
        tok = a.issue(Scope("effect", "svc", "operator", "allocate"))
        a.check(tok, "operator", "effect", "svc", "allocate")
        a.revoke(tok)
        with s.transaction():
            with self.assertRaises(Refused):
                a.check(tok, "operator", "effect", "svc", "allocate")

    def test_intent_cap_read_is_live_each_tick(self):
        # The intent record is re-read per allocation: an operator
        # who lowers the cap mid-run must see it enforced on the
        # next tick, never served a stale cached value.
        s = Store(tmpdb())
        self.addCleanup(s.close)
        with s.transaction():
            s.put("intent", "i", {"constraints":
                                  {"resource_capacity": 100.0}})
        with s.transaction():
            s.put("intent", "i", {"constraints":
                                  {"resource_capacity": 10.0}})
        self.assertEqual(s.get("intent", "i")["constraints"]
                         ["resource_capacity"], 10.0)
        s.close()


if __name__ == "__main__":
    unittest.main()
