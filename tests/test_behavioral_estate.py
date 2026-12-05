"""S6 behavioural environments: separation, honesty of views, mechanics (doc 144).

Held-out families appear here only through the environment and evaluator,
never through a learner arm.
"""
import ast
import json
import tempfile
import unittest
from pathlib import Path

from brainos.app.runtime import Runtime
from brainos.kernel.contracts import Refused, encode
from demo.behavioral_estate import BehavioralEstate
from demo.behavioral_families import DEVELOPMENT, HELDOUT, heldout_seeds

ROOT = Path(__file__).resolve().parents[1]
# Environment-private interfaces: evaluator truth, private records, rule logic.
PRIVATE_ATTRS = {'oracle', '_state', '_holds', 'evaluation_rows', 'apply', 'read', 'spec'}
PRIVATE_NAMES = {'PRIMITIVES', 'BehavioralEstate', 'behavioral_families', 'DEVELOPMENT', 'HELDOUT'}
PRIVATE_STRINGS = {'bx-state', 'bx-definition'}


def _private(node):
    found = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Attribute) and n.attr in PRIVATE_ATTRS:
            found.add(n.attr)
        elif isinstance(n, ast.Name) and n.id in PRIVATE_NAMES:
            found.add(n.id)
        elif isinstance(n, ast.Constant) and n.value in PRIVATE_STRINGS:
            found.add(n.value)
    return found


class SeparationTest(unittest.TestCase):
    def test_learner_representation_never_touches_environment_internals(self):
        tree = ast.parse((ROOT / 'demo' / 'behavioral_inquiry.py').read_text(encoding='utf-8'))
        self.assertEqual(_private(tree), set())
        imports = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        imports |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertNotIn('demo.behavioral_estate', imports)

    def test_learner_handlers_read_receipts_only(self):
        tree = ast.parse((ROOT / 'demo' / 'behavioral_development.py').read_text(encoding='utf-8'))
        handler = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                       and n.name == 'BehavioralOperation')
        self.assertEqual(_private(handler), set())
        init = next(n for n in handler.body if isinstance(n, ast.FunctionDef) and n.name == '__init__')
        self.assertEqual([a.arg for a in init.args.args], ['self', 'runtime', 'estate_id', 'operation'])


class EnvironmentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='bx-')
        self.addCleanup(self.tmp.cleanup)

    def estate(self, spec, seed, name='r.db'):
        rt = Runtime(str(Path(self.tmp.name) / name), capacity={'flops': 10**6})
        self.addCleanup(rt.close)
        return rt, BehavioralEstate(rt, spec, seed)

    def views(self, e):
        defs = e.observation_definitions()
        out = {}
        for view in ('catalog', 'schema', 'docs', 'telemetry', 'registry'):
            try:
                out[view] = e.read(defs[view], None, {})
            except Refused:
                out[view] = None
        return out

    def test_views_never_reveal_rule_family_or_secret(self):
        for spec in DEVELOPMENT + HELDOUT:
            with self.subTest(family=spec['family']):
                rt, e = self.estate(spec, 7, spec['family'] + '.db')
                text = encode(self.views(e))
                secret = str(rt.store.get('bx-state', e.id)['secret'])
                for leak in (spec['family'], secret, '"kind"', 'representation', 'hidden'):
                    self.assertNotIn(leak, text)

    def test_instances_vary_values_not_only_identifiers(self):
        spec = DEVELOPMENT[0]
        _, a = self.estate(spec, 1, 'a.db')
        _, b = self.estate(spec, 2, 'b.db')
        rows = lambda e: [r for ent in e.catalog()['entities'] for r in ent['rows']]
        self.assertNotEqual(rows(a), rows(b))

    def test_same_seed_is_deterministic_across_processes_of_construction(self):
        spec = HELDOUT[0]
        _, a = self.estate(spec, heldout_seeds(spec['family'])[0], 'a.db')
        _, b = self.estate(spec, heldout_seeds(spec['family'])[0], 'b.db')
        self.assertEqual(json.dumps(a.catalog(), sort_keys=True)[60:], json.dumps(b.catalog(), sort_keys=True)[60:])
        self.assertEqual(a.evaluation_rows(), b.evaluation_rows())

    def test_probe_matches_oracle_and_does_not_mutate(self):
        for spec in DEVELOPMENT:
            rt, e = self.estate(spec, 3, spec['family'] + '.db')
            before = e.catalog()
            for row in e.evaluation_rows()[:20]:
                seen = e.read(e.observation_definitions()['probe'], None, {'row': row})
                self.assertEqual(seen['accepted'], e.oracle(row))
            self.assertEqual(e.catalog(), before)

    def test_application_writes_pay_and_change_fires(self):
        spec = next(s for s in DEVELOPMENT if s.get('change'))
        rt, e = self.estate(spec, 4)
        rows = e.evaluation_rows()
        accepted = next(r for r in rows if e.oracle(r))
        rejected = next((r for r in rows if not e.oracle(r)), None)
        out = e.apply('a', accepted)
        self.assertTrue(out['accepted'])
        self.assertIn(accepted, e.catalog()['entities'][1]['rows'])
        if rejected is not None:
            self.assertFalse(e.apply('b', rejected)['accepted'])
        else:
            e.apply('b', accepted)
        state = rt.store.get('bx-state', e.id)
        self.assertEqual(state['rule'], spec['change']['rule'])

    def test_heldout_seed_procedure_is_fixed(self):
        self.assertEqual(heldout_seeds('h-modulo'), heldout_seeds('h-modulo'))
        self.assertNotEqual(heldout_seeds('h-modulo'), heldout_seeds('h-registry'))


