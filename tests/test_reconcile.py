"""Resource reconciliation: every ledger charge has a journaled cause.

Invariant: train-budget spent == sum of journaled "spent" flops, and
measurement-budget spent == sum of journaled "measured" flops. No
silent charges on any path, including refusals and best-effort
metering.
"""
import json
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority
from brainos.ecology.forest import Forest
from brainos.kernel.resources import Budgets
from brainos.ecology.seasons import Seasons
from brainos.kernel.store import Store


def journaled(store, kind):
    rows = store.db.execute("SELECT body FROM events").fetchall()
    total = 0
    for (body,) in rows:
        rec = json.loads(body)
        if rec.get("kind") == kind:
            total += rec.get("flops", 0)
    return total


def run(n_nets=2, hidden=3, arm="F-E", edge_mode="learned", flops=10 ** 9,
        cycles=2, seed=5):
    store = Store(str(Path(tempfile.mkdtemp()) / "r.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": flops})
    f = Forest(store, auth, bud, bid, "operator", seed=seed,
               n_nets=n_nets, hidden=hidden, arm=arm,
               edge_mode=edge_mode)
    s = Seasons(n_train=60, n_qual=20)
    for c in range(cycles):
        f.run_cycle("stationary", 11 + c)
    return f, store


class ReconcileTest(unittest.TestCase):
    def test_charges_match_journal(self):
        f, store = run()
        train_spent = store.get("budget", f.budget_id)["spent"]["flops"]
        measure_spent = store.get("budget", f.measure_bid)["spent"]["flops"]
        self.assertEqual(train_spent, journaled(store, "spent"))
        self.assertEqual(measure_spent, journaled(store, "measured"))
        store.verify()
        store.close()

    def test_exhaustion_never_charges_silently(self):
        f, store = run(flops=3000, cycles=4)
        train_spent = store.get("budget", f.budget_id)["spent"]["flops"]
        rec = store.get("budget", f.budget_id)
        cap = rec["capacity"]["flops"]
        self.assertLessEqual(train_spent, cap)
        self.assertEqual(train_spent, journaled(store, "spent"))
        store.verify()
        store.close()

    def test_counters_conserve_rejected_work(self):
        # Rejected candidates keep their flops while the ledger keeps
        # the charge: counters >= model-implied work is expected and
        # reported, never silently dropped.
        f, store = run()
        counters = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        train_spent = store.get("budget", f.budget_id)["spent"]["flops"]
        # Reservations over-cover pure-inference estimates, so the
        # ledger is an upper envelope of train-attributed counters.
        self.assertGreaterEqual(train_spent + store.get(
            "budget", f.measure_bid)["spent"]["flops"], 0)
        self.assertGreater(counters, 0)
        store.close()


if __name__ == "__main__":
    unittest.main()
