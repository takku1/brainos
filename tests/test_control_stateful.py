"""Stateful cross-system invariants; install the project [test] extra.

The machine exercises actual kernel, cells, scheduler, lifecycle, routing,
memory and evidence trials. Full process/Forest checkpoints are a separate
audit target; restoring a cell here does not pretend to restore a Runtime.
"""
import json
import os
import tempfile
from pathlib import Path

from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from brainos.app.runtime import Runtime
from brainos.cognition.control import EvidenceTrial
from brainos.cognition.devmemory import DevelopmentalMemory
from brainos.ecology.cell import Cell
from brainos.ecology.edges import EdgeAdapter
from brainos.ecology.responsibility import ResponsibilityRouter
from brainos.kernel.contracts import Refused, digest


def counter(state, params, messages):
    state['count'] = state.get('count', 0) + 1
    return state, [{'topic': 'count', 'value': state['count']}]


class OrganismMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.tmp = tempfile.TemporaryDirectory()
        self.now = 0
        self.rt = Runtime(str(Path(self.tmp.name)/'machine.db'),
                          clock=lambda: self.now, capacity={'ticks': 10000})
        self.rt.scheduler.sunlight.rng.seed(123)
        self.next_id = 0
        self.states = {}
        self.trial = None
        self.memory = DevelopmentalMemory()
        self.router = ResponsibilityRouter(rebalance_every=1)
        self.spawn()

    def live(self):
        return list(self.rt.scheduler.cells)

    def err(self, key, cell):
        c = self.rt.scheduler.cells.get(cell)
        return 1 / (1 + c.ticks) if c is not None else None

    def reconcile(self):
        self.router.reconcile(self, self.now)
        if self.trial is not None:
            self.trial.advance(cycle=self.now, live=self.live())

    def transition(self, op, cid):
        tok = self.rt.permit('lifecycle', cid, op+'-cell')
        getattr(self.rt.lifecycle, op)(cid, tok)
        self.states[cid] = {'dorm': 'dormant', 'retire': 'retired'}[op]
        self.reconcile()

    @precondition(lambda self: len(self.live()) < 6)
    @rule()
    def spawn(self):
        cid = f'c{self.next_id}'
        self.next_id += 1
        self.rt.scheduler.add_cell(Cell(cid, 1, counter, state={'count': 0}))
        self.states[cid] = 'active'
        self.reconcile()

    @rule(slots=st.integers(1, 4), inject=st.booleans())
    def train(self, slots, inject):
        self.now += 1
        cells = self.rt.scheduler.cells
        victim = cells[min(cells)] if cells else None
        original = victim._step if victim is not None else None
        if inject and victim is not None:
            def fail(state, params, messages):
                state['count'] = -1000
                raise RuntimeError('injected')
            victim._step = fail
        try:
            try:
                self.rt.scheduler.step(slots=slots, cost_per_tick={'ticks': 1})
            except RuntimeError:
                assert inject
        finally:
            if victim is not None:
                victim._step = original
        self.router.observe(self, 'work', self.now, [])
        self.reconcile()

    @precondition(lambda self: bool(self.live()))
    @rule(index=st.integers(0, 20))
    def dorm(self, index):
        self.transition('dorm', self.live()[index % len(self.live())])

    @precondition(lambda self: 'dormant' in self.states.values())
    @rule(index=st.integers(0, 20))
    def wake(self, index):
        ids = [c for c, state in self.states.items() if state == 'dormant']
        cid = ids[index % len(ids)]
        def factory(archive):
            c = Cell(cid, 1, counter)
            c.restore(archive['snapshot'])
            return c
        def edge_factory(key, snapshot):
            e = EdgeAdapter('e'+':'.join(key), *key)
            e.restore(snapshot)
            return e
        self.rt.lifecycle.wake(cid, factory,
                               self.rt.permit('lifecycle', cid, 'wake-cell'),
                               edge_factory=edge_factory)
        self.states[cid] = 'active'
        self.reconcile()

    @precondition(lambda self: 'dormant' in self.states.values())
    @rule(index=st.integers(0, 20))
    def retire(self, index):
        ids = [c for c, state in self.states.items() if state == 'dormant']
        self.transition('retire', ids[index % len(ids)])

    @precondition(lambda self: 'retired' in self.states.values())
    @rule()
    def invalid_wake(self):
        cid = next(c for c, state in self.states.items() if state == 'retired')
        before = set(self.live())
        try:
            self.rt.lifecycle.wake(cid, lambda archive: Cell(cid, 1),
                                   self.rt.permit('lifecycle', cid, 'wake-cell'))
        except Refused:
            pass
        else:
            raise AssertionError('retired identity was reactivated')
        assert set(self.live()) == before

    @precondition(lambda self: len(self.live()) >= 2)
    @rule()
    def communicate(self):
        a, b = self.live()[:2]
        self.rt.scheduler.add_edge(EdgeAdapter('edge'+a+b, a, b))
        self.rt.scheduler.cells[b].offer({'from': a, 'body': {'value': self.now}})

    @rule()
    def reassign(self):
        self.router.rebalance(self, ['work'], self.now)
        self.reconcile()

    @precondition(lambda self: len(self.live()) >= 2)
    @rule()
    def compete(self):
        if self.trial is None or self.trial.status != 'pending':
            self.trial = EvidenceTrial(self.live()[:2], started=self.now,
                                       required=3, deadline=self.now+12)
        self.trial.advance(cycle=self.now, live=self.live(),
                           evidence={c: self.err('work', c) for c in self.live()},
                           evidence_id=self.now)

    @precondition(lambda self: bool(self.live()))
    @rule()
    def checkpoint(self):
        for cell in self.rt.scheduler.cells.values():
            before = cell.checkpoint()
            cell.restore(json.loads(json.dumps(before)))
            assert cell.checkpoint() == before
        state = self.memory.snapshot_state()
        self.memory.restore_state(json.loads(json.dumps(state)))
        assert self.memory.snapshot_state() == state
        if self.trial is not None:
            before = self.trial.snapshot()
            self.trial = EvidenceTrial.restore(json.loads(json.dumps(before)))
            assert self.trial.snapshot() == before

    @precondition(lambda self: bool(self.live()))
    @rule()
    def remember(self):
        cid = self.live()[0]
        self.memory.archive_unit(cid, self.rt.scheduler.cells[cid].checkpoint(),
                                 ['work'], self.now, 'stateful-evidence')
        self.memory.recall(['work'], self.now)
        self.memory.evict(self.now)

    @rule(polls=st.integers(1, 8))
    def inspect(self, polls):
        before = self.semantic_state()
        seq = self.rt.store.db.execute('SELECT MAX(seq) FROM events').fetchone()[0]
        for _ in range(polls):
            self.memory.summary(self.now)
            self.router.block(self)
            for cell in self.rt.scheduler.cells.values():
                cell.checkpoint()
        assert self.semantic_state() == before
        assert self.rt.store.db.execute('SELECT MAX(seq) FROM events').fetchone()[0] == seq

    def semantic_state(self):
        return digest({'cells': {c: x.checkpoint() for c, x in
                                 self.rt.scheduler.cells.items()},
                       'heap': self.rt.scheduler._heap,
                       'rng': self.rt.scheduler.sunlight.rng.getstate(),
                       'memory': self.memory.snapshot_state(),
                       'routing': self.router.snapshot_state()})

    @invariant()
    def cross_system_invariants(self):
        sch = self.rt.scheduler
        active = {c for c, state in self.states.items() if state == 'active'}
        assert set(sch.cells) == active
        queued = [cid for _, _, cid in sch._heap]
        assert set(queued) == active and len(queued) == len(active)
        assert all(a in active and b in active for a, b in sch.edges)
        assert all(set(owners) <= active for owners in self.router.owners.values())
        assert all(set(p['new']) <= active and set(p['prev']) <= active
                   for p in self.router.pending)
        if self.trial is not None:
            assert all(len(v) <= self.trial.required for v in self.trial.samples.values())
            if self.trial.status == 'pending':
                assert set(self.trial.participants) <= active
        budget = self.rt.store.get('budget', self.rt.budget_id)
        holds = self.rt.store.find('holding')
        outstanding = sum(h['remaining'].get('ticks', 0) for h in holds
                          if h['state'] == 'HELD')
        assert budget['available']['ticks'] + budget['spent']['ticks'] + outstanding == 10000
        assert outstanding == 0
        assert all(c.state.get('count', 0) >= 0 for c in sch.cells.values())
        self.rt.store.verify()

    def teardown(self):
        self.rt.store.close()
        self.tmp.cleanup()


TestOrganismStateMachine = OrganismMachine.TestCase
TestOrganismStateMachine.settings = settings(
    max_examples=int(os.environ.get('BRAINOS_STATEFUL_EXAMPLES', '100')),
    stateful_step_count=50, deadline=None, derandomize=True)