class LearnerV2Test(unittest.TestCase):
    """V2 corrective pass: graceful semantic failure, explicit deficiencies,
    declarations accepted only when no rival is left unresolved."""
    PIN = dict(provider='fake', endpoint='none', model='fake', model_digest='0', quantization='none',
               runtime_version='0')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='bx2-')
        self.addCleanup(self.tmp.cleanup)

    def open(self, family, seed, transport=None):
        from demo import behavioral_development as D
        from demo.behavioral_families import by_name
        c = D.open_behavioral(str(Path(self.tmp.name) / (family + '.db')), by_name(family), seed,
                              pin=self.PIN if transport else None, transport=transport)
        self.addCleanup(c['runtime'].close)
        return D, c

    def empty_reply(self, request):
        usage = dict(prompt_tokens=10, output_tokens=5, total_duration_ns=1, load_duration_ns=0,
                     prompt_duration_ns=0, generation_duration_ns=1)
        return dict(identity=self.PIN, complete=True, mode='fresh', usage=usage,
                    content=json.dumps(dict(schema=1, proposals=[])))

    def test_empty_semantic_proposals_leave_an_explicit_deficiency_not_a_crash(self):
        D, c = self.open('h-registry', heldout_seeds('h-registry')[0], self.empty_reply)
        out = D.acquire(c, semantic=True)          # V1 raised here (doc 143)
        self.assertIsNone(out['skill'])
        self.assertGreaterEqual(out['semantic_rounds'], 1)
        deficiency = out['deficiency']
        self.assertEqual(deficiency['kind'], 'unsupported-representation')
        self.assertEqual(deficiency['scope']['estate'], c['estate'].id)
        self.assertTrue(deficiency['evidence']['emptied_by'])
        for receipt in deficiency['evidence']['contradictions']:
            c['runtime'].store.get('instrument-receipt', receipt)   # real receipts only

    def test_a_retained_skill_carries_no_deficiency(self):
        D, c = self.open('d-declared-pair', 1001)
        out = D.acquire(c)
        self.assertEqual(out['status'], 'declared-verified')
        self.assertIsNotNone(out['skill'])
        self.assertIsNone(out['deficiency'])

    def test_misleading_declaration_is_contradicted_by_rival_cover(self):
        D, c = self.open('d-misleading-docs', 1003)
        out = D.acquire(c)
        self.assertNotEqual(out['status'], 'declared-verified')
        self.assertGreater(out['verification'][0], 0)


if __name__ == '__main__':
    unittest.main()
