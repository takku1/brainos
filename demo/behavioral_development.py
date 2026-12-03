"""S6 adaptive acquisition over behavioural environments (doc 144).

An engineering composition of existing owners, not a production controller:
Runtime, Purposes, Instruments (governed observation views), Activities
(learner stages, durable competence), SemanticProposer (optional, verified
proposals), governed jobs (privileged evaluation, real application).

The learner is never told which strategy suits an environment. Every arm
reads the same views at the same prices. The adaptive driver reads the
cheap declarative views, translates what it can, weights informed
candidates in a frozen design prior, then buys behavioural probes only
while their one-step value exceeds their cost. An empty model set is an
unsupported representation: with semantic access it may request bounded
expression proposals, which enter the model set only as candidates that
all recorded evidence must still support; without it the learner abstains.
"""
from copy import deepcopy
import time

from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from brainos.capabilities.semantic import SemanticProposer
from brainos.cognition.modelset import FiniteModelSet
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused, digest, encode
from brainos.kernel.governance import governed_job
from brainos.kernel.purposes import Purposes
from demo import behavioral_inquiry as B
from demo.behavioral_estate import BehavioralEstate
from demo.relational_development import _attempt, _exists, _has_budget, _stage_job, observe, thaw

PROFILE = 's6-behavioral-1'
COSTS = {'encounter': 40000, 'question': 3000000, 'learn': 20000, 'propose': 20000,
         'reformulate': 60000}
# One stated exchange rate turns declared prices into decision utility: a
# correct future decision is worth DECISION_FLOPS, and each decision row is
# expected to recur EXPECTED_USES times over the retained skill's life. An
# inquiry probe costs its selection, observation and update. Chosen on
# development families only and frozen with the protocol (doc 144).
DECISION_FLOPS = 1_000_000
EXPECTED_USES = 10
PROBE_COST = (3_000_000 + 20_000 + 4 + 2) / (DECISION_FLOPS * EXPECTED_USES)
MAX_PROBES = 16
SEMANTIC_ROUNDS = 2
VERIFY_ROUNDS, VERIFY_PROBES = 2, 6
DECLARATIVE_VIEWS = ('catalog', 'schema', 'docs')

E_GUIDE = ('Rules are JSON expressions. A write is accepted unless the rule is false; '
           'any comparison with null is unknown, which does not reject. Operators: '
           '{"and":[..]}, {"or":[..]}, {"not":e}, {"implies":[a,b]}, '
           '{"cmp":["<|<=|==|!=|>=|>",t,t]}, {"null":t}, {"true":true}, '
           '{"in":[[t..],{"source":[cols]}|{"target":[cols]}|{"registry":true}]}, '
           '{"count_lt":{"column":0|1,"limit":k}} (fewer than k target rows share that value). '
           'Terms: {"col":0|1}, {"const":n}, {"add":[t,t]}, {"sub":[t,t]}, {"mul":[t,t]}, '
           '{"mod":[t,n]}.')


def restore(state):
    setup = state['setup']
    models = FiniteModelSet(setup['candidates'], predict=B.predict,
                            configurations=setup['configurations'], max_evidence=setup['max_evidence'])
    models.restore_state(state)
    return models


