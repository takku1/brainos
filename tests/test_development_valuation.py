"""Opt-in comparative development and observed-demand dormancy."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from brainos.cognition.development import DevelopmentLoop
from brainos.ecology.nets import TinyNet
from brainos.ecology.organization import Organization


def make():
    o = Organization(lambda i, n, h, s: TinyNet(i, n, h, s),
                     lambda key, tag, n: [([0.0], 0.0)] * n, 1)
    o.add_cell(2, 1, ['a'])
    o.add_cell(2, 2, ['b'])
    def evaluate(org, keys=None):
        return 1.0
    return o, evaluate


class DevelopmentValuationTest(unittest.TestCase):
    def test_capacity_trial_at_population_cap_records_unknown_net_value(self):
        o, ev = make()
        loop = DevelopmentLoop(o, ev, persist=1, max_cells=2, integrated=True)
        with patch.object(loop, 'measure', return_value=[
                ('saturation', 'c0', {'error': .3, 'prev': .3})]):
            entry = loop.step(1)
        growth = [r for r in entry['tried'] if r[0] == 'grow']
        self.assertEqual(growth, [('grow', 'c0', False)])
        self.assertGreaterEqual(len(entry['needs'][0]['hypotheses']), 2)
        trial = next(r for r in entry['opportunities'] if r['operation'] == 'grow')
        self.assertEqual(trial['status'], 'rejected')
        self.assertIsNone(trial['benefit'])
        self.assertIsNone(trial['net_value'])
        self.assertEqual(trial['outcome']['control_loss'], 1.0)
        self.assertEqual(trial['outcome']['candidate_loss'], 1.0)

    def test_invalid_opt_in_configuration_refused(self):
        o, ev = make()
        with self.assertRaises(ValueError):
            DevelopmentLoop(o, ev, select='oracle')
        with self.assertRaises(ValueError):
            DevelopmentLoop(o, ev, select='value', max_trials=0)

    def test_comparative_selection_can_choose_later_pressure_with_same_trial_cap(self):
        pressure = [('redundancy', ('c0', 'c1'), {'rel_difference': .5}),
                    ('low-value', 'c1', {'heir': 'c0', 'base': 1., 'without': .2})]
        o, ev = make()
        loop = DevelopmentLoop(o, ev, select='value', max_trials=1, persist=1)
        with patch.object(loop, 'measure', return_value=pressure):
            entry = loop.step(0)
        trials = [r for r in entry['tried'] if isinstance(r[2], bool)]
        self.assertEqual(len(trials), 1)
        self.assertEqual(trials[0][0], 'retire')
        self.assertIn('value_candidates', entry)
        o2, ev2 = make()
        fixed = DevelopmentLoop(o2, ev2, max_trials=1, persist=1)
        with patch.object(fixed, 'measure', return_value=pressure):
            fixed_entry = fixed.step(0)
        self.assertEqual(fixed_entry['tried'][0][0], 'absorb')
        self.assertEqual(sum(isinstance(t[2], bool) for t in fixed_entry['tried']), 1)

    def test_empirical_history_can_reorder_operations_within_pressure(self):
        o, ev = make()
        loop = DevelopmentLoop(o, ev, select='value', max_trials=1)
        target = ('c0', 'c1')
        loop.trial_rel[('absorb', str(target))] = [.1]
        loop.trial_rel[('merge', str(target))] = [-.3]
        with patch.object(loop, 'measure', return_value=[
                ('redundancy', target, {'rel_difference': .01})]):
            entry = loop.step(0)
        self.assertEqual(entry['tried'][0][0], 'merge')
        self.assertIn('empirical', entry['value_candidates'][0]['basis'])

    def test_dormancy_needs_observed_recurrence_and_reassigns_then_wakes(self):
        o, ev = make()
        loop = DevelopmentLoop(o, ev, dormancy=True, max_trials=1, reuse_value=10,
                               dormancy_holding_cost=.1, reuse_horizon=4)
        loop.note_demand(['b'], 0)
        loop.note_demand(['b'], 2)
        loop.note_demand(['a'], 3)
        pressure = [('low-value', 'c1', {'heir': 'c0', 'base': 1., 'without': 1.})]
        with patch.object(loop, 'measure', return_value=pressure):
            entry = loop.step(3)
        self.assertEqual(entry['kept'][0], 'dormant')
        self.assertEqual(o.archive['c1']['state'], 'dormant')
        self.assertEqual(o.owners('b'), {'c0'})
        self.assertTrue(set().union(*(o.owners(k) for k in o.resp)) <= set(o.cells))
        loop.note_demand(['b'], 4)
        entry = loop.step(4)
        self.assertEqual(entry['kept'][0], 'wake')
        self.assertIn('c1', o.cells)
        self.assertEqual(o.owners('b'), {'c1'})

    def test_no_demand_history_never_invents_dormancy_value(self):
        o, ev = make()
        loop = DevelopmentLoop(o, ev, dormancy=True, max_trials=1)
        with patch.object(loop, 'measure', return_value=[
                ('low-value', 'c1', {'heir': 'c0', 'base': 1., 'without': 1.})]):
            entry = loop.step(0)
        self.assertEqual(entry['kept'][0], 'retire')

    def test_adverse_wake_rolls_back_and_consumes_trial_cap(self):
        o, ev = make()
        loop = DevelopmentLoop(o, ev, dormancy=True, max_trials=1, reuse_value=10)
        loop.note_demand(['b'], 0)
        loop.note_demand(['b'], 2)
        loop.note_demand(['a'], 3)
        pressure = [('low-value', 'c1', {'heir': 'c0', 'base': 1., 'without': 1.})]
        with patch.object(loop, 'measure', return_value=pressure):
            loop.step(3)
        loop.evaluate = lambda org, keys=None: 2. if 'c1' in org.cells else 1.
        loop.note_demand(['b'], 4)
        with patch.object(loop, 'measure', return_value=[]):
            entry = loop.step(4)
        self.assertEqual(entry['tried'], [('wake', 'c1', False)])
        self.assertNotIn('c1', o.cells)
        self.assertEqual(o.owners('b'), {'c0'})
        self.assertEqual(o.archive['c1']['state'], 'dormant')

    def test_default_and_explicit_fixed_have_identical_entries_and_states(self):
        a, ev = make()
        b, ev2 = make()
        x = DevelopmentLoop(a, ev)
        y = DevelopmentLoop(b, ev2, select='fixed', dormancy=False)
        for window in range(3):
            self.assertEqual(x.step(window), y.step(window))
            self.assertEqual(a.state(), b.state())
        self.assertEqual(set(x.log[0]), {'window', 'pressures', 'tried', 'kept'})

    def test_divergence_precedes_profitable_optional_candidates(self):
        o, ev = make()
        loop = DevelopmentLoop(o, ev, select='value', max_trials=1)
        pressures = [('low-value', 'c1', {'heir': 'c0', 'base': 1., 'without': 0.}),
                     ('divergence', 'c0', {'errors': {'a': float('inf')}})]
        with patch.object(loop, 'measure', return_value=pressures):
            entry = loop.step(0)
        self.assertEqual(entry['kept'][0], 'quarantine')


if __name__ == '__main__':
    unittest.main()
