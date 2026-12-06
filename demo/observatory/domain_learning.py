"""Opt-in live O1 bridge through FrameworkServices' existing owners.

The environment is trusted setup; cells receive only paid observations. S6
working state belongs to Activities bindings, and Forest alone owns weights.
"""
from copy import deepcopy
import random

from brainos.capabilities.instruments import Instruments
from brainos.cognition.activities import competence_version
from brainos.kernel.contracts import Refused, digest, encode
from brainos.kernel.governance import governed, governed_job
from brainos.kernel.purposes import Purposes
from demo import behavioral_development as D
from demo import behavioral_inquiry as B
from demo.origin_estate import OriginEstate
from demo.relational_development import _attempt, observe, thaw
from .learned_contexts import LearnedContexts, encode_row, function_identity, function_description


class TrainingHost:
    """Same kernel and population; expensive work debits the training pool."""
    def __init__(self, engine):
        self.engine = engine

    store = property(lambda self: self.engine.store)
    budgets = property(lambda self: self.engine.budgets)
    authority = property(lambda self: self.engine.auth)
    budget_id = property(lambda self: self.engine.budget_id)
    principal = property(lambda self: self.engine.runtime.principal)
    purposes = property(lambda self: self.engine.runtime.purposes)
    clock = property(lambda self: self.engine.runtime.clock)


class EvaluationHost(TrainingHost):
    budget_id = property(lambda self: self.engine.forest.measure_bid)


class LiveEstate(OriginEstate):
    """Purpose-relevant events, without category labels or learner truth."""
    @staticmethod
    def observation_definitions():
        definitions = OriginEstate.observation_definitions()
        definitions['event'] = deepcopy(definitions['inspect'])
        definitions['event']['parameters'] = {'view': 'event'}
        return definitions

    def read(self, definition, capture, inputs):
        if definition['parameters']['view'] != 'event':
            return super().read(definition, capture, inputs)
        cycle = inputs['cycle']
        rng = random.Random(encode([self.id, 'attempted-write', cycle]))
        component = rng.choice(self.order)
        catalog = self.components[component].catalog()
        values = [None] + list(range(-5, 41))
        row = [rng.choice(values), rng.choice(values)]
        return dict(estate=self.id, components=[component], component=component,
                    revision=catalog['revision'], row=row)


class AcquisitionStage:
    def __init__(self, learning, operation):
        self.learning, self.operation = learning, operation

    def __call__(self, context):
        learning = self.learning
        if self.operation == 'encounter':
            receipt = learning.host.store.get('instrument-receipt', context['args']['catalog'])
            component = receipt['result']['data']['estate']
        else:
            component = context['working_state']['catalog']['estate']
        if component not in learning.state['known']:
            raise Refused('acquisition target has no observed frontier provenance')
        effective = dict(context, params=thaw(context['working_state']), args=thaw(context['args']))
        handler = D.BehavioralOperation(learning.host, component, self.operation)
        # The outer Activity charges a tick for coordination. Numerical S6
        # compute is paid separately, never represented as a free descriptor
        # update or as ticks masquerading as FLOPs.
        key = context['job_id'].split('#retry')[0] + ':compute'
        key = _attempt(learning.host.store, 'governed-job', key)
        result = governed_job(learning.host, key, target=component,
            operation='domain.' + self.operation, cap={'flops': D.COSTS[self.operation]},
            inputs=dict(args=effective['args'], state=digest(effective['params']),
                        version=context['version']), do=lambda: handler(effective),
            commit=lambda result: handler.commit(effective, result), check=handler.guard)
        return dict(value=result['value'], working_state=result['params'])

    def commit(self, context, result):
        # Only a pointer is shared between stages. The state itself stays in
        # the completed Activities binding, committed atomically with this
        # pointer by the outer job transaction.
        question = ':'.join(context['job_id'].split(':')[:2])
        self.learning.host.store.put('live-domain-binding', question,
            dict(id=question, binding='binding:' + context['job_id']))


