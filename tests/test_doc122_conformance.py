"""S0 checks for actual accounting, unknown-value and observer contracts."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]
from brainos.app.runtime import Runtime
from brainos.cognition.inquiry import as_proposal_valuation, finite_probe_value
from brainos.cognition.regulation import Regulator
from brainos.ecology import structure
from brainos.ecology.forest_development import ForestDevelopment
from brainos.ecology.nets import TinyNet
from brainos.ecology.valuation import candidate, candidate_net, proposal_net
from brainos.kernel.governance import governed
from brainos.kernel.proposals import Proposal


class Doc122ConformanceTest(unittest.TestCase):
    def runtime(self):
        directory = tempfile.TemporaryDirectory(prefix='doc122-conformance-')
        self.addCleanup(directory.cleanup)
        rt = Runtime(Path(directory.name) / 'runtime.db', capacity={'flops': 10000})
        self.addCleanup(rt.close)
        return rt

    def test_priced_source_sites_declare_attempted_failure_cost(self):
        missing = []
        for path in (ROOT / 'src').rglob('*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name) or node.func.id != 'governed':
                    continue
                kwargs = {kw.arg: kw.value for kw in node.keywords}
                cap = kwargs.get('cap')
                if isinstance(cap, ast.Constant) and cap.value == 0:
                    continue  # Explicitly unpriced import-competence boundary.
                if 'fail_cost' not in kwargs:
                    missing.append(f'{path.relative_to(ROOT)}:{node.lineno}')
        self.assertEqual(missing, [], 'priced sites need fail_cost or a documented pre-work exemption')

    def test_spawn_and_retire_failures_after_work_stay_paid(self):
        for operation in ('spawn', 'retire'):
            with self.subTest(operation=operation):
                rt = self.runtime()
                forest, bid = rt.open_forest(n_nets=2, hidden=3, capacity={'flops': 1000})
                name = 'add_net' if operation == 'spawn' else 'remove_net'
                real = getattr(forest, name)
                def fail_after_work(*args, **kwargs):
                    real(*args, **kwargs)
                    raise RuntimeError('work happened')
                with patch.object(forest, name, fail_after_work):
                    with self.assertRaisesRegex(RuntimeError, 'work happened'):
                        if operation == 'spawn':
                            structure.spawn_cell(rt.store, rt.budgets, rt.authority, rt.principal,
                                bid, forest, TinyNet('child', 4, 3, 5), 'n0', 0, 'test', cost=5)
                        else:
                            structure.retire_cell(rt.store, rt.budgets, rt.authority, rt.principal,
                                                 bid, forest, 'n1', 'test', cost=5)
                self.assertGreater(rt.store.get('budget', bid)['spent']['flops'], 0)
                self.assertTrue(rt.budgets.audit(bid)['balanced'])
                self.assertFalse([h for h in rt.store.find('holding') if h['state'] == 'HELD'])

    def test_funded_carved_retired_and_failed_resources_conserve(self):
        rt = self.runtime()
        rt.budgets.fund(rt.budget_id, rt.principal, {'flops': 10})
        child = rt.budgets.carve(rt.budget_id, rt.principal, {'flops': 30})
        def fail():
            raise RuntimeError('attempt')
        with self.assertRaises(RuntimeError):
            governed(rt.store, rt.budgets, rt.authority, rt.principal, child,
                     kind='effect', target='test', operation='test', cap=10,
                     fail_cost=10, do=fail)
        rt.budgets.retire(child, rt.principal)
        self.assertTrue(rt.budgets.audit(rt.budget_id)['balanced'])
        self.assertEqual(rt.budgets.audit(rt.budget_id)['detail']['flops']['held'], 0)
        self.assertEqual(rt.store.get('budget', child)['spent']['flops'], 10)

    def test_unknown_remains_unknown_through_all_selection_envelopes(self):
        rec = candidate('seek-information', 'purpose', 'gap', 'hypothesis',
                        benefit=None, uncertainty=None, cost_now=1)
        selected, reason = Regulator().select('gap', [rec], available=100)
        self.assertIs(selected, rec)
        self.assertIn('unknown', reason)
        self.assertIsNone(candidate_net(selected))
        value = finite_probe_value({}, {}, {}, cost=1, unit='return', pure_observation=True)
        valuation = as_proposal_valuation(value, horizon=1, risk=0, rates={'flops': 1})
        p = Proposal(schema=2, id='q', objective='gap', candidate='investigate', principal='op',
            purpose='purpose', activity='activity', operation='investigate', context_epoch=0,
            versions={}, evidence=[], reference={'id': 'continue', 'version': '1'},
            resources={'flops': 1}, future_resources={'flops': 0}, valuation=valuation,
            trial={'limit': 1, 'stop': 'cap', 'evaluate': 'independent', 'promote': 'qualified'},
            recovery_owner='runtime', conflict='activity')
        self.assertEqual(p['valuation']['status'], 'unknown')
        self.assertIsNone(p['valuation']['benefit'])
        self.assertIsNone(proposal_net(p, principal='op', epoch=0, versions={},
            reference=p['reference'], horizon=1, unit='return', rates={'flops': 1}))

    def test_development_refuses_before_crossing_reserve_and_promotes_nothing(self):
        rt = self.runtime()
        forest, bid = rt.open_forest(n_nets=3, hidden=6, capacity={'flops': 1000000})
        def data(key, tag, n, window):
            train, probe = forest.seasons.train_block(key, 5000 + window)
            return (train if tag == 'dev-train' else probe)[:n]
        dev = ForestDevelopment(forest, rt, data, max_window_flops=3000, persist=1)
        before = {n.id: n.snapshot() for n in forest.nets}
        result = dev.step(0, {key: ['n0'] for key in forest.seasons.schedule()})
        self.assertLessEqual(result['flops'], 3000)
        self.assertEqual(dev.flops_unfunded, 0)
        self.assertEqual(result['spawned'] + result['retired'] + result['updated'], [])
        self.assertEqual(before, {n.id: n.snapshot() for n in forest.nets})
        self.assertTrue(rt.budgets.audit(bid)['balanced'])

    def test_operator_reads_do_not_change_next_committed_cycle(self):
        import observatory_server as O
        from tests.test_observer_independence import canonical, semantic_state
        with tempfile.TemporaryDirectory(prefix='doc122-observer-') as tmp:
            engines = []
            try:
                for name in ('quiet', 'observed'):
                    root = Path(tmp) / name
                    with patch.multiple(O, WORK=root, DB_PATH=root / 'live.db', CKPT_DIR=root / 'ck'):
                        engine = O.Engine(nets=1, env_name='cyber', edge_mode='none', seed_start=7101)
                    engine.runtime.scheduler.sunlight.rng.seed(123)
                    engines.append(engine)
                quiet, observed = engines
                quiet.advance()
                core = observed.advance()
                for _ in range(3):
                    observed.readouts.present(core)
                    observed.monitor.telemetry.summary()
                    observed.monitor.telemetry.export_jsonl()
                a, b = quiet.advance(), observed.advance()
                self.assertEqual(canonical(a), canonical(b))
                self.assertEqual(semantic_state(quiet), semantic_state(observed))
            finally:
                for engine in engines:
                    engine.store.close()


if __name__ == '__main__':
    unittest.main()
