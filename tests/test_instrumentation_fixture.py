"""Fixture oracles and cost matching, without using preregistered seeds."""
import json
from pathlib import Path
import random
import tempfile
import unittest

from demo.instrumentation_fixture import (PROTOCOL, World, definitions, likelihood,
    map_decision, paired_interval, plan, probe_value, run_arm)


class InstrumentationFixtureTest(unittest.TestCase):
    def setUp(self):
        self.protocol=json.loads(PROTOCOL.read_text())

    def test_independent_repeated_query_analytical_oracle(self):
        for accuracy in (0.55,0.75,0.9):
            row=likelihood(accuracy,3)
            for distribution in row.values():
                self.assertAlmostEqual(sum(distribution.values()),1)
            majority=3*accuracy**2-2*accuracy**3
            self.assertAlmostEqual(probe_value(accuracy,1,0,self.protocol)['evsi'],accuracy-0.5)
            self.assertAlmostEqual(probe_value(accuracy,3,0,self.protocol)['evsi'],majority-0.5)
            self.assertEqual(map_decision([0,1,1],accuracy),1)
            self.assertEqual(map_decision([1,0,0],accuracy),0)
        self.assertEqual(map_decision([0,1],0.9),0)

    def test_generated_closed_paths_match_actual_operation_costs(self):
        configurations=definitions(self.protocol,'complementary')
        for seed in range(100):
            rng=random.Random(seed)
            contexts=[rng.randrange(2) for _ in range(40)]
            for fixed in (None,'audit-a','audit-b'):
                with self.subTest(seed=seed,fixed=fixed):
                    result=plan(contexts,configurations,self.protocol,fixed)
                    active='audit-a'
                    transitions=0
                    for config in result['configurations']+['audit-a']:
                        transitions+=int(config!=active)
                        active=config
                    self.assertEqual(transitions%2,0)
                    # Independent tally from the operation list, not planned_cost.
                    total=(2*(1+transitions)+sum(result['counts'])*2+40+40*2+
                           40*(4 if fixed is None else 2))
                    self.assertEqual(total,442)
                    if fixed is None:
                        self.assertEqual(result['configurations'],
                            ['audit-a' if context==0 else 'audit-b' for context in contexts])
                    else:
                        self.assertEqual(set(result['configurations']),{fixed})

    def test_complete_world_uses_actual_balanced_ledger_and_restores_configuration(self):
        with tempfile.TemporaryDirectory(prefix='instrumentation-fixture-test-') as directory:
            world=World(0,self.protocol)
            for fixed in (None,'audit-a','audit-b'):
                result=run_arm(world,self.protocol,directory,fixed=fixed,trace=True)
                self.assertEqual(result['spent'],442)
                self.assertTrue(result['balanced'])
                self.assertEqual(len(result['traces']),40)
                self.assertEqual(sum(row['correct'] for row in result['traces']),result['correct'])
                self.assertEqual(sum(row['observation_count'] for row in result['traces']),result['queries'])
            self.assertEqual(world.contexts,World(0,self.protocol).contexts)

    def test_planner_has_no_hidden_state_interface_and_null_preserves_current_configuration(self):
        world=World(1,self.protocol,'null')
        result=plan(world.contexts,definitions(self.protocol,'null'),self.protocol)
        self.assertEqual(set(result['configurations']),{'audit-a'})
        # Planning takes context/known likelihoods only. Changing hidden truth
        # cannot change a plan; no learner callback receives the World object.
        world._truth=[1-x for x in world._truth]
        self.assertEqual(result,plan(world.contexts,definitions(self.protocol,'null'),self.protocol))

    def test_bootstrap_uses_world_differences_not_observation_pseudoreplication(self):
        self.assertEqual(paired_interval([0.1]*5,draws=100,seed=1),[0.1,0.1])
        low,high=paired_interval([-1,1],draws=100,seed=1)
        self.assertLess(low,0)
        self.assertGreater(high,0)


if __name__=='__main__':
    unittest.main()
