"""Objective-bound research uses the existing Activities and ResearchService."""
from unittest.mock import patch
import unittest

from tests import test_objective_graph as fixtures
from brainos.cognition.epistemic import KnowledgeBase, ResearchService
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused


class ObjectiveResearchTest(unittest.TestCase):
    setUp = fixtures.ObjectiveGraphTest.setUp
    goal = fixtures.ObjectiveGraphTest.goal
    revise = fixtures.ObjectiveGraphTest.revise

    def service(self):
        bid = self.rt.budgets.create(self.rt.principal, {'flops': 1000})
        self.calls = []
        def investigate(key, domain):
            self.calls.append(key)
            return {'answer': key}, 1
        service = ResearchService(self.rt.store, self.rt.budgets, self.rt.authority,
            self.rt.principal, bid, KnowledgeBase(self.rt.store), investigate,
            voi_gate=False, cost_cap=10, detect_change=False)
        service.activities = self.a
        return service

    def request(self, service, goal, requester='learner'):
        return service.request_for_objective(requester, 'shared-question', 'domain', None, 1,
            objective=goal['id'], revision=goal['revision'], direction='exploratory')

    def test_intention_failure_restores_queue_and_policy(self):
        service, goal = self.service(), self.goal('a')
        before = service.snapshot_state()
        with patch.object(self.a, 'intention', side_effect=Refused('adoption failed')):
            with self.assertRaisesRegex(Refused, 'adoption failed'):
                self.request(service, goal)
        self.assertEqual(service.snapshot_state(), before)
        self.assertFalse(self.a.snapshot()['intention'])

    def test_stale_waiter_does_not_cancel_valid_coalesced_work(self):
        service, first = self.service(), self.goal('first')
        self.rt.scheduler.add_cell(Cell('other', 1, params={}))
        second = self.a.objective('second', purpose='protect', purpose_version=1,
            desired='second', criteria='probe', originator='other', evidence=self.evidence,
            participants=['other'])
        second = self.revise(second, state='active')
        self.request(service, first)
        self.request(service, second, 'other')
        self.revise(first, state='invalidated')
        result = service.step(2)
        self.assertEqual([row[0] for row in result['delivered']], ['other'])
        self.assertEqual(self.calls, ['shared-question'])

    def test_all_stale_requests_terminalize_before_paid_acquisition(self):
        service, goal = self.service(), self.goal('a')
        self.request(service, goal)
        self.revise(goal, state='suspended')
        self.assertEqual(service.step(2)['served'], 0)
        self.assertFalse(service.queue)
        self.assertFalse(self.calls)

    def test_revision_during_acquisition_prevents_publication(self):
        service, goal = self.service(), self.goal('a')
        self.request(service, goal)
        def investigate(key, domain):
            self.revise(goal, state='invalidated')
            return {'unsupported': True}, 1
        service.investigate = investigate
        result = service.step(2)
        self.assertFalse(result['delivered'])
        self.assertIsNone(service.kb.lookup('shared-question'))
        self.assertEqual(self.rt.store.get('budget', service.budget_id)['spent']['flops'], 1)

    def test_cached_retrieval_is_paid_outside_admission_transaction(self):
        service, goal = self.service(), self.goal('a')
        service.kb.consolidate('shared-question', 'domain', {'answer': 1}, 'checked', 0)
        with self.rt.store.transaction():
            with self.assertRaisesRegex(Refused, 'paid retrieval'):
                self.request(service, goal)
        self.assertEqual(self.rt.store.get('budget', service.budget_id)['spent']['flops'], 0)
        self.assertEqual(self.request(service, goal)['status'], 'answered')
        self.assertEqual(self.rt.store.get('budget', service.budget_id)['spent']['flops'], 5)

    def test_duplicate_admission_and_restore_preserve_one_commitment(self):
        import json
        service, goal = self.service(), self.goal('a')
        self.request(service, goal)
        before = service.snapshot_state()
        sequence = self.rt.store.event_count()
        self.request(service, goal)
        self.assertEqual(service.snapshot_state(), before)
        self.assertEqual(self.rt.store.event_count(), sequence)
        service.restore_state(json.loads(json.dumps(before)))
        self.assertEqual(service.step(2)['served'], 1)
        self.assertEqual(len(self.a.snapshot()['intention']), 1)


if __name__ == '__main__':
    unittest.main()
