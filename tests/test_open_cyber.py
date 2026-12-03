"""Live procedural contexts and isolated, bounded training waves."""
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'demo'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from test_1br import make_forest


class OpenCyberTest(unittest.TestCase):
    def test_contexts_continue_and_recur_without_campaign_catalog(self):
        from cyber_env import ProceduralCyber, REGIMES
        env = ProceduralCyber()
        contexts = [env.regime_at(c) for c in range(0, 2400, 24)]
        self.assertGreater(len(set(contexts)), len(REGIMES))
        self.assertLess(len(set(contexts)), len(contexts))
        self.assertFalse(set(contexts) & set(REGIMES))
        seen = set()
        for block, context in enumerate(contexts):
            if block % 4 == 3:
                self.assertIn(context, seen)
            seen.add(context)
        self.assertLessEqual(len(env.schedule()), env.window)
        a, b = env.train_block(contexts[-1], 1001)
        self.assertEqual((a, b), ProceduralCyber().train_block(contexts[-1], 1001))
        other = next(c for c in contexts if c != contexts[-1])
        self.assertNotEqual(a, env.train_block(other, 1001)[0])
        with self.assertRaises(ValueError):
            env.train_block(contexts[-1], 903)

    def test_attention_is_not_restricted_to_two_pairs_or_four_inputs(self):
        from cyber import formed_identity
        focus = formed_identity({'id': 'x', 'gains': [.9, .1, .1, .85]})['focus']
        self.assertEqual(focus['signals'], [0, 3])
        wide = formed_identity({'id': 'x', 'gains': [.1, .1, .1, .1, .9]})
        self.assertEqual(wide['focus']['signals'], [4])
        equal = formed_identity({'id': 'x', 'gains': [.5] * 4},
                                {'x': {'a': .2, 'b': .2}})
        self.assertEqual(equal['state'], 'blank')

    def test_live_default_checkpoint_and_context_expiry(self):
        from test_cyber_demo import tmpwork
        from cyber_env import ProceduralCyber
        O = tmpwork()
        e = O.Engine(nets=2, env_name='cyber', edge_mode='none')
        try:
            self.assertIsInstance(e.forest.seasons, ProceduralCyber)
            self.assertEqual(e.forest.training_workers, 2)
            e.step_one()
            e.forest.cycle = 24
            snap = e.step_one()
            self.assertEqual(snap['regime'], 'context-1')
            self.assertIn('procedural', snap['cyber']['scenario'])
            before = e.forest.seasons.cycle
            e.readouts.snapshot(e._regime(), [], {})
            self.assertEqual(e.forest.seasons.cycle, before)
            e._save_checkpoint('open')
            e._restore_checkpoint('open')
            self.assertEqual(e._regime(), 'context-1')
            self.assertEqual(e.forest.training_workers, 2)
            self.assertIsInstance(e.forest.seasons, ProceduralCyber)
            # Advancing beyond the working set expires routing/evidence,
            # while edge stale-message state (keyed by edge id) survives.
            e.forest._stale['edge-test'] = [1]
            e.forest.seasons.regime_at(24 * 50)
            e._expire_contexts()
            self.assertNotIn('context-0', e.forest.regime_probe)
            self.assertNotIn('context-0', e.router.owners)
            self.assertEqual(e.forest._stale['edge-test'], [1])
        finally:
            e.store.close()

    def test_unknown_context_explores_primitives_without_campaign_affinity(self):
        from tasks import TaskLearner
        learner = TaskLearner()
        chosen = set()
        for _ in range(20):
            task = learner.choose('context-123', .8)
            chosen.add(task)
            learner.observe(task, {'ok': True}, 10)
        self.assertGreater(len(chosen), 3)

    def test_historical_checkpoint_stays_fixture_until_fresh_population(self):
        from test_cyber_demo import tmpwork
        from cyber_env import CyberSeasons, ProceduralCyber
        O = tmpwork()
        e = O.Engine(nets=1, env_name='cyber', cyber_mode='fixture', training_workers=1)
        try:
            e.step_one()
            old_init = {k: v for k, v in e._init_record().items()
                        if k not in ('cyber_mode', 'training_workers')}
            with patch.object(e, '_init_record', return_value=old_init):
                e._save_checkpoint('historical')
            e._restore_checkpoint('historical')
            self.assertIsInstance(e.forest.seasons, CyberSeasons)
            self.assertEqual(e.forest.training_workers, 1)
            e.control('fresh', {})
            self.assertIsInstance(e.forest.seasons, ProceduralCyber)
            self.assertEqual(e.forest.training_workers, 2)
            self.assertEqual(e.step_one()['regime'], 'context-0')
        finally:
            e.store.close()


