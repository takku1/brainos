"""Reclamation: terminal holdings and dead permits are removable.

Live data (observatory live.db: ~170k holdings, ~12k permits) showed
terminal records accumulate forever because every spend mints a
holding and nothing deletes it. Reclaim removes only records that
carry no funds and grant no rights, so audits stay balanced and
refusals stay refusals.
"""
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority, Scope
from brainos.kernel.contracts import Refused
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store


def tmpdb():
    d = tempfile.mkdtemp()
    return str(Path(d) / "r.db")


class HoldingReclaimTest(unittest.TestCase):
    def test_reclaim_removes_terminal_holdings_only(self):
        s = Store(tmpdb())
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 10})
        spent_hold = b.hold(bid, "operator", {"ticks": 4})
        b.charge(spent_hold, {"ticks": 4})
        released_hold = b.hold(bid, "operator", {"ticks": 3})
        b.release(released_hold)
        live_hold = b.hold(bid, "operator", {"ticks": 2})
        before = b.audit(bid)
        self.assertTrue(before["balanced"])
        removed = b.reclaim()
        self.assertEqual(removed, 2)
        remaining = {h["id"] for h in s.find("holding")}
        self.assertEqual(remaining, {live_hold})
        after = b.audit(bid)
        self.assertTrue(after["balanced"])
        self.assertEqual(after, before)
        s.close()

    def test_reclaim_empty_when_nothing_terminal(self):
        s = Store(tmpdb())
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 4})
        b.hold(bid, "operator", {"ticks": 2})
        self.assertEqual(b.reclaim(), 0)
        s.close()


class PermitReclaimTest(unittest.TestCase):
    def test_reclaim_removes_revoked_and_expired_only(self):
        s = Store(tmpdb())
        tick = [1000.0]
        a = Authority(s, clock=lambda: tick[0])
        live = a.issue(Scope("task", "cell-a", "operator", "run"), ttl=300)
        revoked = a.issue(Scope("task", "cell-b", "operator", "run"), ttl=300)
        a.revoke(revoked)
        short = a.issue(Scope("task", "cell-c", "operator", "run"), ttl=100)
        tick[0] += 200.0  # short (ttl 100) expired; live (ttl 300) valid
        removed = a.reclaim()
        self.assertEqual(removed, 2)
        # Live permit still checks out.
        a.check(live, "operator", "task", "cell-a", "run")
        # Deleted tokens still refuse, just with a different reason.
        for tok in (revoked, short):
            with self.assertRaises(Refused):
                a.check(tok, "operator", "task", "cell-a", "run")
        s.close()


if __name__ == "__main__":
    unittest.main()
