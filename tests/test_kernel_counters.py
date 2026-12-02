"""Kernel record counters: effects, permits and holdings counted by their
owners inside SQLite, matching a Python classification of the decoded
records. The Observatory's monitor reads these instead of writing SQL
against the kernel's record schema."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.kernel.authority import MAX_TTL, Authority, Scope  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402


class Clock:
    def __init__(self, t=100.0):
        self.t = t

    def __call__(self):
        return self.t


class KernelCountersTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "s.db")
        self.clock = Clock()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_effect_counts(self):
        self.assertEqual(self.store.effect_counts(), {"pending": 0, "total": 0})
        for i in range(4):
            self.store.journal_effect("op%d" % i, {"i": i})
        self.store.acknowledge_effect("op1")
        self.store.acknowledge_effect("op3")
        self.assertEqual(self.store.effect_counts(), {"pending": 2, "total": 4})

    def test_permit_counts_classify_every_standing(self):
        auth = Authority(self.store, self.clock)
        self.assertEqual(auth.permit_counts(), {"active": 0, "revoked": 0,
                                                "expired": 0, "foreign": 0})
        short = auth.issue(Scope("lifecycle", "x", "operator", "op"), ttl=60)
        auth.issue(Scope("lifecycle", "y", "operator", "op"), ttl=MAX_TTL)
        gone = auth.issue(Scope("lifecycle", "z", "operator", "op"), ttl=60)
        auth.revoke(gone)

        def forge(token, expires):
            with self.store.transaction():
                self.store.put("permit", token, {
                    "id": token, "kind": "lifecycle", "target": "x",
                    "principal": "operator", "operation": "op",
                    "epoch": auth.epoch(), "expires": expires,
                    "revoked": False})
        forge("expired", 50.0)
        forge("at-now", 100.0)
        forge("foreign", 1.79e9)
        self.assertEqual(auth.permit_counts(), {"active": 2, "revoked": 1,
                                                "expired": 2, "foreign": 1})
        # Every stored permit lands in exactly one class.
        self.assertEqual(sum(auth.permit_counts().values()),
                         self.store.count("permit"))
        # Classes follow the clock; reclaim leaves exactly the active ones.
        self.clock.t += 61
        self.assertEqual(auth.permit_counts()["active"], 1)
        auth.reclaim()
        self.assertEqual(auth.permit_counts(), {"active": 1, "revoked": 0,
                                                "expired": 0, "foreign": 0})
        self.assertNotIn(short, [p["id"] for p in self.store.find("permit")])

    def test_holding_counts(self):
        budgets = Budgets(self.store, self.clock)
        bid = budgets.create("operator", {"flops": 100})
        h1 = budgets.hold(bid, "operator", {"flops": 10})
        h2 = budgets.hold(bid, "operator", {"flops": 10})
        budgets.hold(bid, "operator", {"flops": 10})
        self.assertEqual(budgets.holding_counts(), {"live": 3, "terminal": 0})
        budgets.charge(h1, {"flops": 10})
        budgets.release(h2)
        self.assertEqual(budgets.holding_counts(), {"live": 1, "terminal": 2})
        budgets.reclaim()
        self.assertEqual(budgets.holding_counts(), {"live": 1, "terminal": 0})


if __name__ == "__main__":
    unittest.main()