class TrainingWaveTest(unittest.TestCase):
    def run_wave(self, workers):
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=2, arm='F0', edge_mode='none')
        self.addCleanup(store.close)
        f.training_workers = workers
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        f.run_custom_cycle(train, probe, trainees=['n0', 'n1'])
        self.assertTrue(f.budgets.audit(f.budget_id)['balanced'])
        return [n.snapshot() for n in f.nets], f

    def test_workers_overlap_and_cannot_train_live_objects(self):
        from brainos.ecology.nets import TinyNet
        original = TinyNet.train
        barrier = threading.Barrier(2)
        threads, objects = set(), []

        def train(net, *args):
            threads.add(threading.get_ident())
            objects.append(net)
            barrier.wait(timeout=10)
            return original(net, *args)

        with patch.object(TinyNet, 'train', train):
            _, f = self.run_wave(2)
        self.assertEqual(len(threads), 2)
        self.assertFalse(any(n is c for n in f.nets for c in objects))

    def test_wave_matches_serial_when_no_edges(self):
        serial, _ = self.run_wave(1)
        wave, _ = self.run_wave(2)
        self.assertEqual(serial, wave)

    def test_failed_worker_does_not_leak_reservations_or_weights(self):
        from brainos.ecology.nets import TinyNet
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=4, arm='F0', edge_mode='none')
        self.addCleanup(store.close)
        f.training_workers = 2
        before = [n.snapshot() for n in f.nets]
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        original = TinyNet.train

        def fail_after_work(candidate, *args):
            original(candidate, *args)
            raise RuntimeError('worker failed')

        with patch.object(TinyNet, 'train', fail_after_work):
            with self.assertRaisesRegex(RuntimeError, 'worker failed'):
                f.run_custom_cycle(train, probe, trainees=[n.id for n in f.nets])
        for old, net in zip(before, f.nets):
            self.assertEqual({k: v for k, v in old.items() if k not in ('flops', 'experience')},
                             {k: v for k, v in net.snapshot().items()
                              if k not in ('flops', 'experience')})
        self.assertGreater(f.nets[0].flops, 0)
        self.assertGreater(f.nets[1].flops, 0)
        self.assertEqual(f.nets[2].flops, 0)
        ledger = f.store.get('budget', f.budget_id)
        self.assertEqual(f.budgets.audit(f.budget_id)['detail']['flops']['held'], 0)
        self.assertGreater(ledger['spent']['flops'], 0)
        self.assertTrue(f.budgets.audit(f.budget_id)['balanced'])

    def test_promotion_authority_remains_on_owner_and_can_refuse(self):
        from brainos.ecology.seasons import Seasons
        from brainos.kernel.contracts import Refused
        f, store = make_forest(n_nets=2, arm='F0', edge_mode='none')
        self.addCleanup(store.close)
        f.training_workers = 2
        before = [n.snapshot()['w1'] for n in f.nets]
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        owner = threading.get_ident()
        checked = []

        def refuse(*args):
            self.assertEqual(threading.get_ident(), owner)
            checked.append(args)
            raise Refused('operator denied promotion')

        with patch.object(f.authority, 'check', refuse):
            f.run_custom_cycle(train, probe, trainees=['n0', 'n1'])
        self.assertEqual(len(checked), 2)
        self.assertEqual(before, [n.snapshot()['w1'] for n in f.nets])
        self.assertGreater(f.store.get('budget', f.budget_id)['spent']['flops'], 0)
        self.assertEqual(f.budgets.audit(f.budget_id)['detail']['flops']['held'], 0)

    def test_unfunded_wave_leaves_allocation_untouched(self):
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=2, arm='F0', edge_mode='none', flops=1)
        self.addCleanup(store.close)
        f.training_workers = 2
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        before = dict(f.slot_counts), dict(f.last_trained)
        f.run_custom_cycle(train, probe, trainees=['n0', 'n1'])
        self.assertEqual(before, (f.slot_counts, f.last_trained))

    def test_connected_wave_uses_frozen_peer_versions_regardless_of_order(self):
        from brainos.ecology.edges import EdgeAdapter
        from brainos.ecology.seasons import Seasons
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        snapshots = []
        for order in (['n0', 'n1'], ['n1', 'n0']):
            f, store = make_forest(n_nets=2, arm='F0', edge_mode='none')
            self.addCleanup(store.close)
            for src, tgt in (('n0', 'n1'), ('n1', 'n0')):
                edge = EdgeAdapter(src + tgt, src, tgt)
                edge.state, edge.w = 'active', .4
                f.edges[edge.id] = edge
            f.training_workers = 2
            # Isolate phase 2 from edge revalidation, whose behavior is
            # already covered by the existing causal-gate tests.
            with patch.object(f, 'phase1'):
                f.run_custom_cycle(train, probe, trainees=order)
            snapshots.append([n.snapshot() for n in f.nets])
        self.assertEqual(*snapshots)

    def test_submission_failure_charges_started_work_and_releases_the_rest(self):
        from concurrent.futures import ThreadPoolExecutor
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=2, arm='F0', edge_mode='none')
        self.addCleanup(store.close)
        f.training_workers = 2
        train, probe = Seasons(n_train=16).train_block('stationary', 1001)
        submit = ThreadPoolExecutor.submit
        calls = []

        def fail_second(pool, *args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError('submission failed')
            return submit(pool, *args, **kwargs)

        with patch.object(ThreadPoolExecutor, 'submit', fail_second):
            with self.assertRaisesRegex(RuntimeError, 'submission failed'):
                f.run_custom_cycle(train, probe, trainees=['n0', 'n1'])
        audit = f.budgets.audit(f.budget_id)
        self.assertTrue(audit['balanced'])
        self.assertEqual(audit['detail']['flops']['held'], 0)
        spent = f.store.get('budget', f.budget_id)['spent']['flops']
        self.assertEqual(spent, f.epochs * len(train) * f.nets[0].n_params())


if __name__ == '__main__':
    unittest.main()
