"""Doc 127 S2 acceptance cases and an independent full-path oracle."""
import itertools
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

from hypothesis import given, settings, strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from brainos.cognition.viability import admit, path_survival


def model(mid='m', step=None, observe=None):
    return dict(id=mid, version='1', step=step or (lambda x, a: {x: 1}),
                observe=observe or (lambda x: {'same': 1}))


def continuation(cid='stay', policy=None):
    return dict(id=cid, version='1', policy=policy or (lambda history: 'stay'))


def check(models=None, continuations=None, **changes):
    models = [model()] if models is None else models
    kw = dict(models=models, belief_by_model={m['id']: {'safe': 1} for m in models},
              continuations=[continuation()] if continuations is None else continuations,
              horizon=2, viable=lambda x: x != 'bad', epsilon=0,
              include_now=True, budget=10000)
    kw.update(changes)
    return admit('stay', **kw)


class ViabilityTest(unittest.TestCase):
    def test_doc120_joint_history_not_marginal_product(self):
        transitions = {'start': {'s1': .8, 'b1': .1, 's2': .1},
                       's1': {'s3': 1}, 'b1': {'s3': 1}, 's2': {'b2': 1}}
        m = model(step=lambda x, a: transitions[x])
        safe = lambda x: not x.startswith('b')
        self.assertAlmostEqual(path_survival(m, continuation(), belief={'start': 1},
            horizon=2, viable=safe, include_now=True), .8)
        result = check([m], belief_by_model={'m': {'start': 1}}, viable=safe, epsilon=.195)
        self.assertEqual(result['status'], 'no-certified-continuation')
        self.assertEqual(result['worst_case'], .8)
        self.assertGreater(.9 * .9, .805)

    def test_common_policy_quantifier_order(self):
        def plant(preferred):
            return lambda x, a: ({'choice': 1} if x == 'safe' else
                                 {'safe': 1} if a in (preferred, 'common') else {'bad': 1})
        models = [model('left', plant('L')), model('right', plant('R'))]
        def witness(action):
            return continuation(action, lambda h: 'stay' if not h else action)
        choices = [witness('L'), witness('R')]
        result = check(models, choices)
        self.assertEqual(result['status'], 'no-certified-continuation')
        self.assertEqual([r['per_model'] for r in result['evaluations']],
                         [{'left': 1., 'right': 0.}, {'left': 0., 'right': 1.}])
        result = check(models, choices + [witness('common')])
        self.assertTrue(result['admitted'])
        self.assertEqual(result['witness'], {'id': 'common', 'version': '1'})

    def test_model_mixture_does_not_admit(self):
        models = [model('likely'), model('rare', lambda x, a: {'bad': 1})]
        result = check(models, epsilon=.1, model_weights={'likely': .99, 'rare': .01})
        self.assertEqual(result['worst_case'], 0)
        self.assertEqual(result['mixture'], .99)
        self.assertFalse(result['admitted'])
        self.assertIsNone(check()['mixture'])  # Never invent a posterior.

    def test_empty_is_inconsistent_not_safe(self):
        result = check([])
        self.assertEqual(result['status'], 'inconsistent-model-set')
        self.assertFalse(result['admitted'])
        self.assertIsNone(result['worst_case'])

    def test_no_witness_is_not_proof_of_unsafety(self):
        self.assertEqual(check(continuations=[])['status'], 'no-certified-continuation')

    def test_budget_exhaustion_has_no_partial_certificate(self):
        full = check()
        self.assertTrue(full['admitted'])
        for budget in (0, 1, full['explored'] - 1):
            result = check(budget=budget)
            self.assertEqual(result['status'], 'search-exhausted')
            self.assertFalse(result['admitted'])
            self.assertLessEqual(result['explored'], budget)
        self.assertTrue(check(budget=full['explored'])['admitted'])

    def test_first_action_is_actually_checked(self):
        wrong = continuation(policy=lambda h: 'different')
        result = check(continuations=[wrong])
        self.assertFalse(result['admitted'])
        self.assertEqual(result['evaluations'][0]['status'], 'different-first-action')

    def test_include_now_and_zero_horizon(self):
        m = model(step=lambda x, a: {'safe': 1})
        for now, expected in ((True, 0), (False, 1)):
            value = path_survival(m, continuation(), belief={'bad': 1}, horizon=1,
                                  viable=lambda x: x != 'bad', include_now=now)
            self.assertEqual(value, expected)
        def never(h):
            raise AssertionError('no action at zero horizon')
        for now, expected in ((True, 0), (False, 1)):
            self.assertEqual(path_survival(m, continuation(policy=never), belief={'bad': 1},
                horizon=0, viable=lambda x: x != 'bad', include_now=now), expected)
        self.assertEqual(check(horizon=0)['status'], 'invalid-input')

    def test_terminal_observation_not_requested(self):
        def never(x):
            raise AssertionError('terminal observation not needed')
        self.assertTrue(check([model(observe=never)], horizon=1)['admitted'])

    def test_history_only_and_observation_contingent_decision(self):
        def step(x, a):
            if x == 'safe':
                return {'left': .5, 'right': .5}
            return {'safe': 1} if a == x else {'bad': 1}
        m = model(step=step, observe=lambda x: {x: 1})
        seen = []
        def policy(history):
            seen.append(history)
            return 'stay' if not history else history[-1][1]
        result = check([m], [continuation(policy=policy)])
        self.assertTrue(result['admitted'])
        self.assertEqual(set(seen), {(), (('stay', 'left'),), (('stay', 'right'),)})
        # The same plant with indistinguishable observations cannot use latent identity.
        blind = model(step=step)
        self.assertFalse(check([blind], [continuation(policy=policy)])['admitted'])
        def latent_reader(history):
            return history['state']
        self.assertFalse(check(continuations=[continuation(policy=latent_reader)])['admitted'])

    def test_same_observable_history_has_one_action_across_models(self):
        calls = []
        def policy(h):
            calls.append(h)
            return 'stay'
        result = check([model('a'), model('b')], [continuation(policy=policy)])
        self.assertTrue(result['admitted'])
        self.assertEqual(calls.count(()), 1)
        self.assertEqual(calls.count((('stay', 'same'),)), 1)

    def test_tiny_failure_cannot_round_into_certificate(self):
        tiny = F(1, 10**30)
        m = model(step=lambda x, a: {'safe': 1 - tiny, 'bad': tiny})
        result = check([m], horizon=1)
        self.assertEqual(result['worst_case'], 1.)  # Rounded diagnostic only.
        self.assertFalse(result['admitted'])  # Exact rational comparison.
        self.assertTrue(check([m], horizon=1, epsilon=tiny)['admitted'])

    def test_invalid_inputs_and_broken_callbacks_never_certify(self):
        cases = [dict(epsilon=x) for x in (-1, 1.1, True, '0', float('nan'))]
        cases += [dict(budget=x) for x in (None, -1, 1.2, True)]
        cases += [dict(horizon=x) for x in (-1, 1.2, True)]
        cases += [dict(include_now=1), dict(viable=lambda x: 1),
                  dict(belief_by_model={}), dict(model_weights={'wrong': 1}),
                  dict(model_weights={'m': .5}), dict(models=[model(), model()]),
                  dict(continuations=[continuation(), continuation()])]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                result = check(**kwargs)
                self.assertEqual(result['status'], 'invalid-input')
                self.assertFalse(result['admitted'])
        for row in ({}, {'safe': .9}, {'safe': -1}, {'safe': True}, {'safe': float('inf')}):
            self.assertFalse(check([model(step=lambda x, a, row=row: row)])['admitted'])
        def broken(x, a):
            raise RuntimeError('broken kernel')
        self.assertEqual(check([model(step=broken)])['status'], 'evaluation-failed')

    @settings(max_examples=100, deadline=None)
    @given(st.lists(st.integers(0, 10), min_size=18, max_size=18),
           st.integers(1, 4), st.booleans())
    def test_full_cartesian_path_oracle_and_horizon_monotonicity(self, weights, horizon, now):
        # Two actions, three states (two safe), exact rational kernels. Oracle enumerates
        # complete state sequences, including unsafe prefixes, independently
        # of the implementation's early pruning and explicit branch stack.
        rows = {}
        for a in range(2):
            for state in range(3):
                i = 9 * a + 3 * state
                row = weights[i:i + 3]
                if not sum(row):
                    row[0] = 1
                rows[state, a] = {j: F(w, sum(row)) for j, w in enumerate(row)}
        m = model(step=lambda x, a: rows[x, a], observe=lambda x: {x: 1})
        policy = lambda h: 0 if not h else h[-1][1] % 2
        c = continuation(policy=policy)
        belief = {0: F(1, 2), 1: F(1, 4), 2: F(1, 4)}
        oracle = F(0)
        for states in itertools.product(range(3), repeat=horizon + 1):
            mass = belief[states[0]]
            for t in range(horizon):
                a = 0 if t == 0 else states[t] % 2
                mass *= rows[states[t], a][states[t + 1]]
            if all(x != 2 for x in states[0 if now else 1:]):
                oracle += mass
        actual = path_survival(m, c, belief=belief, horizon=horizon,
                               viable=lambda x: x != 2, include_now=now)
        self.assertAlmostEqual(actual, float(oracle), places=14)
        longer = path_survival(m, c, belief=belief, horizon=horizon + 1,
                               viable=lambda x: x != 2, include_now=now)
        self.assertLessEqual(longer, actual)
        result = admit(0, models=[m], belief_by_model={'m': belief}, continuations=[c],
                       horizon=horizon, viable=lambda x: x != 2, epsilon=F(1, 5),
                       include_now=now, budget=100000)
        self.assertEqual(result['admitted'], oracle >= F(4, 5))


if __name__ == '__main__':
    unittest.main()
