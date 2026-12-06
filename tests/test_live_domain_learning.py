"""Live O1 acceptance uses the real Observatory and its real Forest owners."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
import json
import os
import socket
import subprocess
import time
import urllib.request
from unittest.mock import patch
from brainos.kernel.contracts import Refused

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'demo'), str(ROOT / 'src')]
import observatory_server as O
from brainos.cognition.epistemic import KnowledgeBase


class LiveDomainLearningTest(unittest.TestCase):
    def test_refused_queue_admission_leaves_no_orphan_objective(self):
        learning = self.engine.framework.domain_learning
        state = deepcopy(learning.state)
        descriptors = deepcopy(self.engine.framework.descriptors)
        before = self.engine.framework.activities.objective_graph()
        with patch.object(self.engine.framework.research, 'request',
                          side_effect=Refused('test admission refusal')):
            with self.assertRaisesRegex(Refused, 'test admission'):
                learning.request(24)
        self.assertEqual(learning.state, state)
        self.assertEqual(self.engine.framework.descriptors, descriptors)
        self.assertEqual(self.engine.framework.activities.objective_graph(), before)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = O.Engine(nets=1, env_name='cyber', cyber_mode='procedural',
            edge_mode='dynamic', training_workers=1, work_dir=Path(self.temp.name),
            domain_research=True)
        self.addCleanup(lambda: self.engine.store.close())

    def acquire(self, cycle=24):
        learning = self.engine.framework.domain_learning
        ticket = learning.request(cycle)
        self.assertEqual(ticket['status'], 'queued')
        delivery = self.engine.framework.serve_pending()
        self.assertEqual(delivery['served'], 1, self.engine.framework.block())
        return learning

    def test_population_readout_uses_durable_measured_lineage(self):
        e = self.engine
        e.store.put('lineage', 'n0', dict(child='n0', parent='retired-parent',
                                      born=17, reason='development:bud'))
        row = e.operator_snapshot()['nets'][0]
        self.assertEqual(row['parent'], 'retired-parent')
        self.assertEqual(row['born'], 17)
        self.assertEqual(row['lineage_reason'], 'development:bud')

    def test_live_cell_acquires_without_failure_and_research_generates_new_goal(self):
        e = self.engine
        learning = e.framework.domain_learning
        self.assertEqual(len(learning.state['known']), 1)
        net = e.forest.nets[0]
        before = net.snapshot()
        params = deepcopy(e.runtime.scheduler.cells[net.id].params)
        for component in learning.estate.components.values():
            component.oracle = lambda row: self.fail('learner accessed independent oracle')
        learning = self.acquire()
        self.assertEqual(len(learning.state['known']), 2)
        self.assertEqual(len(learning.state['retained']), 1)
        self.assertEqual(net.snapshot(), before)  # S6 cannot change Forest weights.
        self.assertEqual(e.runtime.scheduler.cells[net.id].params, params)
        first = learning.state['goals'][0]
        self.assertEqual(first['pressure'], 'epistemic')
        self.assertIsNone(first['expected_gain'])
        self.assertTrue(learning.contexts.tasks)
        learning = self.acquire(48)
        second = learning.state['goals'][1]
        self.assertEqual(second['parent'], first['key'])
        self.assertEqual(second['pressure'], 'relational')
        self.assertEqual(len(e.forest.nets), 1)
        graph = e.framework.activities.objective_graph()
        self.assertEqual(len(graph['nodes']), 2)
        self.assertTrue(all(g['state'] == 'resolved' for g in graph['nodes']))
        self.assertTrue(any(r['source'] == first['key'] and r['target'] == second['key']
                            and r['relation'] == 'enables' for r in graph['relations']))
        intention = e.framework.activities._get('intention', second['key'])
        self.assertEqual(intention['objective'], second['key'])
        self.assertEqual(intention['objective_revision'], 2)
        learning._invalidate_objectives(second['component'], second['evidence'],
                                        'test observed change')
        self.assertEqual(e.framework.activities._get('objective', second['key'])['state'],
                         'invalidated')
        self.assertTrue(e.budgets.audit(e.budget_id)['balanced'])

    def test_actual_forest_learns_acquired_experience_even_when_rules_succeed(self):
        learning = self.acquire()
        f = self.engine.forest
        key = next(iter(learning.contexts.tasks))
        net = f.nets[0]
        _, probe = f.seasons.train_block(key, 1201)
        before = net.evaluate(probe)['mse']
        version = net.competence_version()
        spent = self.engine.store.get('budget', self.engine.budget_id)['spent']['flops']
        for _ in range(8):
            f.run_cycle(key, 1201)
        self.assertLess(net.evaluate(probe)['mse'], before)
        self.assertNotEqual(net.competence_version(), version)
        self.assertGreater(self.engine.store.get('budget', self.engine.budget_id)['spent']['flops'], spent)
        task = learning.contexts.tasks[key]
        for samples in task['components'].values():
            self.assertTrue(samples['audit'])
            self.assertFalse({tuple(x) for x, _ in samples['audit']} &
                             {tuple(x) for x, _ in samples['train'] + samples['probe']})

    def test_observers_are_pure_and_unfunded_work_cannot_claim_competence(self):
        learning = self.engine.framework.domain_learning
        before = self.engine.store.event_count()
        first = learning.block()
        self.assertEqual(learning.block(), first)
        self.assertEqual(self.engine.store.event_count(), before)
        learning.MIN_RESERVE = 10**30
        self.assertIsNone(learning.request(24))
        self.assertEqual(learning.state['goals'], [])
        self.assertFalse(learning.state['retained'])
        self.assertIsNone(learning.role('n0'))

    def test_opt_in_setting_and_knowledge_survive_checkpoint_restore(self):
        learning = self.acquire()
        e = self.engine
        snapshot = e._checkpoint_data()
        expected = deepcopy(learning.state['retained'])
        expected_graph = e.framework.activities.objective_graph()
        e._restore_data(snapshot)
        self.assertTrue(e.domain_research)
        self.assertEqual(e.framework.domain_learning.state['retained'], expected)
        self.assertTrue(e.framework.domain_learning.contexts.tasks)
        e.recovery.commit()
        runtime_id, training_id = e.runtime.budget_id, e.budget_id
        spent = e.store.get('budget', training_id)['spent']['flops']
        e.store.close()
        self.engine = O.Engine(nets=1, env_name='cyber', cyber_mode='procedural',
            edge_mode='dynamic', training_workers=1, work_dir=Path(self.temp.name),
            domain_research=True)
        # The placeholder owner must not rebind saved Instruments.
        self.assertIsNone(self.engine.framework.domain_learning)
        self.engine.recovery.recover()
        self.assertEqual(self.engine.runtime.budget_id, runtime_id)
        self.assertEqual(self.engine.budget_id, training_id)
        self.assertGreaterEqual(self.engine.store.get('budget', training_id)['spent']['flops'], spent)
        self.assertEqual(self.engine.framework.domain_learning.state['retained'], expected)
        self.assertEqual(self.engine.framework.activities.objective_graph(), expected_graph)

    def test_main_observatory_cycle_executes_the_loop_without_a_sidecar(self):
        e = self.engine
        before = e.runtime.budget_id
        for _ in range(30):
            e.advance()
        domain = e.framework.domain_learning.block()
        self.assertGreaterEqual(domain['retained'], 1)
        self.assertGreaterEqual(domain['known'], 2)
        self.assertTrue(any(key.startswith('acquired-') for key in e.forest.seasons.schedule()))
        self.assertEqual(e.runtime.budget_id, before)
        self.assertIsNone(e.fault)
        self.assertTrue(e.treasury.audit()['balanced'])

    def test_descendant_can_research_and_role_names_require_evidence(self):
        learning = self.acquire()
        e = self.engine
        from brainos.ecology.nets import TinyNet
        from observatory.runtime_bridge import sync_runtime
        # A genuine Forest/Runtime child fixture, with the same inherited
        # research mechanism, not a fake learner or a second population.
        child = TinyNet('descendant', 4, 6, 101)
        e.forest.add_net(child, sponsor_id='n0')
        sync_runtime(e.runtime, e.forest)
        self.assertIsNone(learning.role(child.id))
        self.acquire(48)
        self.assertEqual(learning.state['goals'][-1]['requester'], child.id)
        role = learning.role(child.id)
        self.assertIsNotNone(role)
        self.assertIn('procedural', role['status'])
        self.assertNotIn('ransomware', role['description'].lower())
        self.assertEqual(child.id, 'descendant')

    def test_tampered_training_labels_are_refused(self):
        learning = self.acquire()
        key = next(iter(learning.state['retained'].values()))
        payload = deepcopy(self.engine.framework.kb.lookup(key)['payload'])
        payload['samples']['train'][0][1] = 1 - payload['samples']['train'][0][1]
        from brainos.kernel.contracts import Refused
        with self.assertRaisesRegex(Refused, 'paid observation'):
            learning.accept(payload)


class VerifiedRetentionTest(unittest.TestCase):
    def test_verified_knowledge_outlives_transient_measurement_cache(self):
        from brainos.kernel.store import Store
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / 'kb.db')
            try:
                kb = KnowledgeBase(store, max_entries=2, retention='verified-first')
                kb.consolidate('skill', 'domain', {'rule': 1}, 'verified', 0, verified=True)
                for i in range(5):
                    kb.consolidate('validation-' + str(i), 'measure', {'mse': i}, 'observation',
                                   i + 1, verified=False)
                self.assertIsNotNone(kb.lookup('skill', require_verified=True))
                self.assertEqual(len(kb._entries), 2)
            finally:
                store.close()


class DomainEntryTest(unittest.TestCase):
    def test_original_script_starts_opt_in_without_pythonpath_and_serves_original_ui(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with socket.socket() as address:
                address.bind(('127.0.0.1', 0))
                port = address.getsockname()[1]
            env = dict(os.environ)
            env.pop('PYTHONPATH', None)
            with (folder / 'server.log').open('w', encoding='utf-8') as log:
                child = subprocess.Popen([getattr(sys, '_base_executable', sys.executable), '-u',
                    str(ROOT / 'demo/observatory_server.py'), '--domain-research',
                    '--work-dir', str(folder), '--port', str(port)],
                    cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
                try:
                    state = None
                    deadline = time.monotonic() + 20
                    while child.poll() is None and time.monotonic() < deadline:
                        try:
                            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/snapshot', timeout=1) as response:
                                state = json.load(response)
                            break
                        except OSError:
                            time.sleep(.05)
                    self.assertIsNotNone(state, (folder / 'server.log').read_text())
                    self.assertTrue(state['framework']['domain_learning']['enabled'])
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=5) as response:
                        self.assertEqual(response.read(), (ROOT / 'demo/web/index.html').read_bytes())
                finally:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=15)
