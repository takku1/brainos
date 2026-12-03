"""Finite inquiry oracles and domain-level properties, doc 127 S1."""
import itertools
import sys
import unittest
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from brainos.cognition.inquiry import as_proposal_valuation, finite_probe_value
from brainos.kernel.contracts import Refused
from brainos.kernel.proposals import Proposal
from brainos.ecology.valuation import proposal_net


def problem(sensor=None, utility=None, **kw):
    return finite_probe_value({'h0': .5, 'h1': .5},
        sensor or {'h0': {'y0': 1., 'y1': 0.}, 'h1': {'y0': 0., 'y1': 1.}},
        utility or {'a0': {'h0': 1., 'h1': 0.}, 'a1': {'h0': 0., 'h1': 1.}},
        **dict(dict(cost=.1, unit='return', pure_observation=True), **kw))


@st.composite
def finite_problems(draw):
    n = draw(st.integers(1, 3))
    m = draw(st.integers(1, 3))
    a = draw(st.integers(1, 3))
    def distribution():
        weights = draw(st.lists(st.integers(0, 20), min_size=m, max_size=m))
        if not sum(weights):
            weights[0] = 1
        return {f'y{i}': x / sum(weights) for i, x in enumerate(weights)}
    weights = draw(st.lists(st.integers(1, 20), min_size=n, max_size=n))
    prior = {f'h{i}': x / sum(weights) for i, x in enumerate(weights)}
    sensor = {h: distribution() for h in prior}
    utilities = {f'a{i}': dict(zip(prior, draw(st.lists(st.integers(-20, 20), min_size=n, max_size=n))))
                 for i in range(a)}
    return prior, sensor, utilities


class InquiryTest(unittest.TestCase):
    def test_doc120_numbers(self):
        useful = problem()
        self.assertEqual(useful['status'], 'known')
        self.assertEqual((useful['information_bits'], useful['evsi'], useful['net']), (1., .5, .4))
        irrelevant = problem(utility={'a': {'h0': 3., 'h1': 3.}})
        self.assertEqual((irrelevant['information_bits'], irrelevant['evsi'], irrelevant['net']),
                         (1., 0., -.1))
        noise = problem(sensor={'h0': {'y': 1.}, 'h1': {'y': 1.}})
        self.assertEqual((noise['information_bits'], noise['evsi']), (0., 0.))

    def test_invalid_and_nonpure_observations_are_unknown(self):
        for kw in ({'pure_observation': False}, {'cost': float('nan')}, {'cost': -1},
                   {'unit': ''}, {'pure_observation': None}):
            value = problem(**kw)
            self.assertNotEqual(value['status'], 'known')
            self.assertIsNone(value['evsi'])
            self.assertIsNone(value['net'])
            self.assertTrue(value['reason'])
        invalid = finite_probe_value({'h': .2}, {'h': {'y': 1}}, {'a': {'h': 1}},
                                     cost=0, unit='return', pure_observation=True)
        self.assertEqual(invalid['status'], 'unknown')
        missing = finite_probe_value({'h': 1}, {'h': {'y': 1}}, {'a': {}},
                                     cost=0, unit='return', pure_observation=True)
        self.assertEqual(missing['status'], 'unknown')

    @settings(max_examples=100, deadline=None)
    @given(finite_problems())
    def test_exhaustive_policy_oracle_and_information_bounds(self, data):
        prior, sensor, utility = data
        value = finite_probe_value(prior, sensor, utility, cost=0, unit='return', pure_observation=True)
        self.assertEqual(value['status'], 'known')
        outcomes, actions = list(next(iter(sensor.values()))), list(utility)
        best = max(sum(prior[h] * sensor[h][y] * utility[policy[j]][h]
                       for h in prior for j, y in enumerate(outcomes))
                   for policy in itertools.product(actions, repeat=len(outcomes)))
        baseline = max(sum(prior[h] * utility[a][h] for h in prior) for a in actions)
        evpi = sum(prior[h] * max(utility[a][h] for a in actions) for h in prior) - baseline
        self.assertAlmostEqual(value['evsi'], best - baseline, places=10)
        self.assertGreaterEqual(value['evsi'], 0)
        self.assertLessEqual(value['evsi'], evpi + 1e-10)
        if value['information_bits'] < 1e-12:
            self.assertAlmostEqual(value['evsi'], 0, places=10)
        # Relabeling is an independent semantic-preservation transformation.
        names = {h: 'renamed-' + h for h in prior}
        renamed = finite_probe_value({names[h]: p for h, p in reversed(list(prior.items()))},
            {names[h]: row for h, row in sensor.items()},
            {'renamed-' + a: {names[h]: u for h, u in row.items()} for a, row in utility.items()},
            cost=0, unit='return', pure_observation=True)
        self.assertAlmostEqual(value['evsi'], renamed['evsi'], places=10)
        self.assertAlmostEqual(value['information_bits'], renamed['information_bits'], places=10)

    def test_proposal_deducts_cost_exactly_once_and_preserves_unknown(self):
        for value in (problem(), problem(pure_observation=False)):
            block = as_proposal_valuation(value, horizon=1, risk=0, rates={'units': .1})
            p = Proposal(schema=2, id='q', objective='learn', candidate='inquire', principal='op',
                purpose='purpose', activity='activity', operation='inquire', context_epoch=0,
                versions={}, evidence=[], reference={'id': 'continue', 'version': '1'},
                resources={'units': 1}, future_resources={'units': 0}, valuation=block,
                trial={'limit': 1, 'stop': 'cap', 'evaluate': 'independent', 'promote': 'qualified'},
                recovery_owner='runtime', conflict='activity')
            net = proposal_net(p, principal='op', epoch=0, versions={}, reference=p['reference'],
                               horizon=1, unit='return', rates={'units': .1})
            self.assertEqual(net, .4 if value['status'] == 'known' else None)
        with self.assertRaises(Refused):
            as_proposal_valuation(problem(), horizon=0, risk=0, rates={'units': .1})


if __name__ == '__main__':
    unittest.main()
