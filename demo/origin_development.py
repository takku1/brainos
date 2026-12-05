"""Opt-in O1 engineering slice: one learner, research-derived frontier.

Reuses the V2 acquisition driver unchanged. Does not replace the Observatory,
claim neural development, or qualify the complete O1/O3 scientific gates.
"""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import random

from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from brainos.cognition.epistemic import KnowledgeBase, ResearchService
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused, digest, encode
from brainos.kernel.purposes import Purposes
from demo import behavioral_development as D
from demo import behavioral_inquiry as B
from demo.origin_estate import OriginEstate
from demo.relational_development import _has_budget


class OriginOperation:
    """Route receipt-backed V2 stages on the same generalist cell."""
    def __init__(self, runtime, operation):
        self.runtime, self.operation = runtime, operation

    def _handler(self, context):
        if self.operation == 'encounter':
            receipt = context['args']['catalog']
            estate = self.runtime.store.get('instrument-receipt', receipt)['result']['data']['estate']
        else:
            estate = context['params']['origin_component']
        return D.BehavioralOperation(self.runtime, estate, self.operation), estate

    def __call__(self, context):
        handler, estate = self._handler(context)
        result = handler(context)
        result['params']['origin_component'] = estate
        return result

    def commit(self, context, result):
        handler, estate = self._handler(context)
        if result['params']['origin_component'] != estate:
            raise Refused('component changed before publication')
        handler.commit(context, result)


