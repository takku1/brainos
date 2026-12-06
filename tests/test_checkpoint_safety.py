import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'demo'))
import observatory_server as O


class CheckpointSafetyTest(unittest.TestCase):
    def test_child_recall_skips_incompatible_ancestor(self):
        f = self.e.forest
        campaign = f.seasons.schedule()[0]
        created = self.e.division.divide(f, f.by_id['n0'], 'test', {})
        child = f.by_id[created['child']]
        wrong = child.snapshot()
        wrong['w2'] = wrong['w2'] + [0.0]
        bad = self.e.devmem.archive_unit('bad-shape', wrong, [campaign], 0,
                                        'pruned', profile={campaign: 0.01})
        good = self.e.devmem.archive_unit('usable', child.snapshot(), [campaign], 0,
                                         'pruned', profile={campaign: 0.2})
        self.e._train_created_child(child.id, campaign)
        self.assertEqual(bad['uses'], 0)
        self.assertEqual(good['uses'], 1)
        self.assertEqual(self.e.devmem.stats['recall_hits'], 1)
        self.assertEqual(self.e.devmem.stats['reuse_saved'], 0)

    def test_child_recall_accepts_valid_dense_ancestor_and_skips_bad_matrix(self):
        from brainos.ecology.nets import TinyNet
        f = self.e.forest
        campaign = f.seasons.schedule()[0]
        created = self.e.division.divide(f, f.by_id['n0'], 'test', {})
        child = f.by_id[created['child']]
        ancestor = TinyNet('ancestor', child.n_in, (child.n_hidden, 3), 9)
        wrong = ancestor.snapshot()
        wrong['dense']['w'][0].append(0.)
        bad = self.e.devmem.archive_unit('bad-dense', wrong, [campaign], 0,
                                         'pruned', profile={campaign: .01})
        good = self.e.devmem.archive_unit('good-dense', ancestor.snapshot(), [campaign], 0,
                                          'pruned', profile={campaign: .2})
        self.e._train_created_child(child.id, campaign)
        self.assertEqual(bad['uses'], 0)
        self.assertEqual(good['uses'], 1)
        self.assertEqual(child.architecture()['widths'], [child.n_in, child.n_hidden, 3, 1])
        self.assertTrue(self.e.budgets.audit(self.e.budget_id)['balanced'])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.config = patch.multiple(O, WORK=root, DB_PATH=root / 'live.db',
                                     CKPT_DIR=root / 'checkpoints')
        self.config.start()
        self.e = O.Engine(nets=1, env_name='cyber', development="legacy", divide=True)

    def tearDown(self):
        self.e.store.close()
        self.config.stop()
        self.tmp.cleanup()

    def test_failed_replace_preserves_checkpoint(self):
        self.e._save_checkpoint('latest')
        original = self.e._ckpt_path('latest').read_bytes()
        with patch('os.replace', side_effect=OSError('interrupted write')):
            with self.assertRaises(OSError):
                self.e._save_checkpoint('latest')
        self.assertEqual(self.e._ckpt_path('latest').read_bytes(), original)
        self.assertEqual(list(self.e.ckpt_dir.glob('*.tmp')), [])

    def test_checkpoint_preserves_live_controls(self):
        self.e.comm_share = 0.17
        self.e.measurement.science_every = 13
        self.e.auto_regulate = False
        self.e.organ_reg.auto_regulate = False
        self.e.router.rebalance_every = 17
        self.e.router.stuck_dedicated = {'phishing': 2}
        self.e.task_learner.total = 9
        self.e._save_checkpoint('latest')
        self.e.comm_share = 0.35
        self.e.measurement.science_every = 5
        self.e._restore_checkpoint('latest')
        self.assertEqual(self.e.comm_share, 0.17)
        self.assertEqual(self.e.measurement.science_every, 13)
        self.assertFalse(self.e.auto_regulate)
        self.assertEqual(self.e.router.rebalance_every, 17)
        self.assertEqual(self.e.router.stuck_dedicated, {'phishing': 2})
        self.assertEqual(self.e.task_learner.total, 9)
        self.assertTrue(json.loads(self.e._ckpt_path('latest').read_text())['init']['divide'])

    def test_stopped_loop_does_not_step(self):
        stop = threading.Event()
        stop.set()
        with patch.object(self.e, 'advance') as step:
            O.run_loop(self.e, stop)
        step.assert_not_called()

    def test_suspended_child_and_cap_survive_restart(self):
        child = self.e.division.divide(self.e.forest, self.e.forest.by_id['n0'], 'test', {})
        cid = child['child']
        self.assertTrue(self.e._prune_node(cid, {}, dest='suspend'))
        self.e.pop_cap.current = 12
        self.e._save_checkpoint('latest')
        self.e._restore_checkpoint('latest')
        self.assertNotIn(cid, self.e.forest.by_id)
        self.assertEqual(self.e.devops.suspended[0]['id'], cid)
        self.assertEqual(self.e.pop_cap.current, 12)

    def test_shutdown_finishes_worker_before_saving(self):
        # main() commits a recovery cut before the first step and one at
        # shutdown (doc 124); the shutdown cut runs after the worker
        # stopped, with SIGINT ignored and the store still open.
        calls = []
        with patch.object(O, 'Engine', return_value=self.e),                 patch.object(O, 'ThreadingHTTPServer') as server,                 patch.object(O.sys, 'argv', ['observatory_server.py']),                 patch.object(O, 'run_loop'),                 patch.object(O.signal, 'signal', wraps=O.signal.signal) as signals,                 patch.object(self.e.recovery, 'commit') as commit,                 patch.object(self.e.store, 'close') as close:
            server.return_value.serve_forever.side_effect = KeyboardInterrupt
            def check_commit():
                calls.append((self.e.running, close.called,
                              signals.call_args.args if signals.called else None))
            commit.side_effect = check_commit
            O.main()
            self.assertEqual(commit.call_count, 2)
            close.assert_called_once()
        self.assertTrue(calls[0][0])                  # startup: before the loop
        running, closed, sig = calls[-1]
        self.assertFalse(running)
        self.assertFalse(closed)
        self.assertEqual(sig, (O.signal.SIGINT, O.signal.SIG_IGN))

    def test_live_loop_periodically_checkpoints(self):
        stop = threading.Event()
        self.e.forest.cycle = 25
        with patch.object(self.e, 'advance', side_effect=lambda: stop.set()),                 patch.object(self.e.recovery, 'commit') as commit:
            O.run_loop(self.e, stop)
        commit.assert_called_once_with()
