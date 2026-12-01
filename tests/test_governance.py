"""kernel.governance.governed: the one permit -> hold -> execute ->
charge(actual) -> release -> journal primitive."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.kernel.authority import Authority  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
from brainos.kernel.governance import governed  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402


class GovernedTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(Path(tempfile.mkdtemp(prefix="gov-")) / "k.db")
        self.budgets = Budgets(self.store)
        self.auth = Authority(self.store)
        self.bid = self.budgets.create("op", {"flops": 1000})

    def tearDown(self):
        self.store.close()

    def run_op(self, **kw):
        base = dict(kind="effect", target="t", operation="op", cap=100,
                    do=lambda: "ok")
        base.update(kw)
        return governed(self.store, self.budgets, self.auth, "op",
                        self.bid, **base)

    def budget(self):
        return self.store.get("budget", self.bid)

    def events(self):
        return [json.loads(b) for (b,) in self.store.db.execute(
            "SELECT body FROM events ORDER BY seq")]

    def test_charges_actual_and_releases_remainder(self):
        self.assertEqual(self.run_op(cost=lambda r: 30), "ok")
        b = self.budget()
        self.assertEqual(b["spent"]["flops"], 30)
        self.assertEqual(b["available"]["flops"], 970)

    def test_failure_without_fail_cost_releases_everything(self):
        def boom():
            raise RuntimeError("x")
        with self.assertRaises(RuntimeError):
            self.run_op(do=boom)
        b = self.budget()
        self.assertEqual(b["spent"]["flops"], 0)
        self.assertEqual(b["available"]["flops"], 1000)

    def test_failure_with_fail_cost_is_expenditure(self):
        def boom():
            raise RuntimeError("x")
        with self.assertRaises(RuntimeError):
            self.run_op(do=boom, fail_cost=40)
        b = self.budget()
        self.assertEqual(b["spent"]["flops"], 40)
        self.assertEqual(b["available"]["flops"], 960)

    def test_unfunded_never_executes(self):
        ran = []
        with self.assertRaises(Refused):
            self.run_op(cap=5000, do=lambda: ran.append(1))
        self.assertEqual(ran, [])

    def test_journal_after_charge_carries_actual(self):
        self.run_op(cost=25, journal=lambda r, a: ("did", {"what": r}))
        ev = self.events()[-1]
        self.assertIn("did", json.dumps(ev))
        self.assertIn('"flops": 25', json.dumps(ev))

    def test_unpriced_operation_still_needs_permit(self):
        self.assertEqual(self.run_op(cap=0), "ok")
        self.assertEqual(self.budget()["spent"]["flops"], 0)


if __name__ == "__main__":
    unittest.main()
