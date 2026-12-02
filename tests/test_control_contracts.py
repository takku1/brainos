"""Declared clocks, evidence identity and continuation equivalence."""
import json
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from brainos.cognition.control import CycleGate, EvidenceTrial
from brainos.ecology.admission import admit_fairly


class ControlContractTest(unittest.TestCase):
    def test_missing_or_dormant_participant_invalidates_immediately(self):
        t = EvidenceTrial(['a', 'b'], started=0, deadline=1000)
        self.assertEqual(t.advance(cycle=1, live=['a']), 'invalidated')
        self.assertEqual(t.reason, 'participant-unavailable')

    def test_same_evidence_cannot_be_counted_by_polling_or_time_passing(self):
        t = EvidenceTrial(['a', 'b'], started=0, required=2)
        for cycle in range(100):
            t.advance(cycle=cycle, live=['a', 'b'], evidence={'a': 1, 'b': 2},
                      evidence_id='same-probe')
        self.assertEqual(t.status, 'pending')
        self.assertEqual({p: len(v) for p, v in t.samples.items()}, {'a': 1, 'b': 1})

    def test_changed_assumptions_invalidate_before_accepting_evidence(self):
        t = EvidenceTrial(['a'], started=0, required=1, versions={'context': 1})
        self.assertEqual(t.advance(cycle=1, live=['a'], evidence={'a': 0.1},
                                  evidence_id=1, versions={'context': 2}), 'invalidated')
        self.assertEqual(t.samples['a'], [])

    def test_only_explicit_experiment_deadline_expires_a_valid_wait(self):
        t = EvidenceTrial(['a'], started=0, required=1, deadline=4)
        self.assertEqual(t.advance(cycle=4, live=['a']), 'pending')
        self.assertEqual(t.advance(cycle=5, live=['a']), 'cancelled')
        self.assertEqual(t.reason, 'evidence-window-expired')

    @settings(max_examples=50, deadline=None, derandomize=True)
    @given(cut=st.integers(0, 8))
    def test_trial_checkpoint_equivalence_at_each_evidence_boundary(self, cut):
        direct = EvidenceTrial(['a', 'b'], started=0, required=7, deadline=20)
        restored = EvidenceTrial(['a', 'b'], started=0, required=7, deadline=20)
        for cycle in range(10):
            if cycle == cut:
                restored = EvidenceTrial.restore(json.loads(json.dumps(restored.snapshot())))
            kwargs = {'cycle': cycle, 'live': ['a', 'b'],
                      'evidence': {'a': cycle/10, 'b': 1-cycle/10}, 'evidence_id': cycle}
            self.assertEqual(direct.advance(**kwargs), restored.advance(**kwargs))
            self.assertEqual(direct.snapshot(), restored.snapshot())

    def test_cycle_gate_is_monotonic_and_restarts_from_saved_cycle(self):
        gate = CycleGate()
        self.assertTrue(gate.claim(3))
        self.assertFalse(gate.claim(3))
        restored = CycleGate(gate.last_cycle)
        self.assertFalse(restored.claim(2))
        self.assertTrue(restored.claim(4))

    def test_fair_admission_is_bounded_and_keeps_preferred_work(self):
        self.assertEqual(admit_fairly(['a', 'a'], ['a', 'b', 'c'], cycle=20,
                                     last_served={'a': 0, 'b': 0, 'c': 1}), ['a', 'b'])
        self.assertEqual(admit_fairly(['a'], ['b'], cycle=2,
                                     last_served={'b': 0}), ['a'])
