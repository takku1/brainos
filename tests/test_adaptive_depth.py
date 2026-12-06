import unittest
from brainos.ecology.nets import TinyNet
from brainos.cognition.development import DevelopmentLoop


class AdaptiveDepthTest(unittest.TestCase):
    def test_identity_and_checkpoint(self):
        n = TinyNet('a', 4, 3, 7)
        x = [.2, -.5, .8, 1.]
        before, version = n.predict(x), n.competence_version()
        legacy = n.snapshot()
        cost = n.n_params()
        n.deepen()
        self.assertEqual(n.predict(x), before)
        self.assertEqual(n.n_params(), cost + 12)
        self.assertNotEqual(n.competence_version(), version)
        clone = TinyNet('b', 4, 1, 8)
        clone.restore(n.snapshot())
        self.assertEqual(clone.predict(x), before)
        clone.blocks[0]['w'][0][0] = .5
        self.assertEqual(n.blocks[0]['w'][0][0], 0.)
        n.train([(x, 1.)], 2, .03)
        spent = n.flops
        n.restore(legacy)
        self.assertEqual(n.blocks, [])
        self.assertEqual(n.flops, spent)

    def test_gradient_and_learning(self):
        n = TinyNet('a', 2, 2, 9, mask_l1=0)
        n.deepen(); n.deepen()
        n.blocks[0]['w'][0][1] = .2
        n.blocks[1]['w'][1][0] = -.3
        data = [([.2, -.4], .7), ([.8, .1], -.2)]
        gradient = n.loss_gradient(data)
        # Flattened order: w1(4), b1(2), w2(2), b2(1), block0 w(4), b(2).
        for weights, index, expected in [(n.w1[0], 0, gradient[0]),
                                         (n.blocks[0]['w'][0], 1, gradient[10]),
                                         (n.blocks[1]['b'], 1, gradient[20])]:
            old = weights[index]
            weights[index] = old + 1e-5
            plus = n.evaluate(data)['mse']
            weights[index] = old - 1e-5
            minus = n.evaluate(data)['mse']
            weights[index] = old
            self.assertAlmostEqual((plus-minus)/2e-5, expected, places=6)
        before = n.evaluate(data)['mse']
        n.train(data, 20, .03)
        self.assertLess(n.evaluate(data)['mse'], before)
        n.grow(2, 5); n.shrink(1)
        self.assertEqual(len(n.blocks[0]['w']), n.n_hidden)
        self.assertTrue(all(len(r) == n.n_hidden for r in n.blocks[0]['w']))
        n.predict([.1, .2])

    def test_optional_search(self):
        legacy = DevelopmentLoop(None, None)
        opt = DevelopmentLoop(None, None, topology=True)
        self.assertNotIn('deepen', legacy.responses['saturation'])
        self.assertIn('deepen', opt.responses['saturation'])
        self.assertIn('flatten', opt.responses['saturation'])

