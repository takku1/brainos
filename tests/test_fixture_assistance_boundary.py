"""Scenario curricula and evaluator teaching are explicit controls only."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.test_cyber_demo import tmpwork


class FixtureAssistanceBoundaryTest(unittest.TestCase):
    def engine(self, mode):
        module = tmpwork()
        engine = module.Engine(nets=1, env_name='cyber', cyber_mode=mode,
                               training_workers=1, edge_mode='none')
        self.addCleanup(engine.store.close)
        return engine

    def test_procedural_cycle_has_no_scenario_task_catalogue_or_teacher(self):
        engine = self.engine('procedural')
        self.assertIsNone(engine.task_learner)
        self.assertEqual(engine.framework.registry._skills, {})
        from brainos.kernel.contracts import Refused
        with self.assertRaisesRegex(Refused, 'fixture mode'):
            engine.framework.execute_task('triage-alert', 'context-0', 0.5)
        discovery = engine.discovery
        before = discovery['agent'].steps
        with patch.object(discovery['eval'], 'task', side_effect=AssertionError('fixture teacher leaked')):
            snapshot = engine.step_one()
        self.assertGreater(discovery['agent'].steps, before)
        self.assertFalse(engine._discovery_readout()['assistance']['teaching_enabled'])
        self.assertEqual(engine._discovery_readout()['assistance']['retained_taught_steps'], 0)
        self.assertIsNone(snapshot['tasks'])
        self.assertTrue(engine.budgets.audit(discovery['budget_id'])['balanced'])

    def test_fixture_keeps_catalogue_and_periodic_teaching(self):
        engine = self.engine('fixture')
        import tasks
        self.assertIsNotNone(engine.task_learner)
        self.assertEqual({name for name, _ in engine.framework.registry._skills}, set(tasks.TASKS))
        evaluator = engine.discovery['eval']
        with patch.object(evaluator, 'task', wraps=evaluator.task) as teacher:
            engine._discovery_step()
        teacher.assert_called_once()
        self.assertTrue(engine._discovery_readout()['assistance']['teaching_enabled'])
        self.assertGreater(engine._discovery_readout()['assistance']['retained_taught_steps'], 0)

    def test_explicit_state_directory_preserves_default_owner_and_restores_itself(self):
        engine = self.engine('fixture')
        module = __import__('observatory_server')
        original_path = engine.db_path
        before = original_path.read_bytes()
        with TemporaryDirectory() as directory:
            other = module.Engine(nets=1, env_name='cyber', cyber_mode='procedural',
                                  training_workers=1, work_dir=directory)
            try:
                self.assertEqual(other.db_path, Path(directory).resolve() / 'live.db')
                other.step_one()
                other._save_checkpoint('independent')
                other._restore_checkpoint('independent')
                self.assertEqual(other.forest.cycle, 1)
                self.assertEqual(other.db_path.parent, Path(directory).resolve())
            finally:
                other.store.close()
        self.assertEqual(engine.db_path, original_path)
        self.assertEqual(original_path.read_bytes(), before)
        engine.step_one()


if __name__ == '__main__':
    unittest.main()
