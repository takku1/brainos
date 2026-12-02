"""Integrated real-SQL observation/research/application/retention checks."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'demo'))
from epistemic_transfer import probe, qualified, run
from brainos.kernel.contracts import Refused

# Unit-test document stub. The separately executed pilot uses downloaded
# official documentation and records its content digest in its report.
DOCUMENT = b'PRAGMA foreign_keys = OFF; PRAGMA foreign_keys = ON;'


class EpistemicTransferTest(unittest.TestCase):
    def test_observed_mismatch_triggers_paid_research_and_transfer(self):
        cold = run(DOCUMENT, 'repeat-research')
        warm = run(DOCUMENT, 'retained-relation')
        cache = run(DOCUMENT, 'workflow-cache')
        for row in (cold, warm, cache):
            self.assertTrue(all(c['qualified'] for c in row['cases']))
            self.assertTrue(row['budget_balanced'])
            self.assertEqual(row['held'], 0)
            self.assertEqual(len(row['questions']), 5)
        # With this tiny stub research is cheap; retention may lose overall.
        # Keep the outcome measured rather than requiring a positive verdict.
        self.assertEqual(warm['total_units'], cache['total_units'])
        self.assertEqual([c['route'] for c in warm['cases'][1:]],
                         ['retained-and-requalified'] * 4)
        self.assertNotEqual(warm['cases'][0]['schema'], warm['cases'][1]['schema'])

    def test_bad_document_cannot_certify_a_workflow(self):
        with self.assertRaisesRegex(Refused, 'no locally qualified'):
            run(b'PRAGMA foreign_keys = OFF;', 'retained-relation')

    def test_retention_savings_include_initial_training_and_retention_cost(self):
        # Larger research input makes rereading expensive in the declared
        # byte-based proxy model; not a claim of universal retention benefit.
        source = DOCUMENT + b' ' * 48000
        cold = run(source, 'repeat-research')
        warm = run(source, 'retained-relation')
        self.assertGreater(warm['cases'][0]['acquisition_units'],
                           cold['cases'][0]['acquisition_units'])
        self.assertLess(warm['total_units'], cold['total_units'])

    def test_qualified_setting_does_not_persist_to_another_connection(self):
        self.assertTrue(qualified(probe(1, 'ON')))
        # Explicit OFF makes this portable even with SQLite builds defaulting ON.
        self.assertFalse(qualified(probe(2, 'OFF')))
        self.assertTrue(qualified(probe(3, 'ON')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
