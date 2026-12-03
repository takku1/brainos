"""Finite consistency is evidence elimination, not probability or adequacy."""
from copy import deepcopy
import unittest

from brainos.cognition.modelset import FiniteModelSet


CONFIG = {'id': 'probe', 'version': '1'}
CANDIDATES = [dict(id=name, version='1', payload={'threshold': value})
              for name, value in (('low', 2), ('high', 5))]


def predict(candidate, query):
    return query['value'] <= candidate['payload']['threshold']


class FiniteModelSetTest(unittest.TestCase):
    def model(self):
        return FiniteModelSet(CANDIDATES, predict=predict, configurations=[CONFIG],
                              max_evidence=8)

    def test_evidence_eliminates_and_empty_does_not_regrow(self):
        models = self.model()
        self.assertEqual(models.predictions({'value': 3}, config=CONFIG), {'low': False, 'high': True})
        outcome = models.update({'value': 3}, True, config=CONFIG, evidence='observation-1')
        self.assertEqual(outcome['removed'], ['low'])
        self.assertEqual(models.members, ['high'])
        models.update({'value': 1}, False, config=CONFIG, evidence='observation-2')
        self.assertEqual(models.members, [])
        models.update({'value': 3}, True, config=CONFIG, evidence='observation-3')
        self.assertEqual(models.members, [])
        self.assertEqual(models.predictions({'value': 2}, config=CONFIG), {})

    def test_evidence_identity_is_idempotent_and_cannot_change(self):
        models = self.model()
        models.update({'value': 3}, True, config=CONFIG, evidence='one')
        saved = models.snapshot_state()
        models.update({'value': 3}, True, config=CONFIG, evidence='one')
        self.assertEqual(saved, models.snapshot_state())
        with self.assertRaises(ValueError):
            models.update({'value': 3}, False, config=CONFIG, evidence='one')
        self.assertEqual(saved, models.snapshot_state())

    def test_replay_checks_every_derived_state_and_setup(self):
        models = self.model()
        models.update({'value': 3}, True, config=CONFIG, evidence='one')
        state = models.snapshot_state()
        other = self.model()
        other.restore_state(state)
        self.assertEqual(other.snapshot_state(), state)
        for key, value in (('members', ['low']), ('schema', True), ('events', [])):
            forged = deepcopy(state)
            forged[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                other.restore_state(forged)
            self.assertEqual(other.snapshot_state(), state)
        forged = deepcopy(state)
        forged['setup']['candidates'][0]['payload']['threshold'] = 99
        with self.assertRaises(ValueError): other.restore_state(forged)

    def test_unmodeled_configuration_cannot_eliminate_a_model(self):
        models = self.model()
        before = models.snapshot_state()
        with self.assertRaises(ValueError):
            models.update({'value': 3}, True, config={'id': 'probe', 'version': '2'}, evidence='one')
        self.assertEqual(models.snapshot_state(), before)

    def test_failed_predictor_and_caller_mutation_are_not_evidence(self):
        calls = []
        def broken(candidate, query):
            calls.append(candidate['id'])
            candidate['payload']['threshold'] = -99
            query['value'] = -99
            if candidate['id'] == 'high': raise RuntimeError('bad prediction')
            return True
        models = FiniteModelSet(CANDIDATES, predict=broken, configurations=[CONFIG])
        saved = models.snapshot_state()
        query = {'value': 3}
        with self.assertRaises(RuntimeError): models.update(query, True, config=CONFIG, evidence='one')
        self.assertEqual(query, {'value': 3})
        self.assertEqual(saved, models.snapshot_state())

    def test_bounded_admission_and_no_implicit_boolean_coercion(self):
        models = FiniteModelSet(CANDIDATES, predict=predict, configurations=[CONFIG], max_evidence=1)
        with self.assertRaises(ValueError):
            models.update({'value': 3}, 1, config=CONFIG, evidence='one')
        models.update({'value': 3}, True, config=CONFIG, evidence='one')
        with self.assertRaises(ValueError):
            models.update({'value': 4}, True, config=CONFIG, evidence='two')
        with self.assertRaises(ValueError):
            FiniteModelSet([CANDIDATES[0], CANDIDATES[0]], predict=predict, configurations=[CONFIG])
        with self.assertRaises(ValueError):
            FiniteModelSet(CANDIDATES, predict=lambda c, q: 1, configurations=[CONFIG]).predictions({}, config=CONFIG)

    def test_candidates_and_snapshot_are_independent_copies(self):
        original = deepcopy(CANDIDATES)
        models = FiniteModelSet(original, predict=predict, configurations=[CONFIG])
        original[0]['payload']['threshold'] = 1000
        copy = models.snapshot_state()
        copy['members'].clear()
        self.assertEqual(models.predictions({'value': 3}, config=CONFIG), {'low': False, 'high': True})

    def test_maximum_admitted_query_depth_remains_replayable(self):
        query=0
        for _ in range(16): query={'x':query}
        def create():
            return FiniteModelSet(CANDIDATES,predict=lambda c,q:True,configurations=[CONFIG])
        models=create()
        models.update(query,True,config=CONFIG,evidence='deep')
        models.update(query,True,config=CONFIG,evidence='deep')
        restored=create()
        restored.restore_state(models.snapshot_state())
        self.assertEqual(restored.snapshot_state(),models.snapshot_state())


if __name__ == '__main__': unittest.main()