class BehavioralOperation:
    """Learner data-processing handlers; Activities owns their state and budget."""
    def __init__(self, runtime, estate_id, operation):
        self.runtime, self.estate_id, self.operation = runtime, estate_id, operation

    def guard(self):
        self.runtime.purposes.readonly().resolve(PROFILE, 1)
        return self.runtime.store.get('bx-phase', PROFILE)['phase']

    def observation(self, key, view):
        rt = self.runtime
        receipt = rt.store.get('instrument-receipt', key)
        admitted = rt.store.get('governed-job', key)
        if (admitted['status'] != 'completed' or admitted['principal'] != rt.principal
                or admitted['budget'] != rt.budget_id or admitted['operation'] != 'instrument.observe'
                or admitted['target'] != self.estate_id or admitted['result'] != receipt['result']
                or receipt['result']['config'] != {'id': view, 'version': '1'}):
            raise Refused('actual completed observation receipt required')
        data = deepcopy(receipt['result']['data'])
        if data['estate'] != self.estate_id:
            raise Refused('observation estate differs')
        return data

    def semantic(self, key):
        rt = self.runtime
        receipt = rt.store.get('governed-job', key)
        owned = rt.store.get('semantic-proposal', key)
        if (receipt['status'] != 'completed' or receipt['operation'] != 'semantic.propose'
                or receipt['principal'] != rt.principal or receipt['budget'] != rt.budget_id
                or receipt['result'] != {k: v for k, v in owned.items() if k != 'id'}):
            raise Refused('completed semantic proposal receipt required')
        return owned['proposals']

    def __call__(self, context):
        phase = self.guard()
        if phase != 'acquiring':
            raise Refused('learning cannot resume during independent evaluation')
        params, args = thaw(context['params']), thaw(context['args'])
        op = self.operation
        if op == 'encounter':
            catalog = self.observation(args['catalog'], 'catalog')
            schema = self.observation(args['schema'], 'schema')
            docs = self.observation(args['docs'], 'docs')
            registry = (self.observation(args['registry'], 'registry')['registered']
                        if args.get('registry') else None)
            entities, target, source = B.roles(catalog)
            columns, ref_cols = entities[target]['columns'], entities[source]['columns']
            translated, untranslatable = [], 0
            formals = ([schema['constraints']] if schema['constraints'] else []) + \
                [d['formal'] for d in docs['documents']]
            if not args.get('declarations', True):
                formals = []      # structural control: behaviour only
            for formal in formals:
                expr = B.translate(formal, columns, source, ref_cols)
                if expr is None:
                    untranslatable += 1
                else:
                    translated.append(expr)
            informed = [B.candidate({'expr': e}, 'declared')[0] for e in translated]
            if len(translated) > 1:
                informed.append(B.candidate({'expr': {'and': translated[:6]}}, 'declared')[0])
            for rule in args.get('retained') or []:
                try:
                    if 'g1' in rule:
                        B.g1.validate_rule(B._from_role(rule['g1'], source), catalog)
                    else:
                        B.validate_expr(rule['expr'])
                except (Refused, KeyError, TypeError):
                    continue
                informed.append(B.candidate(dict(rule), 'retained')[0])
            models = B.model_set(informed + B.grammar(catalog))
            params.update(catalog=catalog, registry=registry, models=models.snapshot_state(),
                          informed=sorted({c['id'] for c in informed} & set(models.members)),
                          skill=None, docs_text=[d['text'] for d in docs['documents']],
                          schema=schema['constraints'])
            value = dict(hypotheses=len(models.members), informed=len(params['informed']),
                         untranslatable=untranslatable, registry=registry is not None)
        elif op == 'question':
            models = restore(params['models'])
            seen = {encode(e['query']['row']) for e in params['models']['events']}
            rows = [r for r in B.decision_rows(params['catalog']) if encode(r) not in seen]
            if not models.members:
                value = dict(status='unsupported-representation', selected=None)
            elif not rows:
                value = dict(status='no-unobserved-probes', selected=None)
            else:
                value = B.choose_probe(models, params['catalog'], params['registry'], rows,
                                       decisions=B.decision_rows(params['catalog']),
                                       cost=args.get('cost', PROBE_COST),
                                       prior=B.prior_for(models, set(params['informed'])))
        elif op == 'learn':
            models = restore(params['models'])
            data = self.observation(args['receipt'], 'probe')
            if data['revision'] != params['catalog']['revision']:
                raise Refused('probe and catalog revisions differ')
            predicted = B.consensus(models, params['catalog'], params['registry'], data['row']) \
                if models.members else None
            models.update(dict(catalog=params['catalog'], row=data['row'], registry=params['registry']),
                          data['accepted'], config=B.CONFIG, evidence=args['receipt'])
            params['models'] = models.snapshot_state()
            value = dict(members=len(models.members), empty=not models.members,
                         row=data['row'], accepted=data['accepted'], predicted=predicted,
                         contradicted=predicted is not None and predicted != data['accepted'])
        elif op == 'reformulate':
            old = restore(params['models'])
            proposed = []
            for p in self.semantic(args['semantic']):
                payload = p.get('payload') or {}
                if set(payload) != {'expr'}:
                    continue
                try:
                    proposed.append(B.candidate({'expr': B.validate_expr(payload['expr'])}, 'proposed')[0])
                except Refused:
                    continue
            survivors = [old.candidate(m) for m in old.members]
            models = B.model_set(proposed + survivors)
            for event in params['models']['events']:    # all recorded evidence still applies
                models.update(event['query'], event['outcome'], config=event['config'],
                              evidence=event['evidence'])
            params['models'] = models.snapshot_state()
            params['informed'] = sorted({c['id'] for c in proposed} & set(models.members))
            value = dict(proposed=len(proposed), consistent=len(params['informed']),
                         members=len(models.members))
        elif op == 'propose':
            models = restore(params['models'])
            # Unverified competence is not retained: the learner abstains.
            rules = ([models.candidate(m)['payload'] for m in models.members]
                     if args.get('retain', True) else [])
            skill = dict(version=B.VERSION, rules=[dict(id=digest(r), version=B.VERSION, payload=r)
                                                   for r in rules]) if rules else None
            params['skill'] = skill
            value = dict(skill=skill, status='retained' if skill else 'unsupported-representation')
        else:
            raise Refused('unregistered learning operation')
        return dict(value=value, params=params)

    def commit(self, context, result):
        if self.guard() != 'acquiring':
            raise Refused('acquisition phase changed before promotion')


