"""Generate the actual Forest/DevOps interleavings behind the n160 failure."""
import copy
import os
import sys
import tempfile
from pathlib import Path

from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'demo'))
from devops import DevOps

from brainos.app.runtime import Runtime
from brainos.ecology.nets import TinyNet


class DevelopmentMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(str(Path(self.tmp.name)/'development.db'))
        self.f, self.bid = self.rt.open_forest(n_nets=2, hidden=2,
                                              capacity={'flops': 1000000}, edge_mode='none')
        self.controller = DevOps(None, None, trial_horizon=20)
        self.next_id = 2
        self.evidence_id = 0
        self.competence = {}
        self.data = [([1.0, 0, 0, 0], 1.0), ([-1.0, 0, 0, 0], -1.0)]
        self.refresh()

    @rule()
    def refresh(self):
        self.evidence_id += 1
        self.competence = {n.id: {'work': sum((n.predict(x)-y)**2 for x, y in self.data)/2}
                           for n in self.f.nets}

    @precondition(lambda self: len(self.f.nets) < 6)
    @rule()
    def spawn(self):
        cid = f'n{self.next_id}'
        self.next_id += 1
        self.f.add_net(TinyNet(cid, 4, 2, self.next_id))

    @precondition(lambda self: len(self.f.nets) > 1)
    @rule(index=st.integers(0, 20))
    def prune_with_cached_evidence(self, index):
        candidates = [n.id for n in self.f.nets if n.id != 'n0']
        self.f.remove_net(candidates[index % len(candidates)])
        # Deliberately retain the old competence dictionary, as in the live
        # incident. The actual controller must invalidate/filter it itself.
        self.evaluate()

    @rule()
    def train(self):
        self.f.run_custom_cycle(self.data, self.data, regime='work')

    @rule()
    def evaluate(self):
        op = self.controller.evaluate(self.f, self.competence,
                                      allow_growth=False, evidence_id={'work': self.evidence_id})
        if op and op['op'] == 'compete-start':
            assert op['a'] in self.f.by_id and op['b'] in self.f.by_id
        if op and op['op'] == 'prune':
            assert op['node'] in self.f.by_id
        trial = self.controller.trial
        if trial:
            assert {trial['a'], trial['b']} <= set(self.f.by_id)

    @rule()
    def restore_controller_state(self):
        # Exercise the same snapshot-bearing controller fields; full organism
        # restore is deliberately not claimed by this local state roundtrip.
        before = copy.deepcopy(self.controller.__dict__)
        rebuilt = DevOps(None, None)
        rebuilt.__dict__.update(copy.deepcopy(before))
        self.controller = rebuilt
        assert self.controller.__dict__ == before

    @invariant()
    def population_and_trials_remain_coherent(self):
        ids = set(self.f.by_id)
        assert ids == {n.id for n in self.f.nets}
        assert ids == set(self.f.rho) == set(self.f.last_trained) == set(self.f.slot_counts)
        assert all(set(per) <= ids for per in self.f.regime_probe.values())
        assert all(e.source in ids and e.target in ids for e in self.f.edges.values())
        trial = self.controller.trial
        if trial:
            assert {trial['a'], trial['b']} <= ids
            progress = trial.get('progress')
            if progress:
                assert all(len(v) <= progress['required'] for v in progress['samples'].values())
        assert self.rt.budgets.audit(self.bid)['balanced']
        self.rt.store.verify()

    def teardown(self):
        self.rt.store.close()
        self.tmp.cleanup()


TestDevelopmentStateMachine = DevelopmentMachine.TestCase
TestDevelopmentStateMachine.settings = settings(
    max_examples=int(os.environ.get('BRAINOS_STATEFUL_EXAMPLES', '100')),
    stateful_step_count=40, deadline=None, derandomize=True)
