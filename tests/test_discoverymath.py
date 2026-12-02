"""Standalone AEOD engineering checks, not an open-world discovery claim.

Run: python tests/test_discoverymath.py --out results/discoverymath.json
Also collected by unittest discovery. Only synthetic observations/temp stores.
"""
import argparse
import itertools
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]

from brainos.app.runtime import Runtime
from brainos.capabilities.primitives import Primitive, PrimitiveExecutor
from brainos.kernel.contracts import Refused
from cognitive_slice import run

REPORT = {'scope': 'AEOD bounded mathematical and substrate engineering checks',
          'observations': {}}


def entropy(weights):
    return -sum(p * math.log2(p) for p in weights if p)


def inquiry_value(prior, likelihood, utilities):
    """Exact finite-model IG (bits) and EVSI (utility); no cost mixed in."""
    if not math.isclose(sum(prior), 1) or any(p < 0 for p in prior):
        raise ValueError('normalized prior required')
    if len(likelihood) != len(prior) or any(
            not math.isclose(sum(row), 1) or any(p < 0 for p in row)
            for row in likelihood):
        raise ValueError('normalized likelihood rows required')
    if not likelihood or len({len(row) for row in likelihood}) != 1:
        raise ValueError('common observation support required')
    if not utilities or any(len(row) != len(prior) for row in utilities):
        raise ValueError('action utility per latent state required')
    baseline = max(sum(p * u for p, u in zip(prior, action)) for action in utilities)
    posterior_entropy = informed_value = 0.0
    for y in range(len(likelihood[0])):
        joint = [p * row[y] for p, row in zip(prior, likelihood)]
        mass = sum(joint)
        if not mass:
            continue
        posterior = [p / mass for p in joint]
        posterior_entropy += mass * entropy(posterior)
        informed_value += mass * max(sum(p * u for p, u in zip(posterior, action))
                                     for action in utilities)
    return entropy(prior) - posterior_entropy, informed_value - baseline


def split_value(rate, saving, maintenance, transition, horizon, discount):
    if min(rate, maintenance, transition, horizon, discount) < 0:
        raise ValueError('nonnegative rate/cost/horizon/discount required')
    annuity = horizon if discount == 0 else -math.expm1(-discount * horizon) / discount
    return (rate * saving - maintenance) * annuity - transition