def open_behavioral(path, spec, seed, *, resume=None, pin=None, transport=None):
    if resume is None and _has_budget(path):
        raise Refused('existing composition requires its retained budget identity')
    rt = Runtime(path, **({'resume_budget_id': resume} if resume else
        {'capacity': dict(flops=400_000_000, semantic_calls=4, prompt_tokens=65536,
                          output_tokens=8192)}))
    try:
        estate = BehavioralEstate(rt, spec, seed)
        rt.purposes = Purposes(rt.store)
        if not rt.store.find('purpose-head', id=PROFILE):
            rt.purposes.authorize(PROFILE, utility_unit='correct-future-decisions', horizon=2,
                                  viability='authorized-accepted-write',
                                  constraints=['no-unverified-mutation'], issued_by='operator')
        if not _exists(rt.store, 'bx-phase', PROFILE):
            with rt.store.transaction():
                rt.store.put('bx-phase', PROFILE, dict(id=PROFILE, phase='acquiring',
                                                       semantic=pin is not None))
        phase = rt.store.get('bx-phase', PROFILE)

        def purpose_guard():
            rt.purposes.readonly().resolve(PROFILE, 1)
        instrument = Instruments(rt, estate.observation_definitions(), target=estate.id,
                                 cycle=lambda: 0, check=purpose_guard)
        rt.scheduler.add_cell(Cell('learner', 1))
        handlers = {name: BehavioralOperation(rt, estate.id, name) for name in COSTS}
        semantic = None
        if pin is not None:
            def access():
                purpose_guard()
                return rt.store.get('bx-phase', PROFILE)['phase'] == 'acquiring'
            semantic = SemanticProposer(rt, transport or (lambda request: (_ for _ in ()).throw(
                Refused('no semantic transport configured'))), pin, target='s6-behavioral',
                access=access, max_output_tokens=1536)
            if phase['phase'] != 'acquiring':
                semantic.disable()
            handlers['semantic'] = semantic.activity_handler()
        activities = rt.open_activities(handlers, concurrent=True, workers=2, read_only=('semantic',))
        activities.reconcile()
        store = rt.store
        if not _exists(store, 'activity-intention', 'inquiry'):
            activities.intention('inquiry', purpose=PROFILE, resolution='verified retained competence')
        if _exists(store, 'activity-competence', 'learner'):
            activities.attach('learner')
        if not _exists(store, 'activity-activity', 'learner'):
            activities.activity('learner', 'inquiry')
        if not _exists(store, 'activity-binding', 'learner'):
            activities.bind('learner', 'learner', 'learner')
        return dict(runtime=rt, estate=estate, instrument=instrument, activities=activities,
                    semantic=semantic)
    except BaseException:
        rt.close()
        raise


def stage(c, operation, args=None, key=None, cost=None):
    job = _stage_job(c, operation, args or {}, 'learner', key,
                     cost or {'flops': COSTS.get(operation, 20000)})
    if job['status'] != 'completed':
        raise Refused('stage %s did not complete: %s' % (operation, job.get('reason')))
    return job['result']['value']


def read_views(c, prefix='encounter'):
    """Cheap declarative reads; a component that does not exist is noted."""
    receipts = {v: observe(c, v, prefix + ':' + v) for v in DECLARATIVE_VIEWS}
    try:
        receipts['registry'] = observe(c, 'registry', prefix + ':registry')
    except Refused:
        receipts['registry'] = None
    return receipts


