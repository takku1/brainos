"""Runtime integration: populations inside runtime governance.

open_forest() is the E7 integrated path: a Forest sharing the
runtime's store/authority (operation-bound permits issued by the
runtime work) with a SEPARATE training budget from the scheduler's
tick budget. Capacity is required and explicit.
"""
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.contracts import Refused
from brainos.app.runtime import Runtime
from brainos.ecology.seasons import Seasons


def tmpdb(name):
    return str(Path(tempfile.mkdtemp()) / name)


class OpenForestTest(unittest.TestCase):
    def test_capacity_required(self):
        rt = Runtime(tmpdb("r.db"), capacity={"ticks": 100})
        try:
            with self.assertRaises(Refused):
                rt.open_forest()
        finally:
            rt.close()

    def test_population_trains_inside_runtime(self):
        rt = Runtime(tmpdb("r2.db"), capacity={"ticks": 100000})
        try:
            f, bid = rt.open_forest(n_nets=4, hidden=4, arm="F0",
                                    capacity={"flops": 10 ** 9})
            self.assertNotEqual(bid, rt.budget_id)
            f.run_cycle("stationary", 11)
            self.assertGreater(sum(f.slot_counts.values()), 0)
            # training spend lands on the population budget, never the
            # scheduler's tick budget
            self.assertGreater(
                rt.store.get("budget", bid)["spent"]["flops"], 0)
            self.assertEqual(
                rt.store.get("budget", rt.budget_id)["spent"]
                .get("flops", 0), 0)
            # runtime-issued permits authorize forest operations
            tok = rt.permit("lifecycle", "n0", "promote")
            rt.authority.check(tok, "operator", "lifecycle", "n0",
                               "promote")
        finally:
            rt.close()

    def test_population_carves_from_shared_pool(self):
        rt = Runtime(tmpdb("r4.db"), capacity={"ticks": 100000},
                     flops_capacity={"flops": 1000000})
        try:
            self.assertIsNotNone(rt.flops_pool_id)
            f, bid = rt.open_forest(n_nets=4, hidden=4, arm="F0",
                                    capacity={"flops": 300000})
            self.assertEqual(
                f.store.get("budget", bid).get("parent"),
                rt.flops_pool_id)
            f.run_cycle("stationary", 11)
            rep = rt.budgets.audit(rt.flops_pool_id)
            self.assertTrue(rep["balanced"], rep)
            spent = f.store.get("budget", bid)["spent"]["flops"]
            self.assertGreater(spent, 0)
            pool = f.store.get("budget", rt.flops_pool_id)
            self.assertEqual(pool["available"]["flops"],
                             1000000 - 300000)
        finally:
            rt.close()

    def test_growth_and_dynamic_modes_available(self):
        rt = Runtime(tmpdb("r3.db"), capacity={"ticks": 100000})
        try:
            f, _ = rt.open_forest(n_nets=3, hidden=3, arm="F-E",
                                   edge_mode="dynamic", growth=True,
                                   capacity={"flops": 10 ** 9})
            self.assertEqual(f.edges, {})
            self.assertTrue(f.growth)
            s = Seasons(n_train=60, n_qual=20)
            train, probe = s.train_block("stationary", 11)
            f.run_custom_cycle(train, probe)
            kinds = [r["kind"] for r in self._events(f.store)]
            self.assertIn("edge-discovery", kinds)
        finally:
            rt.close()

    def _events(self, store):
        import json
        return [json.loads(b) for (b,) in
                store.db.execute("SELECT body FROM events").fetchall()]


if __name__ == "__main__":
    unittest.main()