class DiscoveryMathTest(unittest.TestCase):
    def test_information_can_be_precise_but_operationally_useless(self):
        informative = [[1, 0], [0, 1]]
        ig, evsi = inquiry_value([.5, .5], informative, [[3, 3], [1, 1]])
        self.assertAlmostEqual(ig, 1)
        self.assertAlmostEqual(evsi, 0)
        useful_ig, useful = inquiry_value([.5, .5], informative, [[1, 0], [0, 1]])
        self.assertAlmostEqual(useful, .5)
        # Bits and utility are not interchangeable; cost makes useless
        # research negative without adding the same benefit twice.
        REPORT['observations']['research'] = dict(
            irrelevant_ig_bits=ig, irrelevant_evsi=evsi,
            relevant_ig_bits=useful_ig, relevant_evsi=useful,
            relevant_net_at_cost_point_1=useful - .1)

    def test_noisy_sensor_has_zero_expected_information(self):
        ig, evsi = inquiry_value([.5, .5], [[.5, .5], [.5, .5]], [[1, 0], [0, 1]])
        self.assertAlmostEqual(ig, 0)
        self.assertAlmostEqual(evsi, 0)
        # Unexpected individual readings do not imply reducible uncertainty.
        with self.assertRaises(ValueError):
            inquiry_value([.5, .5], [[.8, .8], [.5, .5]], [[1, 0]])

    def test_evsi_matches_exhaustive_observation_contingent_policies(self):
        prior, sensor = [.7, .3], [[.8, .2], [.1, .9]]
        actions = [[2, -4], [0, 1]]
        _, evsi = inquiry_value(prior, sensor, actions)
        policies = itertools.product(range(2), repeat=2)
        best = max(sum(prior[s] * sensor[s][y] * actions[policy[y]][s]
                       for s in range(2) for y in range(2)) for policy in policies)
        baseline = max(sum(prior[s] * action[s] for s in range(2)) for action in actions)
        self.assertAlmostEqual(evsi, best - baseline)

    def test_trajectory_viability_is_not_product_of_marginals(self):
        # Each future state is safe with probability .9, but failures
        # occur on disjoint paths. Exact joint survival is .8, not .81.
        paths = [(.8, (True, True)), (.1, (False, True)), (.1, (True, False))]
        survival = sum(p for p, path in paths if all(path))
        marginals = [sum(p for p, path in paths if path[t]) for t in range(2)]
        naive = math.prod(marginals)
        self.assertAlmostEqual(survival, .8)
        self.assertAlmostEqual(naive, .81)
        # At a .805 threshold the incorrect approximation admits the action.
        self.assertFalse(survival >= .805)
        self.assertTrue(naive >= .805)
        REPORT['observations']['viability'] = dict(exact_survival=survival,
                                                  marginal_product=naive,
                                                  decision_threshold=.805)

    def test_specialization_break_even_and_zero_discount_limit(self):
        value = split_value(4, 5, 8, 40, 30, .03)
        horizon = -math.log1p(-40 * .03 / 12) / .03
        self.assertAlmostEqual(value, 197.37213610376033)
        self.assertAlmostEqual(split_value(4, 5, 8, 40, horizon, .03), 0)
        self.assertAlmostEqual(split_value(4, 5, 8, 40, 30, 0), 320)
        self.assertLess(split_value(1, 5, 8, 40, 30, .03), 0)
        REPORT['observations']['specialization'] = dict(
            net_value=value, break_even_horizon=horizon,
            zero_discount_value=320, low_demand_split='reject')

    def test_evidence_dependence_does_not_create_eight_witnesses(self):
        # Equal-variance average estimator: variance = sigma^2 / n_eff.
        n, rho = 8, .5
        variance = sum(1 if i == j else rho for i in range(n) for j in range(n)) / n**2
        effective = n / (1 + (n - 1) * rho)
        self.assertAlmostEqual(1 / variance, effective)
        self.assertEqual(n / (1 + (n - 1)), 1)
        REPORT['observations']['dependence'] = dict(sources=n, correlation=rho,
                                                   effective_estimates=effective,
                                                   assumption='equal variances/equicorrelation')

    def test_real_ledger_pays_failed_attempt_and_blocks_unauthorized_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            rt = Runtime(str(Path(tmp) / 'aeod.db'), capacity={'units': 10})
            calls = []
            def observe(args):
                calls.append(args)
                return {'observed': args['value']}
            def failed(args):
                raise RuntimeError('attempted sensor failed')
            try:
                port = PrimitiveExecutor(rt, {
                    'observe': Primitive(observe, 3), 'failed': Primitive(failed, 2)},
                    target='engineering-world')
                receipt = port.perform('observe', value='opaque-symbol')
                self.assertEqual(receipt['observation']['observed'], 'opaque-symbol')
                with self.assertRaises(RuntimeError):
                    port.perform('failed')
                with self.assertRaises(Refused):
                    port.perform('invent-new-authority')
                ledger = rt.store.get('budget', rt.budget_id)
                audit = rt.budgets.audit(rt.budget_id)
                self.assertEqual(ledger['spent']['units'], 5)
                self.assertEqual(ledger['available']['units'], 5)
                self.assertEqual(audit['detail']['units']['held'], 0)
                self.assertTrue(audit['balanced'])
                self.assertEqual(len(calls), 1)
                REPORT['observations']['ledger'] = dict(spent=5, available=5,
                                                        held=0, balanced=True)
            finally:
                rt.close()

    def test_existing_concept_to_competence_slice_against_controls(self):
        rows = []
        for seed in (17201, 17202, 17203):
            concept, raw, coarse = [run(seed, arm) for arm in ('concept', 'raw', 'coarse')]
            self.assertGreater(concept['after'], concept['before'])
            self.assertGreater(concept['after'], coarse['after'])
            self.assertEqual(concept['after'], raw['after'])
            self.assertEqual(concept['spent'], raw['spent'])
            self.assertEqual(concept['spent'], coarse['spent'])
            rows.append(dict(seed=seed, before=concept['before'],
                             concept=concept['after'], raw=raw['after'],
                             coarse=coarse['after'], spent_per_arm=concept['spent'],
                             concepts=concept['concepts']))
        null = run(17201, 'concept', null=True)
        self.assertEqual(null['concepts'], 1)
        self.assertEqual(null['before'], null['after'])
        REPORT['observations']['competence'] = dict(
            paired_runs=rows, null_concepts=null['concepts'],
            verdict='useful versus coarse; no advantage over equal-cost raw control',
            scope='supplied synthetic probe schedule; no semantic question generation')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(DiscoveryMathTest))
    REPORT['tests'] = dict(ran=result.testsRun, failures=len(result.failures),
                           errors=len(result.errors), passed=result.wasSuccessful())
    payload = json.dumps(REPORT, indent=2, allow_nan=False)
    print(payload)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + '\n', encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