class DenseTwoLayerTest(unittest.TestCase):
    def test_shapes_counts_recovery_and_validation(self):
        n = TinyNet('a', 4, (32, 16), 7)
        self.assertEqual(n.architecture()['widths'], [4, 32, 16, 1])
        self.assertEqual(n.n_params(), 709)
        self.assertEqual(TinyNet('a', 4, (24, 24), 7).n_params(), 749)
        x = [.1, -.2, .3, .4]
        saved, identity = n.snapshot(), n.competence_state()
        clone = TinyNet('b', 4, 1, 0)
        clone.resume(saved, identity)
        self.assertEqual(clone.predict(x), n.predict(x))
        self.assertEqual(clone.competence_version(), n.competence_version())
        clone.dense['w'][0][0] += 1
        self.assertNotEqual(clone.predict(x), n.predict(x))
        expected = n.growth_params(3)
        n.grow(3, 8)
        self.assertEqual(n.n_params(), expected)
        n.shrink(2)
        self.assertEqual(n.architecture()['widths'], [4, 33, 16, 1])
        self.assertTrue(all(len(row) == 33 for row in n.dense['w']))
        n.train([(x, .7)], 2, .03)
        spent = n.flops
        n.restore(saved)
        self.assertEqual(n.flops, spent)
        for widths in [(2, 0), (), (2, 3, 4), (True, 2)]:
            with self.assertRaises(ValueError):
                TinyNet('a', 4, widths, 0)

    def test_dense_gradients_and_mask_update(self):
        n = TinyNet('a', 2, (3, 2), 9, mask_l1=0)
        data = [([.2, -.4], .7), ([.8, .1], -.2)]
        g = n.loss_gradient(data)
        # w1(6), b1(3), w2(2), b2(1), dense w(6), b(2).
        params = [(r, k) for r in n.w1 for k in range(len(r))]
        params += [(n.b1, k) for k in range(3)] + [(n.w2, k) for k in range(2)]
        params += [(None, 0)]
        params += [(r, k) for r in n.dense['w'] for k in range(len(r))]
        params += [(n.dense['b'], k) for k in range(2)]
        for i, (values, k) in enumerate(params):
            old = n.b2 if values is None else values[k]
            def put(v):
                if values is None:
                    n.b2 = v
                else:
                    values[k] = v
            put(old + 1e-5); plus = n.evaluate(data)['mse']
            put(old - 1e-5); minus = n.evaluate(data)['mse']
            put(old)
            self.assertAlmostEqual((plus-minus)/2e-5, g[i], places=6)
        _, _, gm = n._dense_gradient(data)
        for k in range(2):
            old = n.mask[k]
            n.mask[k] = old + 1e-5; plus = n.evaluate(data)['mse']
            n.mask[k] = old - 1e-5; minus = n.evaluate(data)['mse']
            n.mask[k] = old
            self.assertAlmostEqual((plus-minus)/2e-5, gm[k], places=6)
        before = n.evaluate(data)['mse']
        n.train(data, 100, .05)
        self.assertLess(n.evaluate(data)['mse'], before)
        self.assertEqual(n.flops, 101 * len(data) * n.n_params())

    def test_bottleneck_uses_existing_owner(self):
        from brainos.ecology.organization import Organization
        org = Organization(TinyNet, lambda key, tag, n: [([.2, -.4], .7)] * n, 2)
        cid = org.add_cell(8, 7, keys=['task'])
        net = org.cells[cid]
        saved = net.snapshot()
        result = org.trial(lambda o: o.bottleneck(cid, (4, 2), n=4, epochs=2),
                           lambda o: 1., margin=.05)
        self.assertFalse(result['accepted'])
        net = org.cells[cid]
        self.assertEqual(net.architecture()['widths'], [2, 8, 1])
        self.assertEqual(net.snapshot()['w1'], saved['w1'])
        self.assertGreater(org.flops, 0)

class DenseForestIntegrationTest(unittest.TestCase):
    def test_promotion_and_reserve_refusal(self):
        import tempfile
        from pathlib import Path
        from brainos.app.runtime import Runtime
        from brainos.ecology.forest_development import ForestDevelopment, _Meter, WindowExhausted
        from brainos.ecology.seasons import Seasons
        with tempfile.TemporaryDirectory() as directory:
            rt = Runtime(str(Path(directory) / 'dense.db'), capacity={'ticks': 100})
            try:
                forest, bid = rt.open_forest(n_nets=1, hidden=8,
                    capacity={'flops': 5000000}, seed=11, seasons=Seasons())
                key = forest.seasons.schedule()[0]
                def data(key, tag, n, window):
                    return [([.1, .2, -.3, .4], .7)] * n
                dev = ForestDevelopment(forest, rt, data, topology=True)
                dev.window = 0
                owners = {key: ['n0']}
                before = forest.by_id['n0'].snapshot()
                limited = dev._mirror(owners, _Meter(1))
                with self.assertRaises(WindowExhausted):
                    limited.bottleneck('n0', (4, 2), n=2, epochs=1)
                self.assertEqual(forest.by_id['n0'].snapshot(), before)
                org = dev._mirror(owners, _Meter(100000))
                org.bottleneck('n0', (4, 2), n=2, epochs=1)
                active = forest.by_id['n0']
                lineage, version = active.lineage, active.competence_version()
                report = dict(window=0, entry={}, spawned=[], retired=[], updated=[], owners=owners)
                dev._commit(org, report)
                self.assertIs(forest.by_id['n0'], active)
                self.assertEqual(active.lineage, lineage)
                self.assertNotEqual(active.competence_version(), version)
                self.assertEqual(active.architecture()['widths'], [4, 4, 2, 1])
                self.assertTrue(rt.budgets.audit(bid)['balanced'])
            finally:
                rt.store.close()
