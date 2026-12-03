"""S3 whole-history consistency, interval bounds, persistence and S2 seam."""
import json
import sys
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

from hypothesis import given, settings, strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from brainos.cognition.modelset import ModelSet
from brainos.cognition.viability import admit

CONFIG = {'id': 'sensor', 'version': '1'}


def candidate(mid='static', a=1, b=0, c=0, scale=1, offset=0):
    return dict(id=mid, version='1', dynamics=dict(a=a, b=b, c=c),
                observations=[dict(CONFIG, scale=scale, offset=offset)])


def family(candidates=None, initial=None, process=0, measurement=0):
    candidates = candidates or [candidate()]
    return ModelSet(candidates, process_bound=process, measurement_bound=measurement,
        initial_states=initial or {m['id']: [(0, 0), (1, 1)] for m in candidates}, regime=0)


class ModelSetTest(unittest.TestCase):
    def test_initial_state_ambiguity_does_not_reset_per_sample(self):
        models = family([candidate(), candidate('flip', a=-1, c=1)])
        self.assertEqual(models.update(0, 0, config=CONFIG)['members'], ['flip', 'static'])
        result = models.update(0, 1, config=CONFIG)
        self.assertEqual(result['members'], ['flip'])
        self.assertEqual(result['removed'], ['static'])
        # A residual-only oracle can independently fit both y=0 and y=1 using
        # different static initial states. There is no single fitting trajectory.
        self.assertTrue(all(any(x == y for x in (0, 1)) for y in (0, 1)))

    def test_interval_union_keeps_gaps(self):
        models = family(initial={'static': [(0, 0), (2, 2)]})
        self.assertTrue(models.update(0, 1, config=CONFIG)['empty'])

    def test_process_measurement_bounds_and_negative_scale(self):
        models = family([candidate(a=-2, b=1, c=1, scale=-2, offset=1)],
                        initial={'static': [(1, 2)]}, process=F(1, 2), measurement=1)
        # Predicted next state [-3.5,-.5], observation y=3 permits [-1.5,-.5].
        result = models.update(0, 3, config=CONFIG)
        self.assertFalse(result['empty'])
        self.assertEqual(models.state_intervals('static'), [(F(-3, 2), F(-1, 2))])
        exact = family(initial={'static': [(0, 0)]}, process=1, measurement=1)
        self.assertFalse(exact.update(0, 2, config=CONFIG)['empty'])
        self.assertEqual(exact.state_intervals('static'), [(F(1), F(1))])

    def test_zero_scale_can_supply_no_state_information(self):
        models = family([candidate(scale=0, offset=2)], process=F(1, 4))
        self.assertFalse(models.update(0, 2, config=CONFIG)['empty'])
        self.assertEqual(models.state_intervals('static'),
                         [(F(-1, 4), F(1, 4)), (F(3, 4), F(5, 4))])
        self.assertTrue(models.update(0, 3, config=CONFIG)['empty'])

    def test_outlier_empty_set_feeds_s2_and_stays_empty_until_cut(self):
        models = family()
        self.assertTrue(models.update(0, 20, config=CONFIG)['empty'])
        self.assertTrue(models.update(0, 0, config=CONFIG)['empty'])
        selected = models.admission_models({})
        result = admit('stay', models=selected, belief_by_model={}, continuations=[],
            horizon=1, viable=lambda x: True, epsilon=0, include_now=True, budget=10)
        self.assertEqual(result['status'], 'inconsistent-model-set')
        before = deepcopy(models.snapshot_state()['events'])
        self.assertEqual(models.cut_regime('operator declared drift'), 1)
        self.assertEqual(models.members, ['static'])
        self.assertEqual(models.snapshot_state()['events'][:len(before)], before)
        self.assertFalse(models.update(0, 1, config=CONFIG)['empty'])

    def test_versioned_s2_registry_and_no_invented_probability(self):
        models = family()
        kernel = dict(id='static', version='1', step=lambda x, a: {x: 1},
                      observe=lambda x: {'same': 1})
        self.assertEqual(models.admission_models({'static': kernel}), [kernel])
        with self.assertRaises(ValueError):
            models.admission_models({'static': dict(kernel, version='2')})
        self.assertNotIn('probability', json.dumps(models.snapshot_state()))
        self.assertNotIn('prior', json.dumps(models.snapshot_state()))

    def test_json_roundtrip_and_replay_rejects_forged_or_wrong_setup(self):
        models = family(process=F(1, 3), measurement=F(1, 7))
        models.update(1, F(1, 10), config=CONFIG)
        models.cut_regime('new version')
        models.update(2, 1, config=CONFIG)
        saved = json.loads(json.dumps(models.snapshot_state()))
        restored = family(process=F(1, 3), measurement=F(1, 7))
        restored.restore_state(saved)
        self.assertEqual(restored.snapshot_state(), saved)
        for key in ('reachable', 'regime', 'events', 'setup'):
            damaged = deepcopy(saved)
            if key == 'reachable':
                damaged[key]['static'] = []
            elif key == 'regime':
                damaged[key] += 1
            elif key == 'events':
                damaged[key][0]['regime'] = 5
            else:
                damaged[key]['process'] = {'rational': [99, 1]}
            with self.subTest(key=key), self.assertRaises(ValueError):
                restored.restore_state(damaged)
            self.assertEqual(restored.snapshot_state(), saved)
        with self.assertRaises(ValueError):
            family().restore_state(saved)

    def test_bad_update_is_atomic_and_not_model_inconsistency(self):
        models = family()
        saved = models.snapshot_state()
        for config, y in (({'id': 'sensor', 'version': '2'}, 0), (None, 0),
                          (CONFIG, float('nan')), (CONFIG, True)):
            with self.subTest(config=config, y=y), self.assertRaises(ValueError):
                models.update(0, y, config=config)
            self.assertEqual(models.snapshot_state(), saved)

    def test_invalid_setup(self):
        for bound in (-1, True, float('inf')):
            with self.assertRaises(ValueError):
                family(process=bound)
        with self.assertRaises(ValueError):
            family(initial={'static': [(1, 0)]})
        with self.assertRaises(ValueError):
            family([candidate(), candidate()])

    def test_restore_cannot_coerce_booleans_into_rational_or_regime_integers(self):
        models = family()
        models.cut_regime('test')
        saved = models.snapshot_state()
        for field in ('regime', 'rational'):
            damaged = deepcopy(saved)
            if field == 'regime':
                damaged['regime'] = True
            else:
                damaged['reachable']['static'][1][0]['rational'][0] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                models.restore_state(damaged)
            self.assertEqual(models.snapshot_state(), saved)

    @settings(max_examples=100, deadline=None)
    @given(st.lists(st.tuples(st.integers(-2, 2), st.integers(-5, 5)),
                    min_size=1, max_size=6))
    def test_zero_noise_matches_independent_full_trajectory_enumeration(self, evidence):
        candidates = [candidate('static'), candidate('flip', a=-1, c=1),
                      candidate('input', a=1, b=1)]
        models = family(candidates)
        for end, (u, y) in enumerate(evidence, 1):
            result = models.update(u, y, config=CONFIG)
            expected = []
            for m in candidates:
                d = m['dynamics']
                for initial in (0, 1):
                    trajectory, state = [], initial
                    for control, _ in evidence[:end]:
                        state = d['a'] * state + d['b'] * control + d['c']
                        trajectory.append(state)
                    if trajectory == [obs for _, obs in evidence[:end]]:
                        expected.append(m['id'])
                        break
            self.assertEqual(result['members'], sorted(expected))
            clone = family(candidates)
            clone.restore_state(json.loads(json.dumps(models.snapshot_state())))
            self.assertEqual(clone.snapshot_state(), models.snapshot_state())


if __name__ == '__main__':
    unittest.main()
