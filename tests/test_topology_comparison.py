"""Matched acquisition envelopes, independent confirmation and live recovery."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from brainos.app.runtime import Runtime
from brainos.ecology.forest_development import ForestDevelopment
from brainos.ecology.nets import TinyNet
from brainos.ecology.seasons import Seasons
from brainos.kernel.contracts import Refused


class ParallelBranchTest(unittest.TestCase):
    def test_identity_independent_gradients_resize_and_recovery(self):
        n = TinyNet('n', 2, 3, 7, mask_l1=0)
        data = [([.2, -.4], .7), ([.8, .1], -.2)]
        before = [n.predict(x) for x, _ in data]
        n.deepen()
        n.blocks[0]['w'][0][1] = .2
        before = [n.predict(x) for x, _ in data]
        n.branch(8)
        self.assertEqual([n.predict(x) for x, _ in data], before)
        self.assertEqual(n.architecture()['internal_branches'], 2)
        self.assertEqual(n.architecture()['widths'], [2, 3, 3, 3, 1])
        gradients = n.loss_gradient(data)
        base, per = 13, 12
        for block_index, block in enumerate(n.blocks):
            for j, row in enumerate(block['w']):
                for k, old in enumerate(row):
                    row[k] = old + 1e-5; plus = n.evaluate(data)['mse']
                    row[k] = old - 1e-5; minus = n.evaluate(data)['mse']
                    row[k] = old
                    self.assertAlmostEqual((plus-minus)/2e-5,
                        gradients[base + block_index*per + j*3+k], places=6)
        n.train(data, 3, .03)
        self.assertNotEqual(n.blocks[1]['w'], n.blocks[2]['w'])
        saved = n.snapshot()
        other = TinyNet('other', 2, 1, 8)
        other.restore(saved)
        self.assertEqual(other.predict(data[0][0]), n.predict(data[0][0]))
        expected = n.growth_params(2)
        n.grow(2, 7)
        self.assertEqual(n.n_params(), expected)
        n.shrink(1)
        n.train(data, 1, .01)
        n.flatten()
        self.assertEqual(len(n.blocks), 1)  # whole parallel stage removed
        self.assertEqual(n.architecture()['internal_branches'], 0)


class MatchedComparisonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(str(Path(self.tmp.name)/'comparison.db'), capacity={'ticks': 100})
        self.forest, self.bid = self.rt.open_forest(n_nets=2, hidden=4,
            capacity={'flops': 2000000}, seed=11, seasons=Seasons())
        self.calls = []
        def data(key, tag, n, window):
            self.calls.append((tag, key))
            return [([.1, .2, -.3, .4], .7 if tag != 'dev-eval' else -.4)] * n
        self.dev = ForestDevelopment(self.forest, self.rt, data, topology=True,
            comparative=True, integrated=True, persist=1, probe_n=4, train_n=4,
            arm_flops=4000, budget_fraction=1., cost_weight=0.)
        self.dev.loop.measure = lambda window: [('saturation', 'n0', {'error': 1.})]
        self.owners = {'task': ['n0']}

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def scripted_score(self, reject=False):
        def score(org, keys, tag, n):
            # Exercise actual admitted inference, then isolate selection/confirmation wiring.
            self.real_score(org, keys, tag, n)
            branched = org.cells.get('n0') and org.cells['n0'].architecture()['internal_branches']
            loss = (2. if reject and tag == 'dev-eval' else 0.) if branched else 1.
            self.dev._last_score_by_key = {key: loss for key in keys}
            return loss
        self.real_score = self.dev._score
        return score

    def test_equal_caps_real_metering_confirmation_and_governed_adoption(self):
        active = self.forest.by_id['n0']
        lineage, version = active.lineage, active.competence_version()
        with patch.object(self.dev, '_score', side_effect=self.scripted_score()):
            report = self.dev.step(1, self.owners)
        self.assertIsNone(report['refused'])
        decision = report['entry']
        self.assertEqual(decision['kept'], ('branch', 'n0'))
        self.assertTrue(decision['comparison']['confirmation']['accepted'])
        arms = decision['opportunities']
        for arm in arms:
            self.assertLessEqual(arm['actual_flops'], arm['ceiling_flops'])
            self.assertEqual(arm['ceiling_flops'], decision['comparison']['ceiling_flops'])
        self.assertTrue(any(a['operation'].startswith('consult:') for a in arms))
        self.assertTrue(any(a['operation'].startswith('delegate:') for a in arms))
        self.assertTrue(any(a['operation']=='split' and a['status']=='unsupported' for a in arms))
        self.assertGreater(report['flops'], 0)
        self.assertEqual(self.dev.flops_charged, report['flops'])
        self.assertTrue({'dev-train', 'dev-select', 'dev-eval'} <= {tag for tag, _ in self.calls})
        self.assertIs(self.forest.by_id['n0'], active)
        self.assertEqual(active.lineage, lineage)
        self.assertNotEqual(active.competence_version(), version)
        self.assertEqual(active.architecture()['internal_branches'], 2)
        import json
        transitions = [json.loads(row[0]) for row in self.rt.store.db.execute(
            "SELECT body FROM events WHERE json_extract(body, '$.kind')='cell-architecture-transition'")]
        self.assertEqual(transitions[-1]['cell'], 'n0')
        self.assertEqual(transitions[-1]['after']['internal_branches'], 2)
        permit = self.rt.store.get('permit', transitions[-1]['permit'])
        self.assertEqual(permit['operation'], 'adapt-cell')
        self.assertTrue(permit['revoked'])
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])

    def test_confirmation_rejects_screening_winner(self):
        before = self.forest.by_id['n0'].snapshot()
        with patch.object(self.dev, '_score', side_effect=self.scripted_score(reject=True)):
            report = self.dev.step(1, self.owners)
        self.assertEqual(report['entry']['comparison']['selected'], 'branch')
        self.assertFalse(report['entry']['comparison']['confirmation']['accepted'])
        self.assertEqual(report['entry']['kept'][0], 'continue')
        self.assertEqual(self.forest.by_id['n0'].blocks, [])
        self.assertNotEqual(self.forest.by_id['n0'].snapshot()['w1'], before['w1'])
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])

    def test_unaffordable_arms_are_explicit_and_no_fabricated_cost(self):
        self.dev.arm_flops = 1
        original = {n.id: n.snapshot() for n in self.forest.nets}
        with patch.object(TinyNet, 'branch', side_effect=AssertionError('unaffordable allocation')) as branch:
            report = self.dev.step(1, self.owners)
        branch.assert_not_called()
        self.assertIsNone(report['entry']['kept'])
        self.assertIn('could not fit', report['entry']['comparison']['reason'])
        self.assertTrue(all(a['status'] in ('blocked', 'unsupported')
                            for a in report['entry']['opportunities']))
        self.assertEqual({n.id: n.snapshot() for n in self.forest.nets}, original)
        self.assertEqual(report['flops'], 0)

    def test_policy_and_delegation_survive_restart_and_expire(self):
        self.dev.saved_delegations = {'task': ({'cell': 'n0'}, 3)}
        state = self.dev.snapshot_state()
        again = ForestDevelopment(self.forest, self.rt, self.dev._data)
        again.restore_state(state)
        self.assertEqual(again.comparison_policy(), self.dev.comparison_policy())
        from brainos.ecology.forest_development import _Meter
        again.window = 3
        org = again._mirror({'task': ['n1']}, _Meter())
        self.assertEqual(org.owners('task'), {'n0'})
        self.assertEqual(org.delegations, {})
        malformed = copy.deepcopy(state)
        malformed['comparison_policy']['arm_flops'] = -1
        with self.assertRaises(Refused):
            again.restore_state(malformed)

    def test_division_competes_and_structural_cost_is_paid_once(self):
        self.owners['other'] = ['n0']
        self.dev.loop.measure = lambda window: [('interference', 'n0', {'error': 1.})]
        original_score = self.dev._score
        def score(org, keys, tag, n):
            original_score(org, keys, tag, n)
            loss = 0. if 'n0' not in org.cells else 1.
            self.dev._last_score_by_key = {key: loss for key in keys}
            return loss
        available = self.rt.store.get('budget', self.bid)['available']['flops']
        with patch.object(self.dev, '_score', side_effect=score):
            report = self.dev.step(1, self.owners)
        self.assertEqual(report['entry']['kept'][0], 'split')
        self.assertEqual(len(report['spawned']), 2)
        self.assertEqual(report['retired'], ['n0'])
        remaining = self.rt.store.get('budget', self.bid)['available']['flops']
        self.assertEqual(available-remaining, report['flops']+750)
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])

    def test_delegation_is_adopted_then_expires_through_owner(self):
        original_score = self.dev._score
        def score(org, keys, tag, n):
            original_score(org, keys, tag, n)
            loss = 0. if org.owners('task') == {'n1'} else 1.
            self.dev._last_score_by_key = {key: loss for key in keys}
            return loss
        with patch.object(self.dev, '_score', side_effect=score):
            report = self.dev.step(1, self.owners)
        self.assertEqual(report['entry']['kept'][0], 'delegate:n1')
        self.assertEqual(report['owners']['task'], ['n1'])
        state = self.dev.snapshot_state()
        resumed = ForestDevelopment(self.forest, self.rt, self.dev._data)
        resumed.restore_state(state)
        resumed.loop.measure = lambda window: []
        next_report = resumed.step(2, report['owners'])
        self.assertEqual(next_report['owners']['task'], ['n0'])
        self.assertEqual(resumed.saved_delegations, {})

    def test_total_search_cost_can_reject_an_accurate_complex_candidate(self):
        # Small screening cost weight still selects the lower-loss branch,
        # but the full search charge must clear the independent final cost gate.
        self.dev.cost_weight = .3
        original_score = self.dev._score
        def score(org, keys, tag, n):
            original_score(org, keys, tag, n)
            branch = org.cells.get('n0') and org.cells['n0'].architecture()['internal_branches']
            loss = .5 if branch else 1.
            self.dev._last_score_by_key = {key: loss for key in keys}
            return loss
        with patch.object(self.dev, '_score', side_effect=score):
            report = self.dev.step(1, self.owners)
        confirmation = report['entry']['comparison']['confirmation']
        self.assertFalse(confirmation['accepted'])
        self.assertEqual(report['entry']['kept'][0], 'continue')
        self.assertGreater(confirmation['search_overhead_flops'], 0)

    def test_real_peer_consultation_is_adopted_on_independent_data(self):
        self.dev.cost_weight = .01  # same cost conversion as the measured profile
        self.dev.loop.lr = 0.
        self.dev._data = lambda key, tag, n, window: [([.1, .2, -.3, .4], .7)] * n
        for cid, output in [('n0', .4), ('n1', 1.)]:
            net = self.forest.by_id[cid]
            net.w2 = [0.] * net.n_hidden
            net.b2 = output
            net.changed()
        report = self.dev.step(1, self.owners)
        self.assertEqual(report['entry']['kept'][0], 'consult:n1')
        self.assertEqual(report['owners']['task'], ['n0', 'n1'])
        confirmation = report['entry']['comparison']['confirmation']
        self.assertAlmostEqual(confirmation['candidate_loss'], 0.)
        self.assertTrue(confirmation['competence_preserved'])

    def test_real_screening_winner_can_fail_fresh_confirmation(self):
        self.dev.loop.lr = 0.
        peer = self.forest.by_id['n1']
        peer.w2 = [0.] * peer.n_hidden
        peer.b2 = .7
        peer.changed()
        # Training/screening target .7, independent confirmation target -.4.
        report = self.dev.step(1, self.owners)
        self.assertEqual(report['entry']['comparison']['selected'], 'delegate:n1')
        self.assertFalse(report['entry']['comparison']['confirmation']['accepted'])
        self.assertEqual(report['entry']['kept'][0], 'continue')

    def test_average_gain_cannot_hide_responsibility_regression(self):
        self.owners['other'] = ['n0']
        original_score = self.dev._score
        def score(org, keys, tag, n):
            original_score(org, keys, tag, n)
            branched = org.cells.get('n0') and org.cells['n0'].architecture()['internal_branches']
            if branched and tag == 'dev-eval':
                losses = {'task': 1.1, 'other': 0.}
            else:
                losses = {k: 0. if branched else 1. for k in keys}
            self.dev._last_score_by_key = losses
            return sum(losses.values()) / len(losses)
        with patch.object(self.dev, '_score', side_effect=score):
            report = self.dev.step(1, self.owners)
        confirmation = report['entry']['comparison']['confirmation']
        self.assertLess(confirmation['candidate_loss'], confirmation['control_loss'])
        self.assertFalse(confirmation['competence_preserved'])
        self.assertFalse(confirmation['accepted'])
        self.assertEqual(self.forest.by_id['n0'].blocks, [])


    def test_existing_trial_allowance_bounds_structural_alternatives(self):
        self.dev.loop.max_trials = 1
        report = self.dev.step(1, self.owners)
        arms = {a['operation']: a for a in report['entry']['opportunities']}
        self.assertNotEqual(arms['grow']['status'], 'deferred')
        self.assertEqual(arms['branch']['status'], 'deferred')
        self.assertEqual(arms['branch']['reason'], 'trial allowance exhausted')
        self.assertEqual(arms['branch']['actual_flops'], 0)
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])


    def test_delegation_expires_when_no_new_development_can_be_funded(self):
        self.dev.saved_delegations = {'task': ({'cell': 'n0'}, 2)}
        self.dev.max_window_flops = 0
        report = self.dev.step(2, {'task': ['n1']})
        self.assertEqual(report['refused'], 'no development reserve')
        self.assertEqual(report['owners']['task'], ['n0'])
        self.assertEqual(self.dev.saved_delegations, {})
        self.assertEqual(report['flops'], 0)
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])


class MeasuredTopologyRecoveryTest(unittest.TestCase):
    def test_measured_activation_adoption_checkpoint_and_restart(self):
        from tests.test_measured_development_demo import engine
        e = engine()
        try:
            self.assertTrue(e.develop.comparison_policy()['enabled'])
            self.assertTrue(e.develop.comparison_policy()['topology'])
            dev = e.develop
            dev.loop.persist = 1
            dev.cost_weight = 0.
            target = e.forest.nets[0].id
            key = e.forest.seasons.schedule()[0]
            original_score = dev._score
            def score(org, keys, tag, n):
                original_score(org, keys, tag, n)
                loss = 0. if org.cells[target].architecture()['internal_branches'] else 1.
                dev._last_score_by_key = {k: loss for k in keys}
                return loss
            with patch.object(dev.loop, 'measure', return_value=[('saturation', target, {'error': 1.})]), \
                    patch.object(dev, '_score', side_effect=score):
                report = dev.step(1, {key: [target]})
            self.assertEqual(report['entry']['kept'][0], 'branch')
            e.router.owners[key] = report['owners'][key]
            weights = e.forest.by_id[target].weights_digest()
            version = e.forest.by_id[target].competence_version()
            policy = dev.comparison_policy()
            e._save_checkpoint('topology')
        finally:
            e.store.close()
        import observatory_server as O
        resumed = O.Engine(nets=1, env_name='cyber', edge_mode='dynamic')
        try:
            resumed._restore_checkpoint('topology')
            self.assertEqual(resumed.forest.by_id[target].weights_digest(), weights)
            self.assertEqual(resumed.forest.by_id[target].competence_version(), version)
            self.assertEqual(resumed.develop.comparison_policy(), policy)
            self.assertEqual(resumed.forest.by_id[target].architecture()['internal_branches'], 2)
            self.assertIsNotNone(resumed.develop.history[-1]['entry']['comparison']['confirmation'])
            snap = resumed.step_one()
            self.assertEqual(snap['development']['comparison_policy'], policy)
            self.assertTrue(resumed.budgets.audit(resumed.forest.budget_id)['balanced'])
        finally:
            resumed.store.close()

    def test_live_delegation_expiry_is_not_deferred_with_growth(self):
        from tests.test_measured_development_demo import engine
        e = engine(nets=2)
        try:
            key = e.forest.seasons.schedule()[0]
            e.router.owners[key] = ['n1']
            e.develop.saved_delegations = {key: ({'cell': 'n0'}, 2)}
            e.forest.cycle = 2*e.dev_every
            with patch.object(e.organ_reg, 'auto_regulate', True), \
                    patch.object(e.organ_reg, 'defer_growth', True):
                # ADR 0034 keeps bounded diagnosis available while deferring
                # population growth; delegation expiry still happens first.
                report = e._measured_development_step()
            self.assertTrue(report['ran'])
            self.assertEqual(e.develop.loop.max_cells, len(e.forest.nets))
            self.assertEqual(e.router.owners[key], ['n0'])
            self.assertEqual(e.develop.saved_delegations, {})
            self.assertTrue(e.budgets.audit(e.forest.budget_id)['balanced'])
        finally:
            e.store.close()


class DenseBranchCompositionTest(unittest.TestCase):
    def test_dense_and_residual_paths_compose_with_exact_gradients_and_pure_graph(self):
        n = TinyNet('n', 2, (3, 2), 7, mask_l1=0)
        data = [([.2, -.4], .7), ([.8, .1], -.2)]
        original = [n.predict(x) for x, _ in data]
        n.deepen(); n.branch(9)
        self.assertEqual([n.predict(x) for x, _ in data], original)
        self.assertEqual(n.architecture()['widths'], [2, 3, 2, 2, 2, 1])
        gradient = n.loss_gradient(data)
        refs = [(row, k) for row in n.w1 for k in range(len(row))]
        refs += [(n.b1, k) for k in range(len(n.b1))]
        refs += [(n.w2, k) for k in range(len(n.w2))] + [(None, 0)]
        refs += [(row, k) for row in n.dense['w'] for k in range(len(row))]
        refs += [(n.dense['b'], k) for k in range(len(n.dense['b']))]
        for block in n.blocks:
            refs += [(row, k) for row in block['w'] for k in range(len(row))]
            refs += [(block['b'], k) for k in range(len(block['b']))]
        self.assertEqual(len(refs), len(gradient))
        for i, (values, k) in enumerate(refs):
            old = n.b2 if values is None else values[k]
            def put(v):
                if values is None:
                    n.b2 = v
                else:
                    values[k] = v
            put(old+1e-5); plus = n.evaluate(data)['mse']
            put(old-1e-5); minus = n.evaluate(data)['mse']
            put(old)
            self.assertAlmostEqual((plus-minus)/2e-5, gradient[i], places=6)
        before = n.evaluate(data)['mse']
        n.train(data, 20, .03)
        self.assertLess(n.evaluate(data)['mse'], before)
        saved = n.snapshot()
        graph = n.activation_graph(data[0][0])
        self.assertEqual(n.snapshot(), saved)
        nodes = {node['id']: node for node in graph['nodes']}
        last = next(edge for edge in graph['links'] if edge['target']=='output')['source']
        reconstructed = n.b2 + sum(w*v for w, v in zip(n.w2, nodes[last]['values']))
        self.assertAlmostEqual(reconstructed, n.predict(data[0][0]))
        self.assertEqual(len([edge for edge in graph['links'] if edge['kind']=='skip']), 2)
        self.assertTrue(all('weights' not in edge for edge in
                            n.activation_graph(data[0][0], include_weights=False)['links']))
        expected = n.growth_params(2)
        n.grow(2, 1)
        self.assertEqual(n.n_params(), expected)
        self.assertEqual(len(n.blocks[0]['w']), 2)
        n.shrink(1)
        n.train(data, 1, .01)
        n.flatten()
        self.assertEqual(len(n.blocks), 1)


class SnapshotShapeTest(unittest.TestCase):
    def test_malformed_shapes_reject_before_changing_owner(self):
        n = TinyNet('n', 2, (3, 2), 7)
        n.branch(8)
        saved, version = n.snapshot(), n.competence_version()
        mutations = [lambda s: s['w1'][0].append(0.),
                     lambda s: s['dense']['w'][0].append(0.),
                     lambda s: s['blocks'][0]['b'].append(0.),
                     lambda s: s['mask'].append(0.),
                     lambda s: s.pop('flops')]
        for change in mutations:
            wrong = copy.deepcopy(saved)
            change(wrong)
            with self.assertRaises(ValueError):
                n.restore(wrong)
            self.assertEqual(n.snapshot(), saved)
            self.assertEqual(n.competence_version(), version)
        legacy_shape = copy.deepcopy(saved)
        legacy_shape.pop('n_hidden')
        n.restore(legacy_shape)
        self.assertEqual(n.n_hidden, 3)
