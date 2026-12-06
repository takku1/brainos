"""Goal lifecycle contracts independent of the demo's research selection policy."""
from pathlib import Path
import tempfile
import unittest

from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused
from brainos.kernel.purposes import Purposes


class ObjectiveGraphTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'goals.db'
        self.rt = Runtime(self.path, capacity={'units': 100})
        self.addCleanup(lambda: self.rt.close())
        self.rt.scheduler.add_cell(Cell('learner', 1, params={}))
        self.rt.purposes = Purposes(self.rt.store)
        self.rt.purposes.authorize('protect', utility_unit='correct', horizon=10,
            viability='bounded', constraints=['no-write'], issued_by='operator')
        with self.rt.store.transaction():
            self.rt.store.put('test-evidence', 'observation', dict(id='observation'))
        self.evidence = [dict(kind='test-evidence', id='observation')]
        self.a = self.rt.open_activities({'work': lambda c: dict(value=1)})

    def goal(self, key, active=True):
        g = self.a.objective(key, purpose='protect', purpose_version=1, desired=key,
            criteria='independent probe passes', originator='learner', evidence=self.evidence,
            participants=['learner'])
        return self.revise(g, state='active') if active else g

    def revise(self, goal, **kw):
        return self.a.objective_revision(goal['id'], goal['revision'], reason='new evidence',
            evidence=self.evidence, **kw)

    def test_shared_prerequisite_and_typed_edges_do_not_create_cells(self):
        a, b, shared = [self.goal(k) for k in ('protect-data', 'recover', 'identity')]
        for parent in (a, b):
            self.a.objective_relation(parent['id'], 'requires', shared['id'],
                evidence=self.evidence, reason='needs verified identity')
            with self.assertRaisesRegex(Refused, 'prerequisite'):
                self.a.objective_ready(parent['id'], parent['revision'])
        with self.assertRaisesRegex(Refused, 'cyclic'):
            self.a.objective_relation('identity', 'requires', 'recover',
                evidence=self.evidence, reason='bad cycle')
        first = self.a.objective_relation('protect-data', 'conflicts', 'recover',
            evidence=self.evidence, reason='bounded conflict')
        second = self.a.objective_relation('recover', 'conflicts', 'protect-data',
            evidence=self.evidence, reason='same conflict')
        self.assertEqual(first, second)
        self.assertEqual(len(self.rt.scheduler.cells), 1)
        resolved = self.revise(shared, state='resolved', outcome=dict(
            criterion=shared['criteria'], satisfied=True, evaluator='probe'))
        # Resolution changes the endpoint version; a policy must revalidate.
        with self.assertRaisesRegex(Refused, 'prerequisite'):
            self.a.objective_ready(a['id'], a['revision'])
        self.a.objective_relation(a['id'], 'requires', resolved['id'],
            evidence=self.evidence, reason='revalidated resolved prerequisite')
        self.assertEqual(self.a.objective_ready(a['id'], a['revision']), a)

    def test_resolution_requires_matching_criterion_and_keeps_history(self):
        g = self.goal('investigate')
        with self.assertRaisesRegex(Refused, 'criterion'):
            self.revise(g, state='resolved', outcome=dict(criterion='job completed',
                satisfied=True, evaluator='independent'))
        self.assertEqual(self.a._get('objective', g['id']), g)
        resolved = self.revise(g, state='resolved', outcome=dict(criterion=g['criteria'],
            satisfied=True, evaluator='probe-v1'))
        reopened = self.revise(resolved, state='active')
        self.assertIsNone(reopened['outcome'])
        self.assertEqual(len(self.a.objective_graph()['revisions']), 4)
        with self.assertRaisesRegex(Refused, 'stale'):
            self.revise(g, state='suspended')

    def test_parent_revision_cannot_silently_drop_prerequisites(self):
        parent, dependency = self.goal('parent'), self.goal('dependency')
        self.a.objective_relation('parent', 'requires', 'dependency',
            evidence=self.evidence, reason='necessary competence')
        revised = self.revise(parent, priority_reason='more urgent')
        with self.assertRaisesRegex(Refused, 'prerequisite'):
            self.a.objective_ready('parent', revised['revision'])
        with self.assertRaisesRegex(Refused, 'prerequisite'):
            self.a.intention('bypass', purpose='protect', resolution=revised['criteria'],
                objective='parent', objective_revision=revised['revision'])
        resolved = self.revise(dependency, state='resolved', outcome=dict(
            criterion=dependency['criteria'], satisfied=True, evaluator='probe'))
        # Both endpoint revisions need explicit, evidence-backed revalidation.
        with self.assertRaisesRegex(Refused, 'prerequisite'):
            self.a.objective_ready('parent', revised['revision'])
        self.a.objective_relation('parent', 'requires', resolved['id'],
            evidence=self.evidence, reason='revalidated both endpoints')
        self.assertEqual(self.a.objective_ready('parent', revised['revision']), revised)

    def test_parent_revision_cannot_hide_a_prerequisite_cycle(self):
        parent, dependency = self.goal('parent'), self.goal('dependency')
        self.a.objective_relation('parent', 'requires', 'dependency',
            evidence=self.evidence, reason='necessary competence')
        revised = self.revise(parent, priority_reason='more urgent')
        with self.assertRaisesRegex(Refused, 'cyclic'):
            self.a.objective_relation('dependency', 'requires', 'parent',
                evidence=self.evidence, reason='would close stale-edge cycle')
        self.assertEqual(self.a._get('objective', 'parent'), revised)
        self.assertEqual(self.a._get('objective', 'dependency'), dependency)

    def test_resolution_cannot_bypass_unresolved_prerequisite(self):
        goal, dependency = self.goal('parent'), self.goal('dependency')
        self.a.objective_relation('parent', 'requires', dependency['id'],
            evidence=self.evidence, reason='independent prerequisite')
        with self.assertRaisesRegex(Refused, 'prerequisite'):
            self.revise(goal, state='resolved', outcome=dict(
                criterion=goal['criteria'], satisfied=True, evaluator='probe'))
        self.assertEqual(self.a._get('objective', 'parent'), goal)

    def test_revision_stops_queued_work_and_does_not_infer_adoption(self):
        g = self.goal('investigate')
        self.assertFalse(self.a.snapshot()['intention'])
        self.a.intention('pursue', purpose='protect', resolution=g['criteria'],
            objective=g['id'], objective_revision=g['revision'])
        self.a.activity('attempt', 'pursue')
        self.a.bind('worker', 'attempt', 'learner')
        self.a.submit('job', 'worker', 'work', cost={'units': 1})
        self.revise(g, state='invalidated')
        self.assertEqual(self.a._get('job', 'job')['status'], 'invalidated')
        self.assertFalse(self.a.ready_jobs())
        self.assertEqual(self.a.execute('job')['status'], 'invalidated')

    def test_purpose_evidence_and_scope_are_checked(self):
        g = self.goal('a')
        with self.assertRaises(Refused):
            self.a.objective_relation('a', 'requires', 'a', evidence=self.evidence, reason='self')
        with self.assertRaises(Refused):
            self.a.objective('bad', purpose='protect', purpose_version=2, desired='x',
                criteria='x', originator='learner', evidence=self.evidence)
        with self.assertRaises(Refused):
            self.a.objective_revision(g['id'], g['revision'], reason='unsupported', evidence=[])
        self.a.intention('legacy', purpose='protect', resolution='legacy')
        self.assertNotIn('objective', self.a._get('intention', 'legacy'))
        with self.assertRaisesRegex(Refused, 'purpose mismatch'):
            self.a.intention('wrong', purpose='other', resolution='x', objective='a',
                objective_revision=g['revision'])

    def test_restart_preserves_graph_and_read_is_pure(self):
        self.goal('a')
        self.goal('b')
        self.a.objective_relation('a', 'supports', 'b', evidence=self.evidence, reason='shared outcome')
        before = self.rt.store.event_count()
        graph = self.a.objective_graph()
        self.assertEqual(graph, self.a.objective_graph())
        self.assertEqual(before, self.rt.store.event_count())
        budget = self.rt.budget_id
        self.rt.close()
        self.rt = Runtime(self.path, resume_budget_id=budget)
        self.a = self.rt.open_activities({})
        self.assertEqual(self.a.objective_graph(), graph)

    def test_transaction_rollback_does_not_leave_partial_revision(self):
        g = self.goal('a')
        graph = self.a.objective_graph()
        with self.assertRaisesRegex(RuntimeError, 'interrupt'):
            with self.rt.store.transaction():
                self.revise(g, state='suspended')
                raise RuntimeError('interrupt')
        self.assertEqual(self.a.objective_graph(), graph)

    def test_decomposition_and_merge_preserve_predecessors_without_adoption(self):
        parent = self.goal('protect')
        children = self.a.decompose_objective('protect', parent['revision'], [
            dict(key=k, desired=k, criteria='probe', originator='learner', participants=['learner'])
            for k in ('inspect-a', 'inspect-b')], evidence=self.evidence, reason='discovered overlap')
        self.assertTrue(all(g['state'] == 'candidate' for g in children))
        successor = self.a.merge_objectives('inspect-shared',
            {g['id']: g['revision'] for g in children}, desired='inspect shared relationship',
            criteria='shared probe', originator='learner', evidence=self.evidence, reason='same evidence')
        self.assertEqual(successor['state'], 'candidate')
        self.assertTrue(all(self.a._get('objective', g['id'])['state'] == 'superseded'
                            for g in children))
        self.assertFalse(self.a.snapshot()['intention'])
        self.assertEqual(len(self.rt.scheduler.cells), 1)

    def test_invalidation_during_execution_prevents_result_promotion(self):
        goal = self.goal('a')
        self.a.intention('pursue', purpose='protect', resolution=goal['criteria'],
            objective='a', objective_revision=goal['revision'])
        self.a.activity('attempt', 'pursue')
        self.a.bind('worker', 'attempt', 'learner')
        def invalidating_handler(context):
            self.revise(goal, state='invalidated')
            return dict(value='unsupported success', params={'invented': 1})
        self.a.handlers['work'] = invalidating_handler
        self.a.submit('job', 'worker', 'work', cost={'units': 1})
        result = self.a.execute('job')
        self.assertNotEqual(result['status'], 'completed')
        self.assertEqual(self.rt.scheduler.cells['learner'].params, {})
