"""Governed structural operations (Track A1): spawn/retire permits,
refusal atomicity, durable lineage. No demo policy changes here."""
import json
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority
from brainos.kernel.contracts import Refused
from brainos.ecology.forest import Forest
from brainos.ecology.nets import TinyNet
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store
from brainos.ecology import structure


def _harness(capacity=10 ** 6):
    d = tempfile.mkdtemp()
    store = Store(str(Path(d) / "s.db"))
    auth = Authority(store)
    budgets = Budgets(store)
    bid = budgets.create("operator", {"flops": capacity})
    forest = Forest(store, auth, budgets, bid, "operator",
                    n_nets=2, seed=5)
    return store, auth, budgets, bid, forest


class TestStructure(unittest.TestCase):
    def test_retirement_failure_restores_archive_and_population(self):
        from unittest.mock import patch
        store, auth, budgets, bid, forest = _harness()
        self.addCleanup(store.close)
        remove = forest.remove_net
        def fail(*args, **kwargs):
            remove(*args, **kwargs)
            raise RuntimeError('after removal')
        with patch.object(forest, 'remove_net', fail):
            with self.assertRaisesRegex(RuntimeError, 'after removal'):
                structure.retire_cell(store, budgets, auth, 'operator', bid,
                                      forest, 'n1', 'fault-test', cost=100)
        self.assertEqual(list(forest.by_id), ['n0', 'n1'])
        self.assertEqual(store.find('archive'), [])
        self.assertEqual(store.get('budget', bid)['spent']['flops'], 100)
        self.assertTrue(budgets.audit(bid)['balanced'])

    def test_registration_failure_restores_population_and_keeps_cost(self):
        from unittest.mock import patch
        store, auth, budgets, bid, forest = _harness()
        self.addCleanup(store.close)
        before = list(forest.by_id)
        add = forest.add_net
        def fail(*args, **kwargs):
            add(*args, **kwargs)
            raise RuntimeError('after registration')
        with patch.object(forest, 'add_net', fail):
            with self.assertRaisesRegex(RuntimeError, 'after registration'):
                structure.spawn_cell(store, budgets, auth, 'operator', bid,
                                     forest, TinyNet('new', 4, 6, 12), 'n0', 1,
                                     'fault-test', cost=100)
        self.assertEqual(list(forest.by_id), before)
        self.assertEqual(store.find('lineage'), [])
        self.assertEqual(store.get('budget', bid)['spent']['flops'], 100)
        self.assertFalse([h for h in store.find('holding') if h['state'] == 'HELD'])

    def test_spawn_registers_and_journals_lineage(self):
        store, auth, budgets, bid, forest = _harness()
        child = TinyNet("n9", 4, 6, 99)
        rec = structure.spawn_cell(store, budgets, auth, "operator",
                                   bid, forest, child, "n0", 3,
                                   "test", cost=100)
        self.assertIn("n9", forest.by_id)
        self.assertEqual(rec["parent"], "n0")
        self.assertEqual(store.get("lineage", "n9")["reason"], "test")
        spent = store.get("budget", bid)["spent"]["flops"]
        self.assertEqual(spent, 100)
        store.close()

    def test_spawn_refusal_prevents_mutation(self):
        store, auth, budgets, bid, forest = _harness()
        before = list(forest.by_id)
        with self.assertRaises(Refused):
            structure.spawn_cell(store, budgets, auth, "intruder",
                                 bid, forest, TinyNet("nx", 4, 6, 1),
                                 "n0", 3, "x", cost=100)
        self.assertEqual(list(forest.by_id), before)
        store.close()

    def test_spawn_duplicate_id_refuses(self):
        store, auth, budgets, bid, forest = _harness()
        with self.assertRaises(Refused):
            structure.spawn_cell(store, budgets, auth, "operator",
                                 bid, forest, TinyNet("n0", 4, 6, 1),
                                 "n1", 3, "x")
        store.close()

    def test_retire_archives_before_unscheduling(self):
        store, auth, budgets, bid, forest = _harness()
        out = structure.retire_cell(store, budgets, auth, "operator",
                                    bid, forest, "n1", "test", cost=50)
        self.assertNotIn("n1", forest.by_id)
        arch = store.get("archive", "n1")
        self.assertEqual(arch["reason"], "test")
        self.assertIn("snapshot", arch)
        store.close()

    def test_retire_unknown_refuses(self):
        store, auth, budgets, bid, forest = _harness()
        with self.assertRaises(Refused):
            structure.retire_cell(store, budgets, auth, "operator",
                                  bid, forest, "ghost", "x")
        store.close()

    def test_train_failure_charges_and_rolls_back(self):
        # Fault injection: train throws after partial mutation.
        # Expenditure is kept (fail_cost), weights are not.
        store, auth, budgets, bid, forest = _harness()
        net = forest.nets[0]
        train, probe = forest.seasons.train_block("stationary", 11)
        before = net.snapshot()
        spent0 = store.get("budget", bid)["spent"]["flops"]
        expected = 6 * len(train) * net.n_params()
        cls = type(net)
        orig = cls.train

        # Patch the class, so the partial mutation lands on whichever
        # object is actually trained (ADR 0026: a private candidate).
        def boom(self, *a, **k):
            self.w2[0] += 1.0
            raise RuntimeError("mid-train failure")
        cls.train = boom
        try:
            with self.assertRaises(RuntimeError):
                forest._train_slot(net, train, probe)
        finally:
            cls.train = orig
        self.assertEqual(net.snapshot()["w2"], before["w2"])
        rec = store.get("budget", bid)
        self.assertEqual(rec["spent"]["flops"] - spent0, expected)
        self.assertTrue(budgets.audit(bid)["balanced"])
        bodies = [json.loads(b) for (b,) in
                  store.db.execute("SELECT body FROM events")]
        self.assertTrue(any(e.get("kind") == "slot-failed" for e in bodies))
        store.close()

    def test_insufficient_budget_blocks_spawn(self):
        store, auth, budgets, bid, forest = _harness()
        with self.assertRaises(Refused):
            structure.spawn_cell(store, budgets, auth, "operator",
                                 bid, forest, TinyNet("nz", 4, 6, 1),
                                 "n0", 3, "x", cost=10 ** 9)
        self.assertNotIn("nz", forest.by_id)
        store.close()


if __name__ == "__main__":
    unittest.main()
