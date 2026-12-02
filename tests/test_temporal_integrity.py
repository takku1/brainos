"""Fault and TOCTOU cases uncovered by the cross-system audit."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from brainos.app.runtime import Runtime
from brainos.cognition.epistemic import KnowledgeBase, ResearchService
from brainos.ecology.cell import Cell
from brainos.ecology.nets import TinyNet
from brainos.ecology.organization import Organization
from brainos.kernel.contracts import Refused


class TemporalIntegrityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = 0
        self.rt = Runtime(str(Path(self.tmp.name)/'temporal.db'),
                          clock=lambda: self.now, capacity={'ticks': 1000, 'flops': 1000})

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def service(self, investigate):
        kb = KnowledgeBase(self.rt.store)
        return ResearchService(self.rt.store, self.rt.budgets, self.rt.authority,
                               'operator', self.rt.budget_id, kb, investigate,
                               cost_cap=5, cost_prior=1)

    def test_failed_research_is_terminal_instead_of_retried_forever(self):
        def fail(key, domain):
            raise RuntimeError('unavailable source')
        svc = self.service(fail)
        svc.request('consumer', 'question', 'domain', 100, 0)
        with self.assertRaises(RuntimeError):
            svc.step(0)
        self.assertNotIn('question', svc.queue)
        self.assertEqual(self.rt.store.get('budget', self.rt.budget_id)['spent']['flops'], 5)
        self.assertEqual(svc.step(1)['served'], 0)

    def test_context_change_during_acquisition_invalidates_result(self):
        svc = None
        def investigate(key, domain):
            answer = {'from_old_context': True}
            svc.kb.invalidate_domain(domain, 'injected context change', 1)
            return answer, 3
        svc = self.service(investigate)
        svc.request('consumer', 'question', 'domain', 100, 0)
        result = svc.step(1)
        self.assertEqual(result['delivered'], [])
        self.assertIsNone(svc.kb.lookup('question'))
        self.assertNotIn('question', svc.queue)
        self.assertEqual(self.rt.store.get('budget', self.rt.budget_id)['spent']['flops'], 3)

    def test_retirement_validates_all_heirs_before_mutating(self):
        org = Organization(TinyNet, lambda *args: [], 3)
        a = org.add_cell(4, 1, keys=['x', 'y'])
        b = org.add_cell(4, 2)
        before = copy.deepcopy(org.state())
        with self.assertRaises(ValueError):
            org.retire(a, {'x': b, 'y': a})
        self.assertEqual(org.state(), before)

    def test_retirement_invalidates_delegation_return_to_archived_owner(self):
        org = Organization(TinyNet, lambda *args: [], 3)
        a = org.add_cell(4, 1, keys=['x'])
        b = org.add_cell(4, 2)
        org.delegate('x', b, until=5)
        org.retire(a, {})
        org.expire_delegations(10)
        self.assertEqual(org.owners('x'), {b})
        self.assertEqual(org.delegations, {})

    def test_charge_failure_rolls_back_tick_and_releases_hold(self):
        cell = Cell('a', 1, lambda state, params, messages: ({'count': 1}, []),
                    state={'count': 0})
        self.rt.scheduler.add_cell(cell)
        self.now = 2
        with patch.object(self.rt.budgets, 'charge', side_effect=Refused('injected')), \
                self.assertRaises(Refused):
            self.rt.scheduler.step(cost_per_tick={'ticks': 1})
        self.assertEqual(cell.state, {'count': 0})
        self.assertEqual(cell.ticks, 0)
        self.assertEqual({x[2] for x in self.rt.scheduler._heap}, {'a'})
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])
        self.assertFalse(any(h['state']=='HELD' for h in self.rt.store.find('holding')))

    def test_retired_scheduler_identity_cannot_be_reintroduced_as_new(self):
        self.rt.scheduler.add_cell(Cell('a', 1))
        self.rt.lifecycle.dorm('a', self.rt.permit('lifecycle', 'a', 'dorm-cell'))
        self.rt.lifecycle.retire('a', self.rt.permit('lifecycle', 'a', 'retire-cell'))
        with self.assertRaises(Refused):
            self.rt.scheduler.add_cell(Cell('a', 1))

    def test_organization_cannot_overwrite_an_existing_identity(self):
        org = Organization(TinyNet, lambda *args: [], 3)
        cid = org.add_cell(4, 1)
        before = copy.deepcopy(org.state())
        with self.assertRaises(ValueError):
            org.add_cell(4, 2, cell_id=cid)
        self.assertEqual(org.state(), before)