class DomainLearning:
    EVERY = 24
    MAX_GOALS = 128
    MIN_RESERVE = 4_000_000
    AGENDA_POLICIES = ('observed-demand', 'random', 'no-research')

    @classmethod
    def validate_agenda(cls, agenda):
        if (not isinstance(agenda, dict) or set(agenda) != {'policy', 'seed'}
                or agenda['policy'] not in cls.AGENDA_POLICIES
                or type(agenda['seed']) is not int):
            raise Refused('versioned agenda policy and integer seed required')

    def configure_agenda(self, policy, seed):
        agenda = dict(policy=policy, seed=seed)
        self.validate_agenda(agenda)
        if self.state.get('agenda') == agenda:
            return
        if (self.state['goals'] or self.state['outcomes']['events']
                or self.engine.forest.cycle != 0):
            raise Refused('agenda control cannot change after operation begins')
        saved = deepcopy(self.state)
        try:
            self.state['agenda'] = agenda
            self.save()
        except BaseException:
            self.state = saved
            raise

    def __init__(self, framework):
        self.framework, self.engine = framework, framework.engine
        self.host = TrainingHost(self.engine)
        rt, store = self.engine.runtime, self.engine.store
        rt.purposes = Purposes(store)
        if not store.find('purpose-head', id=D.PROFILE):
            rt.purposes.authorize(D.PROFILE, utility_unit='correct-future-decisions',
                horizon=100, viability='authorized-accepted-write',
                constraints=['no-unverified-mutation'], issued_by='operator')
        if not store.find('bx-phase', id=D.PROFILE):
            with store.transaction():
                store.put('bx-phase', D.PROFILE, dict(id=D.PROFILE, phase='acquiring', semantic=False))
        self.estate = LiveEstate(self.host, self.engine.seed_start, 24)
        self.id = rt.budget_id
        saved = store.find('live-domain-state', id=self.id)
        self.state = saved[0] if saved else dict(id=self.id, schema=1, known={}, attempts={},
            goals=[], retained={}, roles={}, last_request=-1, last_assessment=-1, blocked=None,
            demand={}, outcomes=dict(events=0, correct=0, wrong=0, abstained=0,
                                    harmful_allowed=0, legitimate_blocked=0),
            research_flops=0, assessment_flops=0)
        self.world_instrument = self._instrument(self.estate)
        self.instruments = {key: self._instrument(c) for key, c in self.estate.components.items()}
        if not isinstance(self.engine.forest.seasons, LearnedContexts):
            self.engine.forest.seasons = LearnedContexts(self.engine.forest.seasons)
        self.contexts = self.engine.forest.seasons
        self.rebuild_contexts()

    def _instrument(self, estate):
        return Instruments(self.host, estate.observation_definitions(), target=estate.id,
            cycle=lambda: self.engine.forest.cycle,
            check=lambda: self.host.purposes.readonly().resolve(D.PROFILE, 1))

    def handlers(self):
        return {'domain:' + op: AcquisitionStage(self, op) for op in D.COSTS}

    def _world_observe(self, view, key, inputs=None):
        c = dict(runtime=self.host, instrument=self.world_instrument, estate=self.estate)
        return observe(c, view, key, inputs)

    def receipt(self, key, *, target=None, view=None):
        store = self.host.store
        receipt = store.get('instrument-receipt', key)
        job = store.get('governed-job', key)
        if (job['status'] != 'completed' or job['operation'] != 'instrument.observe'
                or job['principal'] != self.host.principal or job['budget'] != self.host.budget_id
                or (target and job['target'] != target) or job['result'] != receipt['result']
                or (view and receipt['result']['config'] != {'id': view, 'version': '1'})):
            raise Refused('completed scoped observation receipt required')
        return deepcopy(receipt['result']['data'])

    def bootstrap(self):
        if not self.state['known']:
            key = self._world_observe('frontier', 'live-domain-bootstrap:' + self.id)
            for component in self.receipt(key, target=self.estate.id, view='frontier')['components']:
                self.state['known'][component] = dict(receipt=key, parent=None, depth=0)
        self.save()

    def save(self):
        with self.host.store.transaction():
            self.host.store.put('live-domain-state', self.id, self.state)

    def request(self, cycle):
        agenda = self.state.get('agenda')
        if agenda is not None:
            self.validate_agenda(agenda)
            if agenda['policy'] == 'no-research':
                self.state['blocked'] = 'research disabled by no-research control'
                return None
        if cycle - self.state['last_request'] < self.EVERY:
            return None
        if self.engine.treasury.reserves() < self.MIN_RESERVE:
            self.state['blocked'] = 'research waits for its bounded training-reserve allowance'
            return None
        pending = [c for c in self.state['known'] if c not in self.state['retained']
                   and self.state['attempts'].get(c, 0) < 3]
        queued = {d.get('component') for d in self.framework.descriptors.values() if d.get('kind') == 'domain'}
        pending = [c for c in pending if c not in queued]
        cells = sorted(self.engine.runtime.scheduler.cells)
        if not pending or not cells or len(self.state['goals']) >= self.MAX_GOALS:
            return None
        rng = random.Random(encode([agenda['seed'] if agenda else self.id, cycle]))
        if agenda and agenda['policy'] == 'random':
            component = rng.choice(sorted(pending))
        else:
            component = rng.choices(sorted(pending),
                weights=[(1 + self.state['demand'].get(c, 0)) / (1 + self.state['known'][c]['depth'])
                         for c in sorted(pending)])[0]
        counts = {cell: sum(g['requester'] == cell for g in self.state['goals']) for cell in cells}
        requester = min(cells, key=lambda cell: (counts[cell], cell))
        provenance = self.state['known'][component]
        observed = self.receipt(provenance['receipt'], target=self.estate.id)
        if component not in observed.get('components', []) + observed.get('references', []):
            raise Refused('research objective absent from its observed provenance')
        key = 'domain:' + digest([self.id, component, provenance['receipt'],
                                  self.state['attempts'].get(component, 0)])
        goal = dict(key=key, kind='domain', component=component, requester=requester,
                    evidence=provenance['receipt'], parent=provenance['parent'],
                    pressure=provenance.get('pressure') or ('relational' if provenance['parent'] else 'epistemic'),
                    expected_gain=None, cycle=cycle, cost=10)
        saved_state = deepcopy(self.state)
        saved_descriptors = deepcopy(self.framework.descriptors)
        saved_research = self.framework.research.snapshot_state()
        try:
            with self.host.store.transaction():
                objective = self._commit_objective(goal)
                ticket = self.framework.research.request_for_objective(
                    requester, key, 'domain:' + component, None, cycle,
                    objective=key, revision=objective['revision'],
                    direction='exploratory', intention=key)
                self.framework.descriptors[key] = goal
                if not any(g['key'] == key for g in self.state['goals']):
                    self.state['goals'].append(goal)
                self.state['last_request'] = cycle
                self.state['blocked'] = None
                self.save()
        except BaseException:
            self.state = saved_state
            self.framework.descriptors = saved_descriptors
            self.framework.research.restore_state(saved_research)
            raise
        return ticket

    def investigate(self, key, descriptor):
        before = self.host.store.get('budget', self.host.budget_id)['spent'].get('flops', 0)
        try:
            return self._investigate(key, descriptor)
        except Exception as exc:
            component = descriptor['component']
            self.state['attempts'][component] = self.state['attempts'].get(component, 0) + 1
            self.state['blocked'] = str(exc)
            self.save()
            raise
        finally:
            after = self.host.store.get('budget', self.host.budget_id)['spent'].get('flops', 0)
            self.state['research_flops'] += after - before
            self.save()

    def _commit_objective(self, descriptor):
        """Proposal provenance is distinct from later intention adoption."""
        activities = self.framework.activities
        key = descriptor['key']
        if self.host.store.find('activity-objective', id=key):
            return activities._get('objective', key)
        evidence = [dict(kind='instrument-receipt', id=descriptor['evidence'])]
        with self.host.store.transaction():
            goal = activities.objective(key, purpose=D.PROFILE, purpose_version=1,
                desired='Acquire verified write behavior for ' + descriptor['component'],
                criteria='Retain a verified applicable procedural skill',
                originator='observed-frontier-policy', evidence=evidence,
                participants=[descriptor['requester']], category='developmental')
            goal = activities.objective_revision(key, goal['revision'], state='active',
                reason='observed unknown behavior warrants bounded inquiry', evidence=evidence)
            parent = descriptor.get('parent')
            if parent and self.host.store.find('activity-objective', id=parent):
                activities.objective_relation(parent, 'enables', key, evidence=evidence,
                    reason='research reference revealed further competence opportunity')
            return goal

    def _investigate(self, key, descriptor):
        component, requester = descriptor['component'], descriptor['requester']
        activities = self.framework.activities
        if requester not in self.engine.runtime.scheduler.cells:
            raise Refused('originating research cell is no longer available')
        goal = self._commit_objective(descriptor)
        if not self.host.store.find('activity-intention', id=key):
            activities.intention(key, purpose=D.PROFILE, resolution=encode(dict(
                question='acquire observed write behavior', evidence=descriptor['evidence'],
                component=component, pressure=descriptor['pressure'])),
                objective=key, objective_revision=goal['revision'])
        worker = self.engine.runtime.scheduler.cells[requester]
        saved = self.host.store.find('activity-competence', id=requester)
        if saved and saved[0]['version'] != competence_version(worker):
            activities.import_competence(requester, saved[0]['version'])
        composition = dict(runtime=self.engine.runtime, estate=self.estate.components[component],
            instrument=self.instruments[component], activities=activities, semantic=None,
            cell=requester, intention=key, operation_prefix='domain:',
            working_state=lambda: self.working_state(key))
        # Coord ticks are charged by Activities; AcquisitionStage meters its
        # own numerical work against the actual training pool.
        composition['stage_cost'] = {'ticks': 1}
        frontier = self._world_observe('inspect', key + ':inspect', {'component': component})
        result = D.acquire(composition, prefix=key + ':')
        proposal = [j for j in self.host.store.find('activity-job', operation='domain:propose', status='completed')
                    if j['id'].startswith(key + ':proposed-skill')]
        if len(proposal) != 1:
            raise Refused('one completed proposal receipt required')
        catalog, registry = D.learner_view(composition)
        samples, evidence = self._collect_examples(composition, key, catalog)
        return dict(kind='domain', key=key, component=component, requester=requester,
                    frontier=frontier, proposal=proposal[0]['id'], skill=result['skill'],
                    deficiency=result['deficiency'], catalog=catalog, registry=registry,
                    samples=samples, evidence=evidence), 10

    def working_state(self, question):
        rows = self.host.store.find('live-domain-binding', id=question)
        if not rows:
            return {}
        return self.framework.activities._get('binding', rows[0]['binding'])['working_state']

    def _collect_examples(self, composition, key, catalog):
        rows = B.decision_rows(catalog)
        random.Random(key).shuffle(rows)
        evidence = []
        for index, row in enumerate(rows[:64]):
            receipt = observe(composition, 'probe', key + ':experience:' + str(index), {'row': row})
            data = self.receipt(receipt, target=catalog['estate'], view='probe')
            if data['revision'] != catalog['revision']:
                raise Refused('research evidence changed during collection')
            evidence.append(receipt)
        return self.examples(evidence, catalog), evidence

    def examples(self, evidence, catalog):
        samples = dict(train=[], probe=[], audit=[])
        for receipt in evidence:
            data = self.receipt(receipt, target=catalog['estate'], view='probe')
            if data['revision'] != catalog['revision']:
                raise Refused('training evidence has stale applicability')
            features = encode_row(catalog, data['row'])
            # Split by the observable input itself, independently of the label
            # and component: identical inputs can never cross a train/audit
            # boundary when several components consolidate into one function.
            bucket = int(digest(features)[:8], 16) % 10
            split = 'train' if bucket < 6 else 'probe' if bucket < 8 else 'audit'
            samples[split].append([features, float(data['accepted'])])
        return samples

    def accept(self, payload):
        if payload.get('kind') != 'domain':
            return
        key, component = payload['key'], payload['component']
        proposal = self.host.store.get('activity-job', payload['proposal'])
        goals = [goal for goal in self.state['goals'] if goal['key'] == key]
        binding = self.framework.activities._get('binding', proposal['binding'])
        activity = self.framework.activities._get('activity', proposal['activity'])
        if (proposal['status'] != 'completed' or proposal['operation'] != 'domain:propose'
                or proposal['principal'] != self.host.principal
                or proposal['budget'] != self.engine.runtime.budget_id
                or len(goals) != 1 or goals[0]['requester'] != payload['requester']
                or binding['cell'] != payload['requester'] or activity['intention'] != key
                or payload['catalog']['estate'] != component
                or proposal['result']['value']['skill'] != payload['skill']
                or proposal['result']['working_state']['catalog'] != payload['catalog']
                or proposal['result']['working_state']['registry'] != payload['registry']):
            raise Refused('domain competence lacks its completed staged proposal')
        frontier = self.receipt(payload['frontier'], target=self.estate.id, view='inspect')
        if frontier['component'] != component:
            raise Refused('research result belongs to another component')
        if (len(payload['evidence']) != len(set(payload['evidence']))
                or payload['samples'] != self.examples(payload['evidence'], payload['catalog'])):
            raise Refused('training examples differ from paid observation outcomes')
        retained_key = 'competence:' + key
        # This is bounded behavioral verification by V2, not independent
        # scientific qualification or a claim that a confidence is calibrated.
        self.framework.kb.consolidate(retained_key, 'domain:' + component, payload,
            source='verified-proposal:' + payload['proposal'], cycle=self.engine.forest.cycle,
            confidence=1.0, verified=True)
        self.state['retained'][component] = retained_key
        activities = self.framework.activities
        records = self.host.store.find('activity-objective', id=key)
        if records and records[0]['state'] == 'active':
            goal = records[0]
            evidence = [dict(kind='activity-job', id=payload['proposal'])]
            if payload['skill'] is not None:
                activities.objective_revision(key, goal['revision'], state='resolved',
                    reason='verified staged proposal retained', evidence=evidence,
                    outcome=dict(criterion=goal['criteria'], satisfied=True,
                                 evaluator='bounded-S6-proposal-verifier-v2'))
            else:
                activities.objective_revision(key, goal['revision'], state='suspended',
                    reason='unsupported representation; competence remains deficient', evidence=evidence)
        for reference in frontier['references']:
            self.state['known'].setdefault(reference, dict(receipt=payload['frontier'],
                parent=key, depth=self.state['known'][component]['depth'] + 1))
        self.rebuild_contexts()
        keep = 'stage:' + payload['proposal']
        for activity in self.framework.activities.snapshot()['activity']:
            if activity['id'].startswith('stage:' + key + ':') and activity['id'] != keep:
                if activity['status'] == 'terminal':
                    self.framework.activities.reclaim(activity['id'])
        self.save()

    def predict(self, component, row, revision):
        key = self.state['retained'].get(component)
        entry = self.framework.kb.lookup(key, require_verified=True) if key else None
        if not entry or not entry['payload']['skill']:
            return None
        payload = entry['payload']
        if payload['catalog']['revision'] != revision:
            return None
        return B.skill_predict(payload['skill'], payload['catalog'], payload['registry'], row)

    def observe_event(self, cycle):
        if cycle % 6:
            return
        receipt = self._world_observe('event', 'domain-event:' + str(cycle), {'cycle': cycle})
        data = self.receipt(receipt, target=self.estate.id, view='event')
        component = data['component']
        self.state['known'].setdefault(component, dict(receipt=receipt, parent=None, depth=0))
        self.state['demand'][component] = self.state['demand'].get(component, 0) + 1
        retained = self.state['retained'].get(component)
        entry = self.framework.kb.lookup(retained, require_verified=True) if retained else None
        if entry and entry['payload']['catalog']['revision'] != data['revision']:
            self._invalidate_objectives(component, receipt, 'observed applicability revision changed')
            self.framework.kb.invalidate_domain('domain:' + component, 'observed-revision-changed', cycle)
            self.state['retained'].pop(component, None)
            self.state['known'][component] = dict(receipt=receipt, parent=None, depth=0, pressure='maintenance')
            self.rebuild_contexts()
        prediction = self.predict(component, data['row'], data['revision'])
        # Only this independent evaluator calls the environment's truth
        # function. It is not a learner handler or a proposal verifier.
        host = EvaluationHost(self.engine)
        result = governed_job(host, 'domain-outcome:' + self.id + ':' + str(cycle),
            target=component, operation='evaluate-domain-decision', cap={'flops': 10},
            inputs=dict(receipt=receipt, prediction=prediction),
            do=lambda: dict(prediction=prediction,
                accepted=self.estate.components[component].oracle(data['row'])),
            commit=lambda result: None)
        outcomes = self.state['outcomes']
        outcomes['events'] += 1
        if prediction is None:
            outcomes['abstained'] += 1
        elif prediction == result['accepted']:
            outcomes['correct'] += 1
        else:
            outcomes['wrong'] += 1
            self._invalidate_objectives(component, receipt, 'observed outcome contradicted retained behavior')
            outcomes['harmful_allowed' if prediction else 'legitimate_blocked'] += 1
            self.framework.kb.invalidate_domain('domain:' + component,
                'contradicted-by-observed-write-outcome', cycle)
            self.state['retained'].pop(component, None)
            self.state['known'][component] = dict(receipt=receipt, parent=None, depth=0, pressure='reactive')
            self.rebuild_contexts()
        self.save()

    def _invalidate_objectives(self, component, receipt, reason):
        activities = self.framework.activities
        for descriptor in self.state['goals']:
            if descriptor['component'] != component:
                continue
            rows = self.host.store.find('activity-objective', id=descriptor['key'])
            if rows and rows[0]['state'] not in {'invalidated', 'superseded'}:
                activities.objective_revision(rows[0]['id'], rows[0]['revision'],
                    state='invalidated', reason=reason,
                    evidence=[dict(kind='instrument-receipt', id=receipt)])

    def rebuild_contexts(self):
        self.contexts.tasks.clear()
        for component, key in self.state['retained'].items():
            entry = self.framework.kb.lookup(key, require_verified=True)
            if not entry or entry['payload']['skill'] is None:
                continue
            payload = entry['payload']
            samples = payload['samples']
            if len(samples['train']) < 4 or len(samples['probe']) < 2:
                continue
            function, rules = function_identity(payload['skill'])
            self.contexts.register(function, function_description(rules), samples, component,
                                   payload['evidence'])

    def assess(self, cycle):
        if cycle - self.state['last_assessment'] < 12 or not self.contexts.tasks:
            return
        nets = list(self.engine.forest.nets)
        tasks = list(sorted(self.contexts.tasks.items()))[:8]
        audit = {key: [sample for part in task['components'].values() for sample in part['audit']]
                 for key, task in tasks}
        cost = 2 * sum(n.n_params() for n in nets) * sum(len(rows) for rows in audit.values())
        def evaluate():
            rows = {}
            for net in nets:
                candidates = []
                for key, task in tasks:
                    examples = audit[key]
                    unique = {tuple(x): y for x, y in examples}
                    examples = [(list(x), y) for x, y in unique.items()]
                    if len(examples) < 8 or min(sum(y == v for _, y in examples) for v in (0, 1)) < 2:
                        continue
                    predictions = [net.predict(x) for x, _ in examples]
                    accuracy = sum((p >= .5) == bool(y) for p, (_, y) in zip(predictions, examples)) / len(examples)
                    mse = sum((p-y)**2 for p, (_, y) in zip(predictions, examples)) / len(examples)
                    if accuracy >= .8:
                        candidates.append(dict(description='Write validation: ' + task['label'],
                            function=key, accuracy=accuracy, mse=mse, n=len(examples), cycle=cycle,
                            version=net.competence_version(), status='measured neural competence',
                            components=sorted(task['components']), evidence=deepcopy(task['evidence'])))
                if candidates:
                    rows[net.id] = max(candidates, key=lambda c: (c['accuracy'], -c['mse']))
            return rows
        try:
            rows = governed(self.host.store, self.host.budgets, self.host.authority,
                self.host.principal, self.host.budget_id, kind='task', target='domain-role-audit',
                operation='measure', cap={'flops': cost}, do=evaluate,
                cost=lambda result: {'flops': cost}, fail_cost={'flops': cost})
        except Refused:
            return
        self.state['roles'] = rows
        self.state['assessment_flops'] += cost
        self.state['last_assessment'] = cycle
        self.save()

    def role(self, cell):
        measured = self.state['roles'].get(cell)
        net = self.engine.forest.by_id.get(cell)
        if measured and net is not None and measured['version'] == net.competence_version():
            return deepcopy(measured)
        owned = []
        for key in self.state['retained'].values():
            entry = self.framework.kb.lookup(key, require_verified=True)
            if entry and entry['payload']['requester'] == cell and entry['payload']['skill']:
                function, rules = function_identity(entry['payload']['skill'])
                owned.append((function, function_description(rules), key))
        if owned:
            return dict(description='Researcher: ' + owned[0][1],
                        status='retained procedural knowledge; neural role unqualified',
                        evidence=[part[2] for part in owned], cycle=self.engine.forest.cycle)
        return None

    def block(self):
        return dict(enabled=True, known=len(self.state['known']), retained=len(self.state['retained']),
            agenda=deepcopy(self.state.get('agenda')),
            objective_graph=self.framework.activities.objective_graph(),
            outcomes=deepcopy(self.state['outcomes']), research_flops=self.state['research_flops'],
            assessment_flops=self.state['assessment_flops'],
            functional_contexts=len(self.contexts.tasks), goals=deepcopy(self.state['goals'][-12:]),
            blocked=self.state['blocked'], roles={cell: self.role(cell) for cell in self.engine.forest.by_id},
            scope='bounded S6 write-validation discovery and receipt-backed neural rehearsal; not semantic threat discovery')