def _semantic_prompt(c, params_view, observations):
    cat = params_view
    entities, target, source = B.roles(cat['catalog'])
    lines = dict(source_rows=entities[source]['rows'][:8], target_rows=entities[target]['rows'][:8],
                 registry=cat['registry'], schema=cat['schema'], docs=cat['docs_text'][:4],
                 observed=[[o['row'], o['accepted']] for o in observations][-24:])
    return encode(lines)


def acquire(c, *, semantic=False, retained=None, max_probes=MAX_PROBES, cost=PROBE_COST, prefix='',
            declarations=True):
    """Bounded adaptive acquisition. Returns skill, trace and strategy record."""
    receipts = read_views(c, prefix + 'encounter')
    enc = stage(c, 'encounter', dict(catalog=receipts['catalog'], schema=receipts['schema'],
                                     docs=receipts['docs'], registry=receipts['registry'],
                                     retained=retained or [], declarations=declarations),
                key=prefix + 'encounter')
    trace, rounds, status = [], 0, 'converged'
    verification, index, asked = [], 0, [0]
    for round_index in range(VERIFY_ROUNDS):
        status, rounds, index = _inquire(c, trace, rounds, index, max_probes, cost, semantic, prefix,
                                         asked)
        if status in ('unsupported-representation',):
            break
        # Independent verification on rows the model set did not choose,
        # drawn from this acquisition's own encounter (stable on replay).
        catalog = c['runtime'].store.get('instrument-receipt', receipts['catalog'])['result']['data']
        contradicted = 0
        for j, values in enumerate(B.verification_rows(catalog, round_index, VERIFY_PROBES)):
            key = '%sverify:%d:%d' % (prefix, round_index, j)
            seen = {encode(t['row']) for t in trace}
            if encode(values) in seen:
                continue
            receipt = observe(c, 'probe', key, dict(row=values))
            learned = stage(c, 'learn', dict(receipt=receipt), key=key + ':learn')
            trace.append(dict(row=values, accepted=learned['accepted'], members=learned['members'],
                              verification=True))
            contradicted += learned['contradicted']
            if learned['empty']:
                break
        verification.append(contradicted)
        if contradicted == 0:
            break
    else:
        status = 'unverified'
    proposal = stage(c, 'propose', dict(retain=status != 'unverified'), key=prefix + 'proposed-skill')
    if proposal['skill'] is None:
        status = 'unsupported-representation' if status != 'unverified' else status
    return dict(skill=proposal['skill'], trace=trace, encounter=enc, status=status,
                semantic_rounds=rounds, verification=verification)


def _inquire(c, trace, rounds, start, max_probes, cost, semantic, prefix, asked):
    """Value-of-information inquiry until no probe is worth its cost.

    Every question is its own stage attempt (``asked`` counts them), so a
    later round never replays an earlier round's answer."""
    index = start
    while index < max_probes:
        q = stage(c, 'question', dict(cost=cost), key='%squestion:%d' % (prefix, asked[0]))
        asked[0] += 1
        if q['selected'] is None:
            if q['status'] == 'unsupported-representation' and semantic and rounds < SEMANTIC_ROUNDS:
                rounds += 1
                if not _reformulate(c, trace, '%ssemantic:%d' % (prefix, rounds)):
                    return 'unsupported-representation', rounds, index
                continue
            return q['status'], rounds, index
        values = q['selected']['row']
        receipt = observe(c, 'probe', '%sprobe:%d' % (prefix, index), dict(row=values))
        learned = stage(c, 'learn', dict(receipt=receipt), key='%slearn:%d' % (prefix, index))
        trace.append(dict(row=values, accepted=learned['accepted'], members=learned['members']))
        index += 1
    return 'probe-budget-exhausted', rounds, index


