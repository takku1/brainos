"""Cross-subsystem lifecycle and fault-injection regressions."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell
from brainos.ecology.edges import EdgeAdapter
from brainos.ecology.responsibility import ResponsibilityRouter


class LifecycleInterleavingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = 0.0
        self.rt = Runtime(str(Path(self.tmp.name)/'runtime.db'),
                          clock=lambda: self.now, capacity={'ticks': 1000})

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def transition(self, operation, cid):
        token = self.rt.permit('lifecycle', cid, operation+'-cell')
        getattr(self.rt.lifecycle, operation)(cid, token)

    def test_wake_does_not_resurrect_edge_to_retired_peer(self):
        sch = self.rt.scheduler
        for cid in ('a', 'b'):
            sch.add_cell(Cell(cid, 1))
        sch.add_edge(EdgeAdapter('ab', 'a', 'b'))
        self.transition('dorm', 'a')
        self.transition('dorm', 'b')
        self.transition('retire', 'b')
        self.rt.lifecycle.wake('a', lambda archive: Cell('a', 1),
                               self.rt.permit('lifecycle', 'a', 'wake-cell'))
        self.assertNotIn(('a', 'b'), sch.edges)
        self.assertNotIn('b', sch.cells)

    def test_failed_tick_preserves_input_and_reschedules_all_live_cells(self):
        def fail(state, params, messages):
            state['count'] += 1
            params['value'] = -1
            raise RuntimeError('injected tick failure')
        sch = self.rt.scheduler
        cell = Cell('a', 1, fail, state={'count': 0}, params={'value': 7})
        cell.offer({'from': 'external', 'body': {'x': 1}})
        sch.add_cell(cell)
        sch.add_cell(Cell('b', 1))
        self.now = 2
        with self.assertRaises(RuntimeError):
            sch.step(slots=2, cost_per_tick={'ticks': 1})
        self.assertEqual(cell.state, {'count': 0})
        self.assertEqual(cell.params, {'value': 7})
        self.assertEqual(cell.inbox_len(), 1)
        self.assertEqual({entry[2] for entry in sch._heap}, set(sch.cells))
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])

    def test_cell_checkpoint_preserves_pending_inbox_and_is_an_independent_copy(self):
        cell = Cell('a', 2, state={'nested': {'x': 1}}, inbox_max=2)
        for i in range(3):
            cell.offer({'body': i})
        snapshot = cell.checkpoint()
        restored = Cell('a', 1)
        restored.restore(json.loads(json.dumps(snapshot)))
        self.assertEqual(list(restored.inbox), list(cell.inbox))
        self.assertEqual(restored.dropped, cell.dropped)
        self.assertEqual(restored.period, cell.period)
        snapshot['state']['nested']['x'] = 99
        self.assertEqual(cell.state['nested']['x'], 1)

    def test_pending_routing_move_is_invalidated_when_new_owner_leaves(self):
        class World:
            def live(self):
                return ['a']
            def err(self, key, cell):
                return 0.1 if cell == 'a' else None
        router = ResponsibilityRouter()
        router.owners = {'work': ['gone']}
        router.pending = [{'regime': 'work', 'prev': ['a'], 'new': ['gone'],
                           'baseline': 0.1, 'after': [], 'cycle': 0, 'op': 'adopt'}]
        router.observe(World(), 'work', 1, [])
        self.assertEqual(router.pending, [])
        self.assertEqual(router.owners['work'], ['a'])
        self.assertTrue(any(r['op'] == 'invalidated' for r in router.log))