class OriginApplication:
    """Bounded experiment composition. Existing owners retain execution/state."""
    def __init__(self, path, *, seed=1, components=6, budget=400_000_000,
                 strategy='exploratory', resume=None):
        if strategy not in ('exploratory', 'random', 'no-research'):
            raise Refused('unknown agenda control')
        if resume is None and _has_budget(path):
            raise Refused('existing application requires its budget identity')
        self.runtime = Runtime(path, **({'resume_budget_id': resume} if resume else
                                       {'capacity': {'flops': budget}}))
        try:
            self._open(seed, components, strategy)
        except BaseException:
            self.runtime.close()
            raise

    def _open(self, seed, components, strategy):
        rt = self.runtime
        self.profile = dict(seed=seed, components=components, strategy=strategy, schema=1)
        profiles = rt.store.find('origin-profile', id='application')
        if profiles and profiles[0]['profile'] != self.profile:
            raise Refused('origin profile differs from retained application')
        if not profiles:
            with rt.store.transaction():
                rt.store.put('origin-profile', 'application', dict(id='application', profile=self.profile))
        self.estate = OriginEstate(rt, seed, components)
        saved = rt.store.find('origin-state', id=self.estate.id)
        if saved:
            self.state = saved[0]
            if self.state['profile'] != self.profile:
                raise Refused('origin profile differs from retained application')
        else:
            self.state = dict(id=self.estate.id, profile=self.profile, cycle=0,
                              known={}, attempted=[], goals=[])
        rt.purposes = Purposes(rt.store)
        if not rt.store.find('purpose-head', id=D.PROFILE):
            rt.purposes.authorize(D.PROFILE, utility_unit='correct-future-decisions',
                horizon=100, viability='authorized-accepted-write',
                constraints=['no-unverified-mutation'], issued_by='operator')
        if not rt.store.find('bx-phase', id=D.PROFILE):
            with rt.store.transaction():
                rt.store.put('bx-phase', D.PROFILE, dict(id=D.PROFILE, phase='acquiring', semantic=False))

        def guard():
            rt.purposes.readonly().resolve(D.PROFILE, 1)

        self.instrument = Instruments(rt, self.estate.observation_definitions(),
                                     target=self.estate.id, cycle=lambda: 0, check=guard)
        self.instruments = {key: Instruments(rt, component.observation_definitions(),
            target=key, cycle=lambda: 0, check=guard) for key, component in self.estate.components.items()}
        rt.scheduler.add_cell(Cell('learner', 1))
        self.activities = rt.open_activities(
            {op: OriginOperation(rt, op) for op in D.COSTS}, concurrent=True, workers=2)
        self.activities.reconcile()
        if rt.store.find('activity-competence', id='learner'):
            self.activities.attach('learner')
        if not rt.store.find('activity-intention', id='inquiry'):
            self.activities.intention('inquiry', purpose=D.PROFILE,
                                      resolution='discover and retain useful authorized write competence')
        self.kb = KnowledgeBase(rt.store, maintenance_per_cycle=0)
        # An explicit bounded exploratory profile: unknown benefit is None,
        # never a fabricated numeric value. Actual S6 work is metered by its
        # staged jobs; this small cap pays ResearchService coordination only.
        self.research = ResearchService(rt.store, rt.budgets, rt.authority,
            rt.principal, rt.budget_id, self.kb, self._investigate,
            verify=self._verify, capacity=1, cost_cap=10, cost_prior=10,
            voi_gate=False, regulate=False, require_verified=True, researchers=('learner',))
        if 'research' in self.state:
            self.research.restore_state(self.state['research'])
        if not self.state['known']:
            receipt = self._observe('frontier', 'bootstrap')
            data = self._receipt(receipt)
            for key in data['components']:
                self.state['known'][key] = dict(receipt=receipt, parent=None, depth=0)
        self._save()

    def _receipt(self, key):
        store = self.runtime.store
        receipt = store.get('instrument-receipt', key)
        job = store.get('governed-job', key)
        if (job['status'] != 'completed' or job['operation'] != 'instrument.observe'
                or job['principal'] != self.runtime.principal
                or job['budget'] != self.runtime.budget_id or job['target'] != self.estate.id
                or job['result'] != receipt['result']):
            raise Refused('completed authorized frontier observation required')
        return deepcopy(receipt['result']['data'])

    def _observe(self, view, key, inputs=None):
        self.instrument.configure(view, key='configure:' + key)
        self.instrument.observe(key, inputs or {}, self.estate.read)
        return self.instrument._key('observe', key)

    def _composition(self, component):
        if component not in self.state['known']:
            raise Refused('research target has no observed provenance')
        provenance = self._receipt(self.state['known'][component]['receipt'])
        if component not in provenance.get('components', []) + provenance.get('references', []):
            raise Refused('research target absent from its claimed observation')
        return dict(runtime=self.runtime, estate=self.estate.components[component],
                    instrument=self.instruments[component], activities=self.activities,
                    semantic=None, intention=self._question(component))

    def _investigate(self, key, component):
        if key != self._question(component):
            raise Refused('question identity differs from observation')
        composition = self._composition(component)
        prefix = key + ':'
        receipt = self._observe('inspect', prefix + 'inspect', {'component': component})
        result = D.acquire(composition, prefix=prefix)
        catalog, registry = D.learner_view(composition)
        proposed = prefix + 'proposed-skill'
        attempts = self.runtime.store.find('activity-job', operation='propose', status='completed')
        matches = [j for j in attempts if j['id'] == proposed or j['id'].startswith(proposed + '#retry')]
        if len(matches) != 1:
            raise Refused('one completed acquisition proposal required')
        proposed = matches[0]['id']
        return dict(component=component, frontier=receipt, skill=result['skill'],
                    deficiency=result['deficiency'], catalog=catalog, registry=registry,
                    proposal=proposed), 10

    def _verify(self, key, component, payload):
        # Verification here checks source/receipt provenance; V2's rival-cover
        # behavioral checks supply bounded competence evidence. No oracle is
        # called or registered with a learner handler.
        proposal = self.runtime.store.get('activity-job', payload['proposal'])
        if (proposal['status'] != 'completed' or proposal['operation'] != 'propose'
                or proposal['principal'] != self.runtime.principal
                or proposal['budget'] != self.runtime.budget_id
                or payload['component'] != component
                or proposal['result']['value']['skill'] != payload['skill']
                or proposal['result']['params']['catalog'] != payload['catalog']
                or proposal['result']['params']['registry'] != payload['registry']
                or proposal['result']['params']['origin_component'] != component):
            raise Refused('retained competence lacks its completed proposal')
        frontier = self._receipt(payload['frontier'])
        if frontier['component'] != component:
            raise Refused('frontier result does not belong to researched component')
        return 1.0

    def _question(self, component):
        return 'origin-question:' + digest([component, self.state['known'][component]['receipt']])

    def _save(self):
        self.state['research'] = self.research.snapshot_state()
        with self.runtime.store.transaction():
            self.runtime.store.put('origin-state', self.estate.id, self.state)

    def step(self):
        """No incident input: unknown observed properties suffice for research."""
        pending = [c for c in self.state['known'] if c not in self.state['attempted']]
        if self.profile['strategy'] == 'no-research' or not pending:
            return dict(status='idle', known=len(self.state['known']))
        # A breadth preference among unknown opportunities, not a mandatory
        # traversal. This initial lane has no measured purpose-value estimates.
        rng = random.Random(encode([self.profile['seed'], self.state['cycle']]))
        if self.profile['strategy'] == 'random':
            component = rng.choice(sorted(pending))
        else:
            choices = sorted(pending)
            component = rng.choices(choices,
                weights=[1 / (1 + self.state['known'][c]['depth']) for c in choices], k=1)[0]
        question = self._question(component)
        motivation = self.state['known'][component]
        goal = dict(key=question, component=component, pressure='epistemic',
                    expected_gain=None, evidence=motivation['receipt'], parent=motivation['parent'])
        # Journal goal and queue before executing acquisition. A resumed step
        # uses the same question/job keys and completed receipts.
        if not any(g['key'] == question for g in self.state['goals']):
            self.state['goals'].append(goal)
        if not self.runtime.store.find('activity-intention', id=question):
            evidence = [dict(kind='instrument-receipt', id=motivation['receipt'])]
            if not self.runtime.store.find('activity-objective', id=question):
                objective = self.activities.objective(question, purpose=D.PROFILE, purpose_version=1,
                    desired='Acquire verified write behavior for ' + component,
                    criteria='Retain a verified applicable procedural skill',
                    originator='observed-frontier-policy', evidence=evidence,
                    participants=['learner'], category='developmental')
                self.activities.objective_revision(question, objective['revision'], state='active',
                    reason='observed unknown behavior warrants bounded inquiry', evidence=evidence)
                parent = motivation['parent']
                if parent and self.runtime.store.find('activity-objective', id=parent):
                    self.activities.objective_relation(parent, 'enables', question, evidence=evidence,
                        reason='research reference revealed further competence opportunity')
            objective = self.activities._get('objective', question)
            self.activities.intention(question, purpose=D.PROFILE,
                resolution=encode(dict(question='acquire-observed-write-behavior',
                                       component=component, evidence=motivation['receipt'])),
                objective=question, objective_revision=objective['revision'])
        self.research.request('learner', question, component, None, self.state['cycle'],
                              direction='exploratory')
        self._save()
        result = self.research.step(self.state['cycle'])
        for _, key, payload in result['delivered']:
            records = self.runtime.store.find('activity-objective', id=key)
            if records and records[0]['state'] == 'active':
                objective = records[0]
                evidence = [dict(kind='activity-job', id=payload['proposal'])]
                self.activities.objective_revision(key, objective['revision'],
                    state='resolved' if payload['skill'] is not None else 'suspended',
                    reason='verified staged proposal retained' if payload['skill'] is not None
                           else 'unsupported representation', evidence=evidence,
                    outcome=dict(criterion=objective['criteria'], satisfied=True,
                                 evaluator='bounded-S6-proposal-verifier-v2')
                            if payload['skill'] is not None else None)
            frontier = self._receipt(payload['frontier'])
            for reference in frontier['references']:
                self.state['known'].setdefault(reference, dict(receipt=payload['frontier'],
                    parent=key, depth=motivation['depth'] + 1))
            if payload['component'] not in self.state['attempted']:
                self.state['attempted'].append(payload['component'])
        self.state['cycle'] += 1
        self._save()
        return dict(status='researched' if result['served'] else 'unfunded',
                    goal=goal, known=len(self.state['known']))

    def predict(self, component, values):
        """Only retained knowledge; this path has no research/provider access."""
        if component not in self.state['known']:
            return None
        entry = self.kb.lookup(self._question(component), require_verified=True)
        if entry is None or entry['payload']['skill'] is None:
            return None
        payload = entry['payload']
        # An observed revision change makes retained applicability stale.
        if self.estate.components[component].catalog()['revision'] != payload['catalog']['revision']:
            return None
        return B.skill_predict(payload['skill'], payload['catalog'], payload['registry'], values)

    def summary(self):
        return dict(budget_id=self.runtime.budget_id, cycles=self.state['cycle'],
                    known=len(self.state['known']), researched=len(self.state['attempted']),
                    cells=len(self.runtime.scheduler.cells), goals=deepcopy(self.state['goals']),
                    objective_graph=self.activities.objective_graph(),
                    spent=self.runtime.store.get('budget', self.runtime.budget_id)['spent'],
                    scope='O1 reference-frontier engineering slice; scientific qualification open')

    def close(self):
        self.runtime.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--components', type=int, default=6)
    parser.add_argument('--steps', type=int, default=3)
    parser.add_argument('--strategy', choices=('exploratory', 'random', 'no-research'), default='exploratory')
    parser.add_argument('--resume-budget')
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    app = OriginApplication(args.work_dir / 'origin.db', seed=args.seed, components=args.components,
                            strategy=args.strategy, resume=args.resume_budget)
    try:
        for _ in range(args.steps):
            if app.step()['status'] != 'researched':
                break
        print(json.dumps(app.summary(), indent=2))
    finally:
        app.close()


if __name__ == '__main__':
    main()
