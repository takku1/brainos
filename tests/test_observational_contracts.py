"""Read/measure/act and progress-relative health contracts from doc 94."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'demo'))
import observatory_server as O
from population_cap import AdaptiveCap


class ObservationalContractTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        p = Path(self.tmp.name)
        self.paths = patch.multiple(O, WORK=p, DB_PATH=p/'live.db', CKPT_DIR=p/'checkpoints')
        self.paths.start()
        self.e = O.Engine(nets=2, edge_mode='none')

    def tearDown(self):
        self.e.store.close()
        self.paths.stop()
        self.tmp.cleanup()

    def test_snapshot_does_not_drain_journal_or_change_cell_status(self):
        self.e.store.event('audit-pending-event', cycle=0)
        self.e.net_status['n0'] = 'learning'
        before = copy.deepcopy((self.e.tally.gov_counts, self.e.net_status, self.e.tally.last_seq))
        self.e.readouts.snapshot(self.e._regime(), [], {})
        self.assertEqual((self.e.tally.gov_counts, self.e.net_status, self.e.tally.last_seq), before)

    def test_ingestion_processes_all_events_but_bounds_display(self):
        for _ in range(150):
            self.e.store.event('audit-event', cycle=0)
        self.assertEqual(len(self.e.tally.tail(limit=60)), 60)
        self.assertEqual(self.e.tally.gov_counts['audit-event'], 150)

    def test_normal_edge_verdict_is_not_a_divergence(self):
        self.e._current_regime = 'stationary'
        self.e.store.event('edge-promoted', edge='example', cycle=0)
        self.e.tally.tail()
        self.assertEqual(self.e.tally.div_by_regime, {})

    def test_history_does_not_substitute_a_different_cycle(self):
        self.e.step_one()
        result = self.e.readouts.cycle_history(999999)
        self.assertIsNone(result['record'])
        self.assertEqual(result['requested_cycle'], 999999)

    def test_starving_unowned_cell_gets_a_real_training_slot(self):
        e = self.e
        e.router.owners = {r: ['n0'] for r in e.forest.seasons.schedule()}
        e.forest.last_trained['n1'] = -100
        before = e.forest.slot_counts['n1']
        e.step_one()
        self.assertGreater(e.forest.slot_counts['n1'], before)
        self.assertTrue(e.treasury.audit()['balanced'])

    def test_population_mean_is_separate_from_best_owner_diagnostic(self):
        e = self.e
        regime = e._regime()
        e.forest.probe = {'n0': 0.01, 'n1': 0.99}
        e.router.owners = {regime: ['n0']}
        sample = e.readouts.snapshot(regime, [], {})
        for cycle in range(10):
            row = copy.deepcopy(sample)
            row['cycle'] = cycle
            e.monitor.telemetry.record_snapshot(row, {})
        health = e.readouts.health(sample['nets'])
        self.assertAlmostEqual(health['population_learning'][0]['late'], 0.5)
        self.assertAlmostEqual(health['learning'][0]['late'], 0.01)
        self.assertNotIn('Campaigns not improving', [x['title'] for x in health['findings']])

    def test_legacy_render_counted_durations_are_not_certified_cycles(self):
        self.e.organ_reg.restore_state({'streaks': {'cell-starvation': 999}})
        self.assertEqual(self.e.organ_reg.streaks, {})

    def test_cap_does_not_reward_starvation_as_efficiency(self):
        cap = AdaptiveCap()
        health = {'has_data': True, 'audit_balanced': True, 'fault': None,
                  'reserves_frac': 1, 'utilisation': 1, 'child_survival': 1, 'starving': 2}
        self.assertEqual(cap.review(50, health), cap.initial)