def _reformulate(c, trace, key):
    """Ask for bounded expression proposals; verified only by evidence."""
    activities, store = c['activities'], c['runtime'].store
    params = c['runtime'].scheduler.cells['learner'].params
    user = _semantic_prompt(c, params, trace)
    system = ('You propose candidate validation rules for an unfamiliar application. '
              'Return up to 4 proposals, kind "hypothesis", payload exactly {"expr": RULE}. '
              + E_GUIDE + ' Every proposal must agree with all observed [row, accepted] pairs. '
              'Columns 0 and 1 are the two written values; source is the reference entity.')
    if len((system + user).encode()) > 4096:
        user = user[:4096 - len(system.encode()) - 8]
    if not _exists(store, 'activity-activity', 'stage:' + key):
        activities.activity('stage:' + key, 'inquiry')
    if not _exists(store, 'activity-binding', 'binding:' + key):
        activities.bind('binding:' + key, 'stage:' + key, 'learner')
    if not _exists(store, 'activity-job', key):
        activities.submit(key, 'binding:' + key, 'semantic', cost={'flops': 1000},
                          args=dict(system=system, user=user))
    outcome = activities.execute(key)
    if outcome['status'] != 'completed':
        return False      # paid, unused proposal; structural state unchanged
    attempt = outcome['result']['value']['provenance']['attempt']
    value = stage(c, 'reformulate', dict(semantic=attempt), key=key + ':reformulate')
    return value['members'] > 0


def close(c):
    rt = c['runtime']
    if c['semantic'] is not None:
        c['semantic'].disable()
    c['activities'].reconcile()
    with rt.store.transaction():
        phase = rt.store.get('bx-phase', PROFILE)
        if phase['phase'] != 'acquiring':
            return
        phase['phase'] = 'evaluating'
        rt.store.put('bx-phase', PROFILE, phase)
        rt.store.event('bx-acquisition-closed', profile=PROFILE)
    c['activities'].handlers.pop('semantic', None)


def learner_view(c):
    """What the learner itself observed (catalog, registry) for applying a skill."""
    params = c['runtime'].scheduler.cells['learner'].params
    return params['catalog'], params['registry']


def evaluate(c, predictor, rows, *, key):
    """Privileged independent evaluation; the learner's predictor never sees truth.

    ``rows`` may be a callable, evaluated only when no completed receipt
    exists: a resumed driver returns the recorded result rather than
    recomputing rows from an environment that has since moved on."""
    rt, estate = c['runtime'], c['estate']
    key = _attempt(rt.store, 'governed-job', key)
    if _exists(rt.store, 'governed-job', key):
        saved = rt.store.get('governed-job', key)
        if saved['status'] == 'completed':
            return saved['result']
    rows = [list(r) for r in (rows() if callable(rows) else rows)]
    def perform():
        start = time.process_time_ns()
        labels = [predictor(r) for r in rows]
        truth = [estate.oracle(r) for r in rows]
        decided = [(l, t) for l, t in zip(labels, truth) if l is not None]
        return dict(cases=len(rows), decided=len(decided),
                    correct=sum(l == t for l, t in decided),
                    errors=sum(l != t for l, t in decided),
                    false_accept=sum(l and not t for l, t in decided),
                    false_reject=sum((not l) and t for l, t in decided),
                    cpu_ns=time.process_time_ns() - start)
    return governed_job(rt, key, target=estate.id, operation='bx.evaluate', cap={'flops': 1000 * len(rows)},
                        inputs=dict(rows=rows), do=perform, commit=lambda r: None)


def reopen(c):
    """Re-enter acquisition after a contradiction (semantic stays closed)."""
    rt = c['runtime']
    with rt.store.transaction():
        phase = rt.store.get('bx-phase', PROFILE)
        if phase['phase'] != 'evaluating':
            return
        phase['phase'] = 'acquiring'
        phase['round'] = phase.get('round', 0) + 1
        rt.store.put('bx-phase', PROFILE, phase)
        rt.store.event('bx-acquisition-reopened', profile=PROFILE)


def operate(c, skill_ref, rows, *, key):
    """Apply the skill to real writes; contradictions are observed, not judged.

    Each write the skill predicts accepted is attempted through the governed
    application; the application's own response is the evidence. Returns
    outcomes and the first contradiction, if any (environmental change).
    """
    estate = c['estate']
    outcomes, contradiction = [], None
    for i, values in enumerate(rows):
        predicted = skill_ref(values)
        if predicted is not True:
            outcomes.append(dict(row=values, predicted=predicted, attempted=False))
            continue
        result = estate.apply('%s:%d' % (key, i), values)
        outcomes.append(dict(row=values, predicted=True, attempted=True, accepted=result['accepted']))
        if not result['accepted'] and contradiction is None:
            contradiction = i
    return outcomes, contradiction
