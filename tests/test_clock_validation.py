"""Invalid native clocks must fail before entering a scheduler loop."""
import copy
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused


class ClockValidationTest(unittest.TestCase):
    @settings(max_examples=40, deadline=None, derandomize=True)
    @given(period=st.one_of(st.floats(max_value=0, allow_infinity=True),
                            st.sampled_from([float('nan'), float('inf'), True, False])))
    def test_invalid_native_periods_are_rejected(self, period):
        with self.assertRaises(Refused):
            Cell('a', period)

    def test_invalid_checkpoint_clock_cannot_partially_restore(self):
        cell = Cell('a', 1, state={'kept': 1})
        before = cell.checkpoint()
        bad = copy.deepcopy(before)
        bad['period'] = 0
        bad['state'] = {'kept': -1}
        with self.assertRaises(Refused):
            cell.restore(bad)
        self.assertEqual(cell.checkpoint(), before)

    def test_failed_emission_does_not_commit_a_tick(self):
        def step(state, params, messages):
            state['count'] = 1
            def outputs():
                raise RuntimeError('injected emission failure')
                yield None
            return state, outputs()
        cell = Cell('a', 1, step, state={'count': 0})
        with self.assertRaises(RuntimeError):
            cell.run(1)
        self.assertEqual(cell.state, {'count': 0})
        self.assertEqual(cell.ticks, 0)
