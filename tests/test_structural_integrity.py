"""Structural helpers must preserve the Forest's complete population indices."""
import tempfile
import unittest
from pathlib import Path

from brainos.app.runtime import Runtime
from brainos.ecology.structure import retire_cell
from brainos.kernel.contracts import Refused


class StructuralIntegrityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(str(Path(self.tmp.name)/'structure.db'))
        self.forest, self.bid = self.rt.open_forest(n_nets=2, capacity={'flops': 100000})

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def retire(self, cid):
        return retire_cell(self.rt.store, self.rt.budgets, self.rt.authority,
                           'operator', self.bid, self.forest, cid, 'audit', cost=1)

    def test_retirement_reconciles_probe_discovery_and_edge_cache(self):
        f = self.forest
        f.regime_probe['work'] = {'n0': 0.1, 'n1': 0.2}
        f._discovery = ['en0->n1', 'en1->n0']
        f._index_edges()
        self.retire('n1')
        self.assertNotIn('n1', f.regime_probe['work'])
        self.assertEqual(f._discovery, [])
        self.assertTrue(all(e.source in f.by_id and e.target in f.by_id
                            for e in f._active_in('n0')))
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])

    def test_retirement_of_last_cell_is_refused_before_archival(self):
        self.retire('n1')
        with self.assertRaises(Refused):
            self.retire('n0')
        self.assertIn('n0', self.forest.by_id)
        self.assertFalse(any(a['id']=='n0' for a in self.rt.store.find('archive')))
