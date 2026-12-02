"""Executable skill contracts, distinct from registration of descriptions."""
from pathlib import Path
import tempfile
import unittest

from brainos.app.runtime import Runtime
from brainos.capabilities.skills import SkillRegistry, SkillSpec, SkillExecutor
from brainos.kernel.contracts import Refused


class SkillExecutionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(Path(self.tmp.name)/'s.db', capacity={'flops': 20})
        self.reg = SkillRegistry(self.rt.store)
        self.spec = SkillSpec(name='demo', version=1, initiation='ready', policy='run',
                              termination='valid', validation='valid', rollback='undo',
                              cost={'flops': 3}, authority=dict(kind='effect', target='sim', operation='demo'))
        self.reg.register(self.spec, tested=True)
        self.calls = []
        self.executor = SkillExecutor(self.reg, self.rt.store, self.rt.budgets,
            self.rt.authority, 'operator', self.rt.budget_id,
            {'ready': lambda c: c.get('ready', False),
             'run': lambda c: self.calls.append('run') or {'ok': True},
             'valid': lambda c, r: isinstance(r.get('ok'), bool),
             'undo': lambda c, r: self.calls.append('undo')})

    def tearDown(self):
        self.rt.close()
        self.tmp.cleanup()

    def test_contract_executes_once_and_charges_once(self):
        self.assertEqual(self.executor.execute('demo', {'ready': True}), {'ok': True})
        self.assertEqual(self.calls, ['run'])
        self.assertEqual(self.rt.store.get('budget', self.rt.budget_id)['spent']['flops'], 3)

    def test_initiation_refuses_before_effect_or_cost(self):
        with self.assertRaises(Refused):
            self.executor.execute('demo', {'ready': False})
        self.assertEqual(self.calls, [])
        self.assertEqual(self.rt.store.get('budget', self.rt.budget_id)['spent']['flops'], 0)

    def test_failed_validation_rolls_back_but_keeps_attempt_cost(self):
        self.executor.bindings['run'] = lambda c: self.calls.append('run') or {'bad': True}
        with self.assertRaises(Refused):
            self.executor.execute('demo', {'ready': True})
        self.assertEqual(self.calls, ['run', 'undo'])
        self.assertEqual(self.rt.store.get('budget', self.rt.budget_id)['spent']['flops'], 3)

    def test_registry_restores_metadata_without_loading_code(self):
        restored = SkillRegistry(self.rt.store)
        self.assertEqual(restored.get('demo', 1), self.spec)

    def test_unbound_policy_refuses_before_effect(self):
        del self.executor.bindings['run']
        with self.assertRaises(Refused):
            self.executor.execute('demo', {'ready': True})
        self.assertEqual(self.calls, [])
