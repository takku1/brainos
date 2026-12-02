"""Rev3 Phase 0 independent state, governance, progress and replay contracts."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused, digest
from brainos.kernel.governance import governed_job


def count(context):
    n = context['working_state'].get('n', 0) + context['args'].get('add', 1)
    return dict(value=n, working_state={'n': n})


class Interrupted(BaseException):
    pass


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'activity.db'
        self.now = 0
        self.rt = Runtime(self.path, capacity={'units': 100}, clock=lambda: self.now)
        self.rt.scheduler.add_cell(Cell('learner', 1, params={'weight': 1}))
        self.a = self.rt.open_activities({'count': count})
        self.a.intention('purpose', purpose='maintain two counters', resolution='both verified')

    def tearDown(self):
        self.rt.close()
        self.tmp.cleanup()

    def activity(self, name):
        self.a.activity(name, 'purpose')
        self.a.bind(name, name, 'learner')

    def submit(self, key, activity, **kw):
        return self.a.submit(key, activity, 'count', cost={'units': 2}, **kw)

    def spent(self):
        return self.rt.store.get('budget', self.rt.budget_id)['spent']['units']

    def test_interleaved_working_state_isolated_on_one_cell(self):
        for name in ('a', 'b'):
            self.activity(name)
            self.submit(name+'1', name)
            self.submit(name+'2', name, depends=[name+'1'])
        receipts = self.rt.scheduler.step_jobs(4)
        self.assertEqual([r['id'] for r in receipts], ['a1', 'b1', 'a2', 'b2'])
        self.assertEqual([b['working_state'] for b in self.a.snapshot()['binding']],
                         [{'n': 2}, {'n': 2}])
        self.assertEqual(len(self.rt.scheduler.cells), 1)
        self.assertEqual(self.spent(), 8)

    def test_shared_evidence_result_is_referenced_without_duplicate_job(self):
        for name in ('producer', 'a', 'b'):
            self.activity(name)
        self.submit('query', 'producer', args={'add': 7})
        self.a.handlers['consume'] = lambda c: {'value': c['evidence']['query']}
        for name in ('a', 'b'):
            self.a.submit(name, name, 'consume', cost={'units': 1}, depends=['query'])
        self.rt.scheduler.step_jobs(3)
        jobs = {j['id']: j for j in self.a.snapshot()['job']}
        self.assertEqual(jobs['a']['result']['value'], 7)
        self.assertEqual(jobs['b']['result']['value'], 7)
        self.assertEqual(self.spent(), 4)

    def test_cancel_invalidates_dependent_and_preserves_intention(self):
        for name in ('a', 'b'):
            self.activity(name)
        self.submit('a', 'a')
        self.submit('b', 'b', depends=['a'])
        self.a.transition('a', 'cancel')
        self.assertEqual(self.a.snapshot()['intention'][0]['status'], 'ready')
        self.assertEqual(self.a._get('job', 'b')['status'], 'invalidated')
        self.assertEqual(self.rt.scheduler.step_jobs(), [])

    def test_missing_participant_invalidates_instead_of_waiting(self):
        self.activity('a')
        self.submit('a', 'a')
        self.rt.scheduler.detach('learner')
        self.rt.scheduler.step_jobs()
        self.assertEqual(self.a._get('job', 'a')['status'], 'invalidated')
        self.assertEqual(self.spent(), 0)

    def test_suspended_background_does_not_block_urgent_work(self):
        self.activity('background')
        self.submit('background', 'background')
        self.a.transition('background', 'suspend')
        self.activity('urgent')
        self.submit('urgent', 'urgent', deadline=1)
        self.assertEqual(self.rt.scheduler.step_jobs()[0]['id'], 'urgent')
        self.a.transition('background', 'resume')
        self.assertEqual(self.rt.scheduler.step_jobs()[0]['id'], 'background')

    def test_refused_budget_runs_no_handler_and_does_not_stall_other_work(self):
        self.activity('a')
        self.activity('b')
        self.a.submit('too-expensive', 'a', 'count', cost={'units': 101})
        self.submit('b', 'b')
        invoked = []
        def tracked(c):
            invoked.append(c['job_id'])
            return count(c)
        self.a.handlers['count'] = tracked
        result = self.rt.scheduler.step_jobs(2)
        self.assertEqual([r['status'] for r in result], ['blocked', 'completed'])
        self.assertEqual(self.spent(), 2)
        self.assertEqual(self.a._get('binding', 'a')['working_state'], {})
        self.assertEqual(invoked, ['b'])

    def test_cancelling_one_consumer_preserves_shared_producer(self):
        for name in ('producer', 'a', 'b'):
            self.activity(name)
        self.submit('query', 'producer', args={'add': 7})
        self.a.handlers['consume'] = lambda c: {'value': c['evidence']['query']}
        for name in ('a', 'b'):
            self.a.submit(name, name, 'consume', cost={'units': 1}, depends=['query'])
        self.a.transition('a', 'cancel')
        results = self.rt.scheduler.step_jobs(3)
        self.assertEqual([r['id'] for r in results], ['query', 'b'])
        self.assertEqual(self.a._get('job', 'b')['result']['value'], 7)
        self.assertEqual(self.spent(), 3)

    def test_versioned_update_is_shared_but_inputs_are_immutable(self):
        def learn(c):
            with self.assertRaises(TypeError):
                c['params']['weight'] = 99
            return {'value': 2, 'params': {'weight': c['params']['weight'] + 1}}
        self.a.handlers['learn'] = learn
        self.activity('a')
        self.activity('b')
        self.a.submit('learn', 'a', 'learn', cost={'units': 3})
        self.a.handlers['read'] = lambda c: {'value': c['params']['weight']}
        self.a.submit('read', 'b', 'read', cost={'units': 1}, depends=['learn'])
        self.rt.scheduler.step_jobs(2)
        self.assertEqual(self.a._get('job', 'read')['result']['value'], 2)
        self.assertEqual(self.rt.scheduler.cells['learner'].params, {'weight': 2})

    def test_stale_update_fails_and_attempt_cost_remains_spent(self):
        def stale(c):
            self.rt.scheduler.cells['learner'].params['weight'] = 9
            return {'value': 2, 'params': {'weight': 2}}
        self.a.handlers['stale'] = stale
        self.activity('a')
        self.a.submit('stale', 'a', 'stale', cost={'units': 3})
        result = self.rt.scheduler.step_jobs()[0]
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(self.rt.scheduler.cells['learner'].params['weight'], 9)
        self.assertEqual(self.spent(), 3)

    def test_repeated_completion_does_not_execute_or_charge_twice(self):
        self.activity('a')
        self.submit('a', 'a')
        first = self.rt.scheduler.step_jobs()[0]
        self.assertEqual(self.a.execute('a'), first)
        self.assertEqual(self.spent(), 2)

    def test_restart_reattaches_budget_and_durable_state(self):
        self.activity('a')
        self.submit('a1', 'a')
        self.submit('a2', 'a', depends=['a1'])
        self.rt.scheduler.step_jobs()
        bid = self.rt.budget_id
        self.rt.close()
        self.rt = Runtime(self.path, resume_budget_id=bid, clock=lambda: self.now)
        self.rt.scheduler.add_cell(Cell('learner', 1, params={'weight': -1}))
        self.a = self.rt.open_activities({'count': count})
        self.a.attach('learner')
        self.assertEqual(self.rt.scheduler.step_jobs()[0]['result']['value'], 2)
        self.assertEqual(len(self.rt.store.find('budget')), 1)
        self.assertTrue(self.rt.budgets.audit(bid)['balanced'])

    def test_crashed_execution_is_unknown_and_not_retried(self):
        def crash(c):
            raise Interrupted()
        self.a.handlers['crash'] = crash
        self.activity('a')
        self.a.submit('a', 'a', 'crash', cost={'units': 3})
        with self.assertRaises(Interrupted):
            self.rt.scheduler.step_jobs()
        self.a.reconcile()
        self.assertEqual(self.a._get('job', 'a')['status'], 'unknown')
        self.assertEqual(self.spent(), 3)
        self.assertEqual(self.rt.scheduler.step_jobs(), [])
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])

    def test_crash_after_admission_before_frontend_transition(self):
        self.activity('a')
        self.submit('a', 'a')
        def before_compute(rt, key, **kw):
            def crash():
                raise Interrupted()
            return governed_job(rt, key, **dict(kw, do=crash))
        with patch('brainos.cognition.activities.governed_job', before_compute):
            with self.assertRaises(Interrupted):
                self.rt.scheduler.step_jobs()
        self.a.reconcile()
        self.assertEqual(self.a._get('job', 'a')['status'], 'unknown')
        self.assertEqual(self.spent(), 2)

    def test_retirement_invalidates_a_previously_budget_blocked_job(self):
        self.activity('a')
        self.a.submit('a', 'a', 'count', cost={'units': 101})
        self.rt.scheduler.step_jobs()
        self.assertEqual(self.a._get('job', 'a')['status'], 'blocked')
        self.rt.scheduler.detach('learner')
        self.a.reconcile()
        self.assertEqual(self.a._get('job', 'a')['status'], 'invalidated')

    def test_new_binding_cannot_overwrite_uncommitted_competence(self):
        self.activity('a')
        self.rt.scheduler.cells['learner'].params['weight'] = 9
        self.a.activity('b', 'purpose')
        with self.assertRaises(Refused):
            self.a.bind('b', 'b', 'learner')
        self.assertEqual(self.rt.scheduler.cells['learner'].params['weight'], 9)

    def test_same_id_replacement_does_not_revive_an_old_binding(self):
        self.activity('a')
        self.submit('a', 'a')
        self.rt.scheduler.detach('learner')
        self.rt.scheduler.add_cell(Cell('learner', 1, params={'weight': 1}))
        self.a.reconcile()
        self.assertEqual(self.a._get('job', 'a')['status'], 'invalidated')

    def test_promotion_crash_rolls_back_staged_state_and_reconciles_once(self):
        self.activity('a')
        self.submit('a', 'a')
        original = self.rt.store.event
        def crash(kind, **fields):
            if kind == 'job-completed':
                raise Interrupted()
            return original(kind, **fields)
        with patch.object(self.rt.store, 'event', crash):
            with self.assertRaises(Interrupted):
                self.rt.scheduler.step_jobs()
        self.assertEqual(self.a._get('binding', 'a')['working_state'], {})
        self.a.reconcile()
        self.a.reconcile()
        self.assertEqual(self.spent(), 2)
        self.assertEqual(self.a._get('job', 'a')['status'], 'unknown')

    def test_post_commit_crash_is_not_reexecuted_on_restart(self):
        self.activity('a')
        self.submit('a', 'a')
        with patch.object(self.a, 'attach', side_effect=Interrupted):
            with self.assertRaises(Interrupted):
                self.rt.scheduler.step_jobs()
        self.a.reconcile()
        self.assertEqual(self.a.execute('a')['status'], 'completed')
        self.assertEqual(self.a._get('binding', 'a')['working_state'], {'n': 1})
        self.assertEqual(self.spent(), 2)

    def test_expired_deadline_does_no_work(self):
        self.activity('a')
        self.submit('a', 'a', deadline=1)
        self.now = 2
        self.assertEqual(self.rt.scheduler.step_jobs()[0]['status'], 'blocked')
        self.assertEqual(self.spent(), 0)

    def test_other_principal_cannot_read_or_bind_saved_activity(self):
        self.activity('a')
        self.rt.principal = 'other'
        with self.assertRaises(Refused):
            self.a._get('activity', 'a')
        self.assertEqual(self.a.snapshot()['activity'], [])
        self.rt.principal = 'operator'

    def test_kernel_key_cannot_change_scope_or_inputs(self):
        kw = dict(target='learner', operation='count', cap={'units': 1},
                  inputs={'x': 1}, do=lambda: 1, commit=lambda r: None)
        self.assertEqual(governed_job(self.rt, 'key', **kw), 1)
        self.assertEqual(governed_job(self.rt, 'key', **kw), 1)
        with self.assertRaises(Refused):
            governed_job(self.rt, 'key', **dict(kw, inputs={'x': 2}))
        self.assertEqual(self.spent(), 1)

    def test_observer_reads_do_not_change_semantic_state_or_journal(self):
        self.activity('a')
        self.submit('a', 'a')
        before = self.a.snapshot()
        events = self.rt.store.db.execute('SELECT body FROM events ORDER BY seq').fetchall()
        for _ in range(100):
            self.assertEqual(self.a.snapshot(), before)
            self.a.ready_jobs()
        self.assertEqual(events, self.rt.store.db.execute(
            'SELECT body FROM events ORDER BY seq').fetchall())
        self.assertEqual(digest(before), digest(self.a.snapshot()))

    def test_reclaim_preserves_receipt_and_refuses_reuse(self):
        self.activity('a')
        self.submit('job', 'a')
        self.rt.scheduler.step_jobs()
        self.a.reclaim('a')
        self.assertEqual(self.a.snapshot()['job'], [])
        self.assertEqual(self.rt.store.get('governed-job', 'job')['status'], 'completed')
        self.activity('b')
        with self.assertRaises(Refused):
            self.submit('job', 'b')
        self.assertEqual(self.spent(), 2)

    def test_external_import_refuses_to_overwrite_an_active_binding(self):
        self.activity('a')
        self.submit('job', 'a')
        version = self.a._get('competence', 'learner')['version']
        self.rt.scheduler.cells['learner'].params['weight'] = 9
        with self.assertRaises(Refused):
            self.a.import_competence('learner', version)
        self.assertEqual(self.a._get('competence', 'learner')['version'], version)


class WorkloadTest(unittest.TestCase):
    def test_serial_interleaved_controls_and_observer_independence(self):
        from demo.rev3_execution import run_case
        with tempfile.TemporaryDirectory() as tmp:
            cases = {}
            for workload in ('independent', 'shared-evidence', 'conflicting'):
                for mode in ('serial', 'interleaved'):
                    hashes = []
                    for polls in (0, 1, 100):
                        with self.subTest(workload=workload, mode=mode, polls=polls):
                            path = Path(tmp) / ('%s-%s-%s.db' % (workload, mode, polls))
                            r = run_case(path, workload=workload, mode=mode, polls=polls)
                            self.assertTrue(r['audit_balanced'])
                            self.assertTrue(all(j['status'] in ('completed', 'failed')
                                                for j in r['state']['job']))
                            self.assertLessEqual(r['spent']['units'], 20)
                            hashes.append(r['semantic_hash'])
                            cases[workload, mode] = r
                    self.assertEqual(len(set(hashes)), 1)
            self.assertEqual(cases['independent', 'serial']['improvement'], 2)
            self.assertEqual(cases['independent', 'interleaved']['improvement'], 2)
            self.assertEqual(cases['independent', 'serial']['spent'],
                             cases['independent', 'interleaved']['spent'])
            conflicting = cases['conflicting', 'interleaved']
            self.assertEqual(conflicting['trace'][-1]['status'], 'failed')
            self.assertEqual(conflicting['spent']['units'], 11)
