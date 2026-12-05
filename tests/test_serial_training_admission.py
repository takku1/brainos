"""Bounded learning attempts cannot publish without authority or erase cost."""
import unittest
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from tests.test_1br import make_forest
from brainos.ecology.nets import TinyNet
from brainos.ecology.seasons import Seasons
from brainos.kernel.contracts import Refused


def model(net):
    return {key: value for key, value in net.snapshot().items() if key not in ('flops', 'experience')}


class SerialTrainingAdmissionTest(unittest.TestCase):
    def forest(self):
        forest, store = make_forest(n_nets=1, arm='F0', edge_mode='none')
        self.addCleanup(store.close)
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        return forest, train, probe

    def test_refused_promotion_preserves_model_and_pays_attempt(self):
        forest, train, probe = self.forest()
        before = model(forest.nets[0])
        with patch.object(forest.authority, 'check', side_effect=Refused('promotion denied')):
            forest.run_custom_cycle(train, probe, trainees=['n0'])
        self.assertEqual(model(forest.nets[0]), before)
        self.assertGreater(forest.store.get('budget', forest.budget_id)['spent']['flops'], 0)
        self.assertTrue(forest.budgets.audit(forest.budget_id)['balanced'])

    def test_failure_after_training_preserves_model_and_pays_attempt(self):
        forest, train, probe = self.forest()
        before = model(forest.nets[0])
        original = TinyNet.train
        def fail(net, *args, **kwargs):
            original(net, *args, **kwargs)
            raise RuntimeError('post-compute failure')
        with patch.object(TinyNet, 'train', fail):
            with self.assertRaisesRegex(RuntimeError, 'post-compute failure'):
                forest.run_custom_cycle(train, probe, trainees=['n0'])
        self.assertEqual(model(forest.nets[0]), before)
        self.assertGreater(forest.store.get('budget', forest.budget_id)['spent']['flops'], 0)
        self.assertGreater(forest.nets[0].flops, 0)
        self.assertTrue(forest.budgets.audit(forest.budget_id)['balanced'])

    def test_work_runs_on_private_candidate_after_durable_admission(self):
        forest, train, probe = self.forest()
        original = TinyNet.train
        seen = []
        def inspect(net, *args, **kwargs):
            seen.append(net)
            self.assertIsNot(net, forest.nets[0])
            self.assertFalse(forest.store.db.in_transaction)
            holdings = forest.store.find('holding')
            self.assertTrue(any(record.get('phase') == 'started' for record in holdings))
            return original(net, *args, **kwargs)
        with patch.object(TinyNet, 'train', inspect):
            forest.run_custom_cycle(train, probe, trainees=['n0'])
        self.assertEqual(len(seen), 1)

    def test_outer_transaction_cannot_hide_admission(self):
        forest, train, probe = self.forest()
        with patch.object(TinyNet, 'train') as train_call:
            with forest.store.transaction():
                with self.assertRaisesRegex(Refused, 'durable admission'):
                    forest.run_custom_cycle(train, probe, trainees=['n0'])
        train_call.assert_not_called()
        self.assertEqual(forest.store.get('budget', forest.budget_id)['spent']['flops'], 0)

    def test_publication_failure_restores_model_but_not_expenditure(self):
        forest, train, probe = self.forest()
        before = model(forest.nets[0])
        original = forest._journal
        def fail(kind, **fields):
            if kind == 'promoted':
                raise RuntimeError('publication failed')
            return original(kind, **fields)
        with patch.object(forest, '_journal', fail):
            with self.assertRaisesRegex(RuntimeError, 'publication failed'):
                forest.run_custom_cycle(train, probe, trainees=['n0'])
        self.assertEqual(model(forest.nets[0]), before)
        self.assertGreater(forest.store.get('budget', forest.budget_id)['spent']['flops'], 0)

    def test_process_death_retains_started_liability_and_reconciles_once(self):
        from brainos.app.runtime import Runtime
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, str(Path(__file__).with_name('serial_training_crash_worker.py')),
                                     directory], capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(result.returncode, 41, result.stdout + result.stderr)
            ids = json.loads((Path(directory) / 'ids.json').read_text(encoding='utf-8'))
            for _ in range(2):
                runtime = Runtime(Path(directory) / 'store.db', resume_budget_id=ids['runtime'])
                try:
                    budget = runtime.store.get('budget', ids['training'])
                    self.assertEqual(budget['spent']['flops'], ids['cost'])
                    self.assertEqual(runtime.budgets.audit(ids['training'])['detail']['flops']['held'], 0)
                    self.assertTrue(runtime.budgets.audit(ids['training'])['balanced'])
                finally:
                    runtime.store.close()
