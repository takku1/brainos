"""Source adapters exercised on isolated Observatory state, never the live DB."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'demo'))
import observatory_server as O
from brainos.kernel.contracts import Refused


class FrameworkDemoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.paths = patch.multiple(O, WORK=root, DB_PATH=root/'live.db', CKPT_DIR=root/'ck')
        self.paths.start()
        # ADR 0024: these tests exercise the explicit scenario-task control.
        self.e = O.Engine(nets=2, env_name='cyber', cyber_mode='fixture', capacity=2_000_000)
        self.e.auto_regulate = False
        self.e.organ_reg.auto_regulate = False

    def tearDown(self):
        self.e.store.close()
        self.paths.stop()
        self.tmp.cleanup()

    def test_task_uses_core_skill_and_observed_outcome_scores(self):
        snap = self.e.step_one()
        block = snap['framework']
        self.assertGreater(block['skills']['registered'], 0)
        self.assertEqual(block['skills']['executed'], 1)
        self.assertEqual(block['reliability']['verified_events'], 1)
        kinds = [json.loads(b)['kind'] for b, in self.e.store.db.execute('SELECT body FROM events')]
        self.assertEqual(kinds.count('skill-executed'), 1)
        self.assertEqual(kinds.count('task-executed'), 1)
        cov = {r['module']: r['status'] for r in snap['coverage']}
        self.assertEqual(cov['cognition.epistemic'], 'live')
        self.assertEqual(cov['capabilities.skills'], 'live')
        self.assertEqual(cov['cognition.reliability'], 'partial')

    def test_research_coalesces_and_runs_a_real_paid_measurement(self):
        self.e.step_one()
        f = self.e.framework
        regime = self.e._current_regime
        a = f.request(regime, requester='a')
        b = f.request(regime, requester='b')
        self.assertEqual(a['status'], 'queued')
        self.assertEqual(b['status'], 'coalesced')
        declared = f.descriptors[a['key']]['cost']
        before = self.e.treasury.reserves()
        result = f.serve_pending()
        self.assertEqual(result['served'], 1)
        self.assertEqual(len(result['delivered']), 2)
        # Spend = the declared investigation + one charged delivery
        # message per waiter (Communication Rev2 wiring, doc 103).
        sent = [r for r in f.exchange_recent if r['status'] == 'delivered']
        self.assertEqual(sorted(r['to'] for r in sent), ['a', 'b'])
        self.assertEqual(before - self.e.treasury.reserves(),
                         declared + sum(r['cost'] for r in sent))
        # Coalesced waiters share ONE observation, not two.
        self.assertEqual(f.exchange.independent_support(
            [r['message'] for r in sent]),
            {'observations': 1, 'sources': 1})
        block = f.block()['research']['exchange']
        self.assertEqual(block['messages'], {'delivered': 2})
        self.assertEqual(f.block()['research']['exchange'], block)  # pure
        self.assertEqual(f.research.completed, 1)
        self.assertEqual(f.last_delivery['provenance'], 'learner-visible-validation')
        self.assertFalse(f.kb.lookup(a['key'])['verified'])
        self.assertEqual(f.analysis_recent[-1]['status'], 'completed')
        self.assertEqual(f.activities.snapshot()['job'], [])
        self.assertTrue(self.e.budgets.audit(self.e.budget_id)['balanced'])
        self.assertTrue(self.e.budgets.audit(self.e.runtime.budget_id)['balanced'])

    def test_operator_request_reports_queued_coalesced_completed_and_refused(self):
        self.e.step_one()
        regime = self.e._current_regime
        first = self.e.control('research_request', {'regime': regime})['control_result']
        again = self.e.control('research_request', {'regime': regime})['control_result']
        self.assertEqual(first['status'], 'queued')
        self.assertEqual(again, dict(first, status='coalesced'))
        self.assertEqual(self.e.framework.block()['research']['queued'], 1)
        self.e.control('step', {})
        block = self.e.framework.block()['research']
        self.assertEqual((block['queued'], block['completed']), (0, 1))
        self.assertNotIn('control_result', self.e.control('pause', {}))
        with self.assertRaises(Refused):
            self.e.control('research_request', {'regime': 'not-a-regime'})
        self.assertEqual(self.e.framework.block()['research']['queued'], 0)

    def test_read_only_snapshots_cannot_advance_framework_state(self):
        self.e.step_one()
        before = copy.deepcopy(self.e.framework.snapshot_state())
        events = self.e.store.db.execute('SELECT body FROM events').fetchall()
        for _ in range(20):
            self.e.framework.block()
            self.e.monitor.coverage()
            self.e.readouts.snapshot(self.e._regime(), [], {})
        self.assertEqual(before, self.e.framework.snapshot_state())
        self.assertEqual(events, self.e.store.db.execute('SELECT body FROM events').fetchall())

    def test_queued_research_and_scores_survive_checkpoint(self):
        self.e.step_one()
        ticket = self.e.framework.request(self.e._current_regime)
        bid = self.e.runtime.budget_id
        self.e._save_checkpoint('framework')
        self.e._restore_checkpoint('framework')
        self.assertEqual(self.e.runtime.budget_id, bid)
        self.assertIn(ticket['key'], self.e.framework.research.queue)
        self.assertEqual(self.e.framework.task_scores, 1)
        self.assertEqual(self.e.framework.serve_pending()['served'], 1)

    def test_stale_question_is_invalidated_without_acquisition(self):
        self.e.step_one()
        self.e.framework.request(self.e._current_regime)
        self.e.forest.nets[0].w2[0] += 0.1
        before = self.e.treasury.reserves()
        result = self.e.framework.serve_pending()
        self.assertEqual(result['served'], 0)
        self.assertEqual(self.e.treasury.reserves(), before)
        self.assertEqual(self.e.framework.research.queue, {})

    def test_unconfigured_real_connector_is_not_enabled_by_skill_binding(self):
        import tasks
        self.e.task_connector = tasks.RealConnector('unset')
        self.e._run_task(self.e._regime())
        self.assertEqual(self.e.framework.task_scores, 0)
        self.assertEqual(self.e.task_learner.blocked_total, 1)

    def test_intent_environment_runs_framework_sensing(self):
        self.e.store.close()
        self.e = O.Engine(nets=1, env_name='intent', capacity=2_000_000)
        snap = self.e.step_one()
        self.assertEqual(snap['framework']['interoception']['cycle'], snap['cycle'])

    def test_analysis_accepts_a_legitimate_companion_shape_update(self):
        from observatory.runtime_bridge import sync_runtime
        self.e.step_one()
        self.e.framework.request(self.e._current_regime)
        self.e.framework.serve_pending()
        worker = self.e.forest.nets[0]
        worker.grow(1, seed=7771)
        sync_runtime(self.e.runtime, self.e.forest)
        self.e.framework.request(self.e._current_regime)
        self.e.framework.serve_pending()
        self.assertEqual(self.e.framework.analysis_recent[-1]['status'], 'completed')
