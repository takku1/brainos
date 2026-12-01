"""Gate C integration (scoped): demo policies execute through
governed primitives with equivalent decisions. Engineering only;
no live/demo-file changes. Seasons seeds 701+."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))

from brainos.kernel.authority import Authority
from brainos.kernel.contracts import Refused
from brainos.ecology.forest import Forest
from brainos.ecology.nets import TinyNet
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store
from governed_ops import divide_governed, fund_topup, prune_governed


def _harness(capacity=10 ** 6):
    d = tempfile.mkdtemp()
    store = Store(str(Path(d) / "g.db"))
    auth = Authority(store)
    budgets = Budgets(store)
    bid = budgets.create("operator", {"flops": capacity})
    forest = Forest(store, auth, budgets, bid, "operator",
                    n_nets=2, seed=701)
    return store, auth, budgets, bid, forest


class TestGovernedOps(unittest.TestCase):
    def test_divide_registers_lineage_and_spend(self):
        store, auth, budgets, bid, forest = _harness()
        child = TinyNet("n9", 4, 6, 702)
        rec = divide_governed(store, budgets, auth, "operator", bid,
                              forest, child, "n0", 3, "fixture",
                              cost=100)
        self.assertIn("n9", forest.by_id)
        self.assertEqual(rec["parent"], "n0")
        self.assertEqual(store.get("lineage", "n9")["reason"], "fixture")
        self.assertEqual(store.get("budget", bid)["spent"]["flops"], 100)
        self.assertTrue(budgets.audit(bid)["balanced"])
        store.close()

    def test_divide_matches_direct_policy_decision(self):
        # Same stub policy, two executions: direct registry mutation
        # (old demo way) vs governed path. Same structural outcome;
        # governed side additionally carries permit/journal/spend.
        def policy(f):
            return (f.nets[0], "fixture")
        store, auth, budgets, bid, forest = _harness()
        parent, _ = policy(forest)
        direct = TinyNet("nx", 4, 6, 703)
        forest.nets.append(direct)
        forest.by_id["nx"] = direct
        child = TinyNet("nx", 4, 6, 703)
        store2, auth2, budgets2, bid2, forest2 = _harness()
        parent2, _ = policy(forest2)
        self.assertEqual(parent.id, parent2.id)  # same decision
        divide_governed(store2, budgets2, auth2, "operator", bid2,
                        forest2, child, parent2.id, 3, "fixture")
        self.assertEqual(sorted(forest.by_id), sorted(forest2.by_id))
        self.assertEqual(store2.get("lineage", "nx")["parent"], "n0")
        store.close(); store2.close()

    def test_prune_archives_durably(self):
        store, auth, budgets, bid, forest = _harness()
        out = prune_governed(store, budgets, auth, "operator", bid,
                             forest, "n1", "fixture", cost=50)
        self.assertNotIn("n1", forest.by_id)
        arch = store.get("archive", "n1")
        self.assertIn("snapshot", arch)
        self.assertTrue(out["edges_removed"] >= 0)
        store.close()

    def test_fund_keeps_single_pool(self):
        store, auth, budgets, bid, forest = _harness()
        before = budgets.fund(bid, "operator", {"flops": 100})
        hold = budgets.hold(bid, "operator", {"flops": 60})
        budgets.charge(hold, {"flops": 60})
        avail = fund_topup(store, budgets, auth, "operator", bid, 500)
        self.assertEqual(avail, {"flops": before["flops"] - 60 + 500})
        rec = store.get("budget", bid)
        self.assertEqual(rec["spent"], {"flops": 60})
        self.assertTrue(budgets.audit(bid)["balanced"])
        store.close()

    def test_governed_refusal_blocks_mutation(self):
        store, auth, budgets, bid, forest = _harness()
        with self.assertRaises(Refused):
            divide_governed(store, budgets, auth, "intruder", bid,
                            forest, TinyNet("nz", 4, 6, 1),
                            "n0", 3, "x", cost=100)
        self.assertNotIn("nz", forest.by_id)
        store.close()


if __name__ == "__main__":
    unittest.main()
