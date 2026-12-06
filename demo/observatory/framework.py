"""Thin live adapters for source research, skills, reliability and sensing.

Only explicit Engine transitions call advance/request. block() is a pure
projection. No real connector, scientific oracle or fabricated VOI is used.
"""
from copy import deepcopy
import math

from brainos.capabilities.skills import SkillExecutor, SkillRegistry, SkillSpec
from brainos.cognition.activities import competence_version
from brainos.cognition.control import CycleGate
from brainos.cognition.epistemic import KnowledgeBase, ResearchService
from brainos.cognition.reliability import ReliabilityLedger
from brainos.ecology.exchange import Exchange
from brainos.ecology.interoception import band_error, filter_pressure, shadow_price_step
from brainos.kernel.contracts import Refused, digest

import tasks as TSK


class _ExchangeHost:
    """The engine's kernel handles and live training budget, for Exchange.
    Read through properties so a restore that reopens the run is seen."""

    def __init__(self, engine):
        self._e = engine

    store = property(lambda self: self._e.store)
    budgets = property(lambda self: self._e.budgets)
    authority = property(lambda self: self._e.auth)
    budget_id = property(lambda self: self._e.budget_id)
    principal = 'operator'

    def clock(self):
        return float(self._e.runtime.clock())


class FrameworkServices:
    MAX_PENDING = 8
    DELIVERY_TTL = 50          # cycles (the live runtime clock is cycle ticks)
    WORKERS = 4                # concurrent-profile wave bound

    def __init__(self, engine):
        self.engine = engine
        self.gate = CycleGate()
        self.kb = KnowledgeBase(engine.store, maintenance_per_cycle=0, max_entries=64,
                               retention='verified-first')
        self.research = ResearchService(
            engine.store, engine.budgets, engine.auth, 'operator', engine.budget_id,
            self.kb, self._investigate, capacity=1, cost_cap=100_000,
            retrieval_cost=5, voi_gate=False, detect_change=False,
            researchers=('validation-adapter',))
        self.descriptors = {}
        self.recent = []
        self.last_delivery = None
        self.pressure = {'cycle': None, 'reserve_gap_flops': 0.0,
                         'filtered_gap_flops': 0.0, 'shadow_price': 0.0}
        self.reliability = ReliabilityLedger(window=40)
        self.registry = SkillRegistry(engine.store)
        self.skill_executor = self._skills()
        self.task_scores = 0
        self.blocked = None
        self.analysis_recent = []
        # ADR 0021 S3: the declared execution profile. 'serial' is the
        # reference control; 'concurrent' dispatches the same staged jobs
        # through the Scheduler's bounded per-cell waves. Activities keeps
        # the profile durable and refuses a silent switch.
        self.profile = getattr(engine, 'activity_profile', 'serial')
        handlers = {'summarize-validation': self._analyze}
        self.domain_learning = None
        # A cold open first creates a placeholder Runtime, then recovery
        # reopens the saved funding identities. Instruments must not be
        # rebound to that placeholder budget before the cut is recovered.
        domain_requested = getattr(engine, 'domain_research', False) and engine.cyber_mode == 'procedural'
        domain_owner_ready = (not domain_requested or engine.recovery.cut() is None
                              or engine.runtime.budget_id in engine.recovery.budget_ids())
        if domain_requested and domain_owner_ready:
            from .domain_learning import DomainLearning
            self.domain_learning = DomainLearning(self)
            handlers.update(self.domain_learning.handlers())
        if self.profile == 'concurrent':
            self.activities = engine.runtime.open_activities(
                handlers, concurrent=True, workers=self.WORKERS, cell_capacity=1,
                read_only=('summarize-validation',))
        else:
            self.activities = engine.runtime.open_activities(handlers)
        self.research.activities = self.activities
        self.analysis_intention = 'framework:' + engine.runtime.budget_id
        # Communication Rev2 (docs 101-103): research deliveries travel as
        # governed epistemic messages with kernel-derived lineage. Cell
        # behaviour is unchanged; this records who received which evidence.
        self.exchange = Exchange(_ExchangeHost(engine), queue_limit=64)
        self.exchange_recent = []
        try:
            self.activities._get('intention', self.analysis_intention)
        except Refused:
            self.activities.intention(self.analysis_intention, purpose='analyze paid validation evidence',
                                      resolution='measurement summaries delivered to the regulator')
        if self.domain_learning is not None:
            self.domain_learning.bootstrap()

    def enable_domain_research(self):
        if self.domain_learning is not None:
            return
        if self.engine.env_name != 'cyber' or self.engine.cyber_mode != 'procedural':
            raise Refused('domain research requires the procedural cyber environment')
        from .domain_learning import DomainLearning
        self.domain_learning = DomainLearning(self)
        self.activities.handlers.update(self.domain_learning.handlers())
        self.domain_learning.bootstrap()
        self.engine.domain_research = True

    @staticmethod
    def _analyze(context):
        errors = context['args']['mse']
        best = min(errors, key=lambda k: (errors[k], k)) if errors else None
        return {'value': {'best_cell': best, 'observed_error': errors.get(best) if best else None,
                          'evidence_id': context['args']['evidence_id']},
                'working_state': {'evidence_id': context['args']['evidence_id']}}

    def _analyze_deliveries(self, payloads):
        if self.profile != 'concurrent':
            for payload in payloads:     # reference control, unchanged
                self._analyze_delivery(payload)
            return
        cells = sorted(self.engine.runtime.scheduler.cells)
        staged = [k for i, p in enumerate(payloads)
                  if (k := self._stage(p, cells[i % len(cells)] if cells else None))]
        if staged:
            results = {r['id']: r for r in self.engine.runtime.scheduler.step_jobs(len(staged))}
            for key in staged:
                self._settle(key, results.get(key, {'status': 'waiting'}))
        del self.analysis_recent[:-16]

    def _stage(self, payload, worker):
        """Admit one analysis job bound to worker; returns its key."""
        if worker is None:
            return None
        key = self.analysis_intention + ':' + payload['key']
        try:
            self.activities.activity(key, self.analysis_intention)
            try:
                stored = self.activities._get('competence', worker)
            except Refused:
                stored = None
            current = self.engine.runtime.scheduler.cells[worker]
            if stored is not None and stored['version'] != competence_version(current):
                self.activities.import_competence(worker, stored['version'])
            self.activities.bind(key, key, worker)
            self.activities.submit(key, key, 'summarize-validation',
                args={'mse': payload['mse'], 'evidence_id': payload['key']}, cost={'ticks': 1})
            return key
        except Refused as exc:
            self._blocked(key, exc)
            return None

    def _settle(self, key, rec):
        self.analysis_recent.append({'job': key, 'status': rec['status'], 'result': rec.get('result')})
        if rec['status'] in ('completed', 'failed', 'unknown', 'invalidated'):
            try:
                self.activities.reclaim(key)
            except Refused as exc:
                self._blocked(key, exc)

    def _blocked(self, key, exc):
        self.analysis_recent.append({'job': key, 'status': 'blocked', 'reason': str(exc)})
        try:
            self.activities.transition(key, 'cancel')
            self.activities.reclaim(key)
        except Refused:
            pass

    def _analyze_delivery(self, payload):
        key = self.analysis_intention + ':' + payload['key']
        worker = next(iter(sorted(self.engine.runtime.scheduler.cells)), None)
        if worker is None:
            return
        try:
            self.activities.activity(key, self.analysis_intention)
            try:
                stored = self.activities._get('competence', worker)
            except Refused:
                stored = None
            current = self.engine.runtime.scheduler.cells[worker]
            if stored is not None and stored['version'] != competence_version(current):
                self.activities.import_competence(worker, stored['version'])
            self.activities.bind(key, key, worker)
            self.activities.submit(key, key, 'summarize-validation',
                args={'mse': payload['mse'], 'evidence_id': payload['key']}, cost={'ticks': 1})
            result = self.engine.runtime.scheduler.step_jobs(1)
            rec = result[0] if result else {'status': 'waiting'}
            self.analysis_recent.append({'job': key, 'status': rec['status'], 'result': rec.get('result')})
            if rec['status'] in ('completed', 'failed', 'unknown', 'invalidated'):
                self.activities.reclaim(key)
        except Refused as exc:
            self.analysis_recent.append({'job': key, 'status': 'blocked', 'reason': str(exc)})
            try:
                self.activities.transition(key, 'cancel')
                self.activities.reclaim(key)
            except Refused:
                pass
        del self.analysis_recent[:-16]

    def _skills(self):
        bindings = {
            'receipt': lambda c, r: isinstance(r, dict) and type(r.get('ok')) is bool,
            'simulation-rollback': lambda c, r: None,
        }
        if self.engine.task_learner is not None:
            for task, spec in TSK.TASKS.items():
                bindings['ready:' + task] = lambda c, task=task: (
                    self.engine.task_learner.unlocked(task)
                    and self.engine.task_connector.kind == 'simulated')
                bindings['connector:' + task] = lambda c, task=task: self.engine.task_connector.execute(
                    task, c['regime'], c['detection'], salt=c['cycle'])
                self.registry.register(SkillSpec(
                    name=task, version=1, initiation='ready:' + task,
                    policy='connector:' + task, termination='receipt', validation='receipt',
                    rollback='simulation-rollback', cost={'flops': int(spec['flops'])},
                    authority=dict(kind='effect', target='cyber-task', operation=task)), tested=True)
        return SkillExecutor(self.registry, self.engine.store, self.engine.budgets,
                             self.engine.auth, 'operator', self.engine.budget_id, bindings)

    def execute_task(self, task, regime, detection):
        if self.engine.task_learner is None:
            raise Refused('scenario task catalogue is available only in fixture mode')
        self.skill_executor.budget_id = self.engine.budget_id
        p = float(self.engine.task_learner.stats[task]['skill'])
        result = self.skill_executor.execute(task, dict(
            regime=regime, detection=detection, cycle=self.engine.forest.cycle))
        # The connector's event is an observed simulated outcome, not consensus.
        ctx = 'task:' + task
        self.reliability.record('task-policy-ema', ctx, p, int(result['ok']))
        self.reliability.observe_outcome(ctx, int(result['ok']))
        self.reliability.rows['task-policy-ema', ctx] = self.reliability.rows['task-policy-ema', ctx][-40:]
        self.task_scores += 1
        self.engine.store.event('task-executed', cycle=self.engine.forest.cycle,
                                task=task, regime=regime, ok=result['ok'], skill_version=1)
        return result

    def _versions(self):
        return {n.id: digest(n.snapshot()) for n in self.engine.forest.nets}

    def request(self, regime, probe=None, *, requester='operator'):
        if regime not in self.engine.forest.seasons.schedule():
            raise Refused('unknown research regime')
        if probe is None and getattr(self.engine, '_current_regime', None) != regime:
            _, probe = self.engine.forest.seasons.train_block(
                regime, self.engine.seed_start + self.engine.forest.cycle,
                salt=self.engine.forest.next_salt(regime))
        probe = list(probe or self.engine.measurement.last_probe_samples or [])[:8]
        if not probe:
            raise Refused('no learner-visible validation evidence available')
        cost = 2 * len(probe) * sum(n.n_params() for n in self.engine.forest.nets)
        if cost > min(100_000, self.engine.treasury.reserves() // 10):
            raise Refused('investigation exceeds the bounded 10% reserve allowance')
        descriptor = dict(regime=regime, cycle=self.engine.forest.cycle,
                          versions=self._versions(), probe=deepcopy(probe), cost=cost)
        key = 'validation:' + digest(descriptor)
        if key not in self.research.queue and len(self.research.queue) >= self.MAX_PENDING:
            raise Refused('research queue at capacity')
        self.descriptors[key] = descriptor
        self.research.budget_id = self.engine.budget_id
        ticket = self.research.request(requester, key, regime, None,
                                       self.engine.forest.cycle, direction='exploratory')
        self.recent.append(dict(cycle=self.engine.forest.cycle, key=key,
                                requester=requester, status=ticket['status']))
        del self.recent[:-32]
        self.descriptors = {k: v for k, v in self.descriptors.items()
                            if k in self.research.queue}
        return ticket

    def _investigate(self, key, domain):
        d = self.descriptors[key]
        if d.get('kind') == 'domain':
            if self.domain_learning is None:
                raise Refused('domain learning is not enabled')
            return self.domain_learning.investigate(key, d)
        if d['versions'] != self._versions():
            raise Refused('measurement assumptions changed')
        errors = {n.id: n.evaluate(d['probe'])['mse'] for n in self.engine.forest.nets}
        if not all(math.isfinite(v) for v in errors.values()):
            raise Refused('nonfinite validation measurement')
        self.engine.forest.measure_flops += d['cost']
        return dict(key=key, regime=domain, cycle=d['cycle'], mse=errors,
                    n=len(d['probe']), versions=d['versions'],
                    provenance='learner-visible-validation', verified=False), d['cost']

    def serve_pending(self):
        """Run before the next training mutation, on the current budget."""
        self.research.budget_id = self.engine.budget_id
        versions = self._versions() if self.research.queue else None
        for key in list(self.research.queue):
            d = self.descriptors.get(key)
            if d is None or (d.get('kind') != 'domain' and d['versions'] != versions):
                del self.research.queue[key]
                self.descriptors.pop(key, None)
                self.engine.store.event('research-invalidated', key=key,
                    cycle=self.engine.forest.cycle, reason='live-model-version-changed')
        try:
            self.research.cost_cap = max((d['cost'] for d in self.descriptors.values()), default=0)
            delivery = self.research.step(self.engine.forest.cycle)
            self.blocked = None
        except Refused as exc:
            self.blocked = str(exc)
            delivery = dict(delivered=[], served=0)
        if delivery['delivered']:
            validation = []
            accepted = set()
            for waiter, key, payload in delivery['delivered']:
                if payload.get('kind') == 'domain':
                    if key not in accepted:
                        self.domain_learning.accept(payload)
                        accepted.add(key)
                else:
                    validation.append((waiter, key, payload))
            if validation:
                self.last_delivery = deepcopy(validation[-1][2])
                unique = {key: payload for _, key, payload in validation}
                self._analyze_deliveries(list(unique.values()))
                self._send_deliveries(validation, unique)
        self.descriptors = {k: v for k, v in self.descriptors.items() if k in self.research.queue}
        del self.research.history[:-200]
        del self.research.latency[:-200]
        return delivery

    def _send_deliveries(self, delivered, unique):
        """One observation per investigation; one charged message per
        waiter citing it. Coalesced waiters therefore share one root.
        A refused send (unfunded, queue full) is recorded, never fatal:
        the research result itself is already consolidated."""
        x = self.exchange
        cycle = self.engine.forest.cycle
        try:
            src = x.attach('research')
        except Refused as exc:
            self.exchange_recent.append(dict(cycle=cycle, status='blocked',
                                             reason=str(exc)))
            return
        roots = {}
        for key, payload in unique.items():
            roots[key] = src.observe('validation:' + str(payload.get('regime')),
                                     {'key': key, 'n': payload.get('n'),
                                      'cycle': payload.get('cycle')})
        for waiter, key, payload in delivered:
            row = dict(cycle=cycle, key=key, to=waiter)
            try:
                dst = x.attach(str(waiter))
                mid = src.send(dst.cell, 'epistemic',
                               {'key': key, 'regime': payload.get('regime'),
                                'mse': payload.get('mse')},
                               ttl=self.DELIVERY_TTL, sources=[roots[key]],
                               idempotency_key='delivery:%s:%s' % (key, waiter))
                dst.receive()
                s = x.independent_support([mid])
                row.update(status='delivered', message=mid,
                           cost=x.store.get('comm-message', mid)['cost'],
                           observations=s['observations'],
                           sources=s['sources'])
            except Refused as exc:
                row.update(status='refused', reason=str(exc))
            self.exchange_recent.append(row)
        del self.exchange_recent[:-16]

    def advance(self, regime, burn):
        e = self.engine
        if not self.gate.claim(e.forest.cycle):
            return
        reserve = e.treasury.reserves()
        cap = max(1, e.reserve_cap)
        gap = band_error(reserve, 0.1 * cap, cap)
        self.pressure = dict(cycle=e.forest.cycle, reserve_gap_flops=gap,
            filtered_gap_flops=filter_pressure(self.pressure['filtered_gap_flops'], gap, 4),
            shadow_price=shadow_price_step(self.pressure['shadow_price'],
                max(0, sum(burn.values())), max(0, e.income), eta=1.0/(cap*cap), lam_max=1.0))
        if self.domain_learning is not None:
            self.domain_learning.observe_event(e.forest.cycle)
            self.domain_learning.request(e.forest.cycle)
            self.domain_learning.assess(e.forest.cycle)

    def block(self):
        scores = [{'context': ctx, 'n': self.reliability.n(node, ctx),
                   'brier': self.reliability.brier(node, ctx, last=40)}
                  for node, ctx in sorted(self.reliability.rows)]
        return dict(research=dict(queued=len(self.research.queue), completed=self.research.completed,
            hits=self.research.hits, coalesced=self.research.dups, blocked=self.blocked,
            mode='bounded exploratory measurement; benefit unknown',
            verification='observations; independent knowledge verification not claimed',
            recent=deepcopy(self.recent), last_delivery=deepcopy(self.last_delivery),
            exchange=self._exchange_block()),
            skills=dict(registered=len(self.registry._skills), executed=self.task_scores,
                        connector='simulated only'),
            reliability=dict(role='diagnostic pre-outcome task EMA forecast; not routing weights',
                             verified_events=self.task_scores, scores=scores),
            interoception=dict(self.pressure, unit='flops',
                shadow_price_unit='declared utility/flop; uncalibrated diagnostic', role='diagnostic'),
            activities=dict(role=('validation and acquisition in bindings; Forest rehearses verified experience'
                                 if self.domain_learning else
                                 'validation analysis on companion cells; Forest training unchanged'),
                            profile=self.profile,
                            recent=deepcopy(self.analysis_recent)),
            domain_learning=self.domain_learning.block() if self.domain_learning else dict(enabled=False))

    def _exchange_block(self):
        """Read-only: counts and the last deliveries, with evidence age
        in cycles computed against the current clock (no state change)."""
        x = self.exchange
        snap = x.snapshot()
        now = x.rt.clock()
        recent = []
        for r in self.exchange_recent:
            r = dict(r)
            if r.get('message'):
                try:
                    r['age_cycles'] = x.evidence_age([r['message']], now=now)
                except Refused:
                    r['age_cycles'] = None
            recent.append(r)
        return dict(role='research deliveries as governed messages; training unchanged',
                    messages=snap['messages'], charged=snap['charged'],
                    active=snap['active'], recent=recent)

    def snapshot_state(self):
        return dict(version=1, last_cycle=self.gate.last_cycle,
            domain_learning=deepcopy(self.domain_learning.state) if self.domain_learning else None,
            research=self.research.snapshot_state(), descriptors=deepcopy(self.descriptors),
            recent=deepcopy(self.recent), last_delivery=deepcopy(self.last_delivery),
            pressure=dict(self.pressure), task_scores=self.task_scores,
            analysis_recent=deepcopy(self.analysis_recent),
            exchange_recent=deepcopy(self.exchange_recent),
            reliability_rows=[[node, ctx, rows] for (node, ctx), rows in self.reliability.rows.items()],
            reliability_base=deepcopy(self.reliability.base))

    def restore_state(self, state):
        if state.get('version') != 1:
            raise Refused('unsupported framework adapter state')
        self.gate.last_cycle = state.get('last_cycle')
        self.research.restore_state(state['research'])
        self.descriptors = deepcopy(state.get('descriptors', {}))
        self.recent = deepcopy(state.get('recent', []))[-32:]
        self.last_delivery = deepcopy(state.get('last_delivery'))
        self.pressure.update(state.get('pressure', {}))
        self.task_scores = state.get('task_scores', 0)
        self.analysis_recent = deepcopy(state.get('analysis_recent', []))[-16:]
        self.exchange_recent = deepcopy(state.get('exchange_recent', []))[-16:]
        self.reliability.rows = {(node, ctx): list(rows)[-40:]
                                 for node, ctx, rows in state.get('reliability_rows', [])}
        self.reliability.base = deepcopy(state.get('reliability_base', {}))
        if state.get('domain_learning'):
            self.enable_domain_research()
            agenda = state['domain_learning'].get('agenda')
            if agenda is not None:
                self.domain_learning.validate_agenda(agenda)
            self.domain_learning.state = deepcopy(state['domain_learning'])
            self.domain_learning.rebuild_contexts()
