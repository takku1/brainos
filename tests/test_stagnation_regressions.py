"""Regressions from the cycle-6587 audit; use isolated objects and stores."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))
import observatory_server as O
from devops import DevOps
from observatory.self_regulation import OrganismRegulator

from brainos.ecology.responsibility import ResponsibilityRouter


class World:
    def live(self):
        return ['a', 'b', 'new1', 'new2']

    def err(self, key, cell):
        return 0.1


class StagnationRegressionTest(unittest.TestCase):
    def test_ghost_competition_is_cancelled_instead_of_blocking(self):
        controller = DevOps(None, None)
        controller.trial = {'a': 'a', 'b': 'gone', 'campaign': 'x',
                            'samples': {'a': [0.1] * 500, 'gone': [0.2, 0.2]}}
        forest = SimpleNamespace(cycle=600, nets=[SimpleNamespace(id='a')])
        result = controller.evaluate(forest, {'a': {'x': 0.1}})
        self.assertIsNone(controller.trial)
        self.assertEqual(result['op'], 'compete-cancelled')

    def test_stale_competence_cannot_nominate_a_removed_cell(self):
        controller = DevOps(None, None)
        forest = SimpleNamespace(nets=[SimpleNamespace(id='a')])
        self.assertIsNone(controller._compete_candidate(
            forest, {'a': {'x': 0.1}, 'gone': {'x': 0.2}}))

    def test_router_rescues_oldest_unowned_without_changing_ownership(self):
        router = ResponsibilityRouter()
        router.owners = {'x': ['a', 'b']}
        before = copy.deepcopy(router.owners)
        selected = router.trainees(World(), 'x', cycle=100,
                                  last_trained={'a': 99, 'b': 99, 'new1': 0, 'new2': 1})
        self.assertEqual(selected, ['a', 'b', 'new1'])
        self.assertEqual(router.owners, before)
        selected = router.trainees(World(), 'x', cycle=101,
                                  last_trained={'a': 100, 'b': 100, 'new1': 100, 'new2': 1})
        self.assertEqual(selected, ['a', 'b', 'new2'])

    def test_one_cycle_cannot_count_as_five_persistence_cycles(self):
        f = SimpleNamespace(cycle=100, nets=[SimpleNamespace(id='a')],
                            last_trained={'a': 0})
        e = SimpleNamespace(forest=f, tally=SimpleNamespace(div_tally={}, div_waste=0),
                            comm_share=.35, _current_regime='x')
        h = {'spend': {}, 'budget': {'fraction': 1},
             'activity': {'learning_fraction': 1}, 'communication': {},
             'organization': {'diversity': 1}, 'learning': []}
        regulator = OrganismRegulator(auto_regulate=False)
        for _ in range(5):
            regulator.step(e, h)
        self.assertEqual(regulator.streaks['cell-starvation'], 1)

    def test_rendering_snapshot_does_not_change_regulator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.multiple(O, WORK=root, DB_PATH=root/'live.db',
                                CKPT_DIR=root/'checkpoints'):
                e = O.Engine(nets=1)
                try:
                    e.organ_reg.auto_regulate = False
                    e.forest.last_trained['n0'] = -50
                    before = copy.deepcopy(e.organ_reg.snapshot_state())
                    seq = e.store.db.execute('SELECT MAX(seq) FROM events').fetchone()[0]
                    e.readouts.snapshot(e._regime(), [], {})
                    e.readouts.snapshot(e._regime(), [], {})
                    self.assertEqual(e.organ_reg.snapshot_state(), before)
                    self.assertEqual(e.store.db.execute(
                        'SELECT MAX(seq) FROM events').fetchone()[0], seq)
                finally:
                    e.store.close()
