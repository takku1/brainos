"""The named generalist composition uses existing owners and recovery."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]
import observatory_server as O
from brainos.kernel.contracts import Refused


class IntegrationProfileTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.e = self.open(self.path)
        self.addCleanup(lambda: self.e.store.close())

    @staticmethod
    def open(path):
        return O.Engine(nets=1, env_name='cyber', edge_mode='dynamic', work_dir=path,
                        training_workers=1)

    def test_explicit_profile_composes_existing_owners_and_preserves_limits(self):
        e = self.e
        self.assertIsNone(e.framework.domain_learning)
        self.assertNotIn('integration_profile', e._init_record())
        budget, forest, activities = e.budget_id, e.forest, e.framework.activities
        limits = (e.reserve_cap, e.income, e.develop.budget_fraction, e.develop.arm_flops)
        e.activate_integration_profile('minimal-origin-v1')
        self.assertIs(e.forest, forest)
        self.assertIs(e.framework.activities, activities)
        self.assertEqual(e.budget_id, budget)
        self.assertEqual(limits, (e.reserve_cap, e.income, e.develop.budget_fraction, e.develop.arm_flops))
        self.assertEqual(len(e.forest.nets), 1)
        self.assertEqual(e.framework.domain_learning.state['agenda'],
                         dict(policy='observed-demand', seed=e.seed_start))
        self.assertTrue(e.budgets.audit(budget)['balanced'])
        self.assertEqual(e.integration_profile_record()['id'], 'minimal-origin-v1')

    def test_existing_run_is_not_silently_migrated(self):
        self.e.step_one()
        before = self.e.framework.snapshot_state()
        with self.assertRaisesRegex(Refused, 'migration'):
            self.e.activate_integration_profile('minimal-origin-v1')
        self.assertEqual(self.e.framework.snapshot_state(), before)
        self.assertIsNone(self.e.integration_profile)

    def test_incompatible_activation_is_refused_before_research(self):
        self.e.growth = True
        before = self.e.store.event_count()
        with self.assertRaisesRegex(Refused, 'incompatible'):
            self.e.activate_integration_profile('minimal-origin-v1')
        self.assertEqual(self.e.store.event_count(), before)
        self.assertIsNone(self.e.framework.domain_learning)
        with self.assertRaisesRegex(Refused, 'unknown research'):
            self.e.activate_integration_profile('minimal-origin-v1', research_policy='oracle')

    def test_no_research_observes_but_does_not_adopt_acquisition_objectives(self):
        e = self.e
        e.activate_integration_profile('minimal-origin-v1', research_policy='no-research')
        before = e.framework.activities.objective_graph()
        for _ in range(12):
            e.step_one()
        learning = e.framework.domain_learning
        self.assertIsNone(learning.request(24))
        self.assertGreater(learning.state['outcomes']['events'], 0)
        self.assertEqual(learning.state['outcomes']['events'], learning.state['outcomes']['abstained'])
        self.assertEqual(learning.state['goals'], [])
        self.assertEqual(learning.state['retained'], {})
        self.assertEqual(e.framework.activities.objective_graph(), before)
        self.assertIn('no-research control', learning.block()['blocked'])
        self.assertTrue(e.budgets.audit(e.budget_id)['balanced'])

    def test_random_agenda_uses_reproducible_seed_in_distinct_stores(self):
        other = self.open(self.path / 'other')
        try:
            self.assertNotEqual(other.runtime.budget_id, self.e.runtime.budget_id)
            choices = []
            for e in (self.e, other):
                e.activate_integration_profile('minimal-origin-v1', research_policy='random')
                for _ in range(18):
                    e.step_one()
                learning = e.framework.domain_learning
                self.assertGreater(len(learning.state['known']), 1)
                self.assertEqual(learning.request(24)['status'], 'queued')
                choices.append(learning.state['goals'][-1]['component'])
            self.assertEqual(*choices)
        finally:
            other.store.close()

    def test_profile_and_control_survive_authoritative_recovery_and_reads_are_pure(self):
        e = self.e
        e.activate_integration_profile('minimal-origin-v1', research_policy='no-research')
        e.recovery.commit()
        for _ in range(6):
            e.step_one()
        e.recovery.commit()
        state = deepcopy(e.framework.domain_learning.state)
        cursor = e.develop.loop.diagnosis_cursor
        e.store.close()
        self.e = self.open(self.path)
        self.e.recovery.recover()
        e = self.e
        self.assertEqual(e.integration_profile, 'minimal-origin-v1')
        self.assertEqual(e.framework.domain_learning.state, state)
        self.assertEqual(e.develop.loop.diagnosis_cursor, cursor)
        e.activate_integration_profile('minimal-origin-v1')  # no implicit control switch
        before = deepcopy(e._checkpoint_data())
        seq = e.store.event_count()
        self.assertEqual(e.operator_snapshot()['config']['integration_profile']['id'], 'minimal-origin-v1')
        self.assertEqual(e._checkpoint_data(), before)
        self.assertEqual(e.store.event_count(), seq)
        with self.assertRaisesRegex(Refused, 'cannot change'):
            e.activate_integration_profile('minimal-origin-v1', research_policy='random')

    def test_incompatible_checkpoint_is_rejected_before_current_owner_changes(self):
        e = self.e
        e.activate_integration_profile('minimal-origin-v1')
        data = deepcopy(e._checkpoint_data())
        data['init']['domain_research'] = False
        owner, version = e.forest, e.forest.nets[0].competence_version()
        with self.assertRaisesRegex(Refused, 'incompatible'):
            e._restore_data(data)
        self.assertIs(e.forest, owner)
        self.assertEqual(e.forest.nets[0].competence_version(), version)

    def test_profile_cannot_be_reinterpreted_by_legacy_reset_or_missing_agenda(self):
        e = self.e
        e.activate_integration_profile('minimal-origin-v1')
        before = deepcopy(e._checkpoint_data())
        seq = e.store.event_count()
        for command in ('fresh', 'replay'):
            with self.subTest(command=command), self.assertRaisesRegex(Refused, 'unsupported'):
                e.control(command, {})
        broken = deepcopy(before)
        broken['framework']['domain_learning'].pop('agenda')
        with self.assertRaisesRegex(Refused, 'agenda policy'):
            e._restore_data(broken)
        self.assertEqual(e._checkpoint_data(), before)
        self.assertEqual(e.store.event_count(), seq)
