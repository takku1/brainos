"""Opt-in local observation configurations on existing governed jobs.

Trusted setup supplies definitions, callbacks and a logical cycle provider.
This adapter does not reconfigure an external endpoint or authenticate data.
"""
from copy import deepcopy

from ..kernel.contracts import Refused, digest, encode, quantities
from ..kernel.evidence import observation_metadata
from ..kernel.governance import governed_job


def _name(value):
    if not isinstance(value, str) or not value or len(value.encode('utf-8')) > 256:
        raise Refused('bounded nonempty instrument identifier required')
    return value


class Instruments:
    def __init__(self, runtime, configurations, *, target, cycle, check=None):
        if not callable(cycle) or (check is not None and not callable(check)):
            raise Refused('trusted cycle provider and optional guard required')
        if not isinstance(configurations, dict) or not 1 <= len(configurations) <= 128:
            raise Refused('bounded trusted configuration definitions required')
        definitions = deepcopy(configurations)
        for name, definition in definitions.items():
            _name(name)
            if not isinstance(definition, dict) or set(definition) != {
                    'version', 'configure', 'observe', 'maintenance', 'parameters'}:
                raise Refused('version, prices and parameters required')
            _name(definition['version'])
            for operation in ('configure', 'observe', 'maintenance'):
                quantities(definition[operation])
        if len(encode(definitions).encode('utf-8')) > 65536:
            raise Refused('instrument definitions exceed size limit')
        self.runtime, self.store = runtime, runtime.store
        self.target, self.cycle, self.check = _name(target), cycle, check
        # A different funding identity must not create a second configuration
        # owner for the same resource in this Store. Principal/budget are pinned
        # in the definition and must match when this target is reopened.
        self.owner = digest(dict(instrument_target=self.target))
        self.definition = dict(id=self.owner, principal=runtime.principal,
            budget=runtime.budget_id, target=self.target, configurations=definitions)
        self.definition['digest'] = digest(self.definition)
        with self.store.transaction():
            if self.store.find('instrument-definition', id=self.owner):
                if encode(self.store.get('instrument-definition', self.owner)) != encode(self.definition):
                    raise Refused('durable instrument definition differs from trusted setup')
            else:
                self.store.put('instrument-definition', self.owner, self.definition)
                self.store.put('instrument-state', self.owner,
                               dict(id=self.owner, config=None, epoch=0))
                self.store.put('instrument-cycle', self.owner, dict(id=self.owner, last=None))
                self.store.event('instrument-registered', owner=self.owner,
                                 definition=self.definition['digest'])

    def _guard(self):
        if self.check is not None and self.check() is False:
            raise Refused('instrument purpose guard refused')
        if encode(self.store.get('instrument-definition', self.owner)) != encode(self.definition):
            raise Refused('instrument definition changed')

    def _cycle(self):
        value = self.cycle()
        if type(value) is not int or value < 0:
            raise Refused('trusted nonnegative integer cycle required')
        previous = self.store.get('instrument-cycle', self.owner)['last']
        if previous is not None and value < previous:
            raise Refused('instrument cycle moved backwards')
        return value

    def current(self):
        with self.store.mutex:
            self._guard()
            return self.store.get('instrument-state', self.owner)

    def _key(self, operation, key):
        return 'instrument:' + digest([self.owner, operation, _name(key)])

    def _completed(self, job, inputs):
        rows = self.store.find('instrument-receipt', id=job)
        if not rows:
            return None
        record = self.store.get('instrument-receipt', job)
        if record['inputs_digest'] != digest(inputs):
            raise Refused('instrument key reused with different inputs')
        return deepcopy(record['result'])

    def _run(self, operation, key, inputs, cap, do, commit, check):
        job = self._key(operation, key)
        def publish(result):
            commit(result)
            self.store.put('instrument-receipt', job, dict(id=job, owner=self.owner,
                operation=operation, inputs_digest=digest(inputs), result=result))
            self.store.event('instrument-' + operation, owner=self.owner, job=job)
        return governed_job(self.runtime, job, target=self.target,
            operation='instrument.' + operation, cap=cap, inputs=inputs,
            do=do, commit=publish, check=check)

    def configure(self, config_id, *, key):
        _name(config_id)
        if config_id not in self.definition['configurations']:
            raise Refused('unknown instrument configuration')
        inputs = dict(config_id=config_id, definition=self.definition['digest'])
        with self.store.mutex:
            saved = self._completed(self._key('configure', key), inputs)
            if saved is not None:
                return saved
            before = self.current()
        definition = self.definition['configurations'][config_id]
        after = dict(id=self.owner, config=dict(id=config_id, version=definition['version']),
                     epoch=before['epoch'] + 1)
        def check():
            self._guard()
            if encode(self.store.get('instrument-state', self.owner)) != encode(before):
                raise Refused('configuration changed before promotion')
        return self._run('configure', key, inputs, definition['configure'],
            lambda: deepcopy(after),
            lambda result: self.store.put('instrument-state', self.owner, result), check)

    def _capture(self):
        state = self.current()
        if state['config'] is None:
            raise Refused('configure an instrument before observing')
        return dict(config=state['config'], epoch=state['epoch'], cycle=self._cycle(),
                    definition_digest=self.definition['digest'])

    def _maintenance_key(self, capture):
        return digest([capture['cycle'], capture['epoch']])

    def _maintenance_job(self, capture):
        """Maintenance key for this capture. An attempt interrupted by a crash
        (``unknown``, already charged by reconcile_job) would otherwise block
        every observation of the epoch; maintenance is bookkeeping with no
        external effect, so it is repeated under a derived key and paid again."""
        base = self._maintenance_key(capture)
        for n in range(4):
            key = base if n == 0 else base + '#retry' + str(n)
            rows = self.store.find('governed-job', id=self._key('maintain', key))
            if not rows or rows[0]['status'] != 'unknown':
                return key
        raise Refused('maintenance exhausted its interrupted-attempt retries')

    def maintain(self):
        with self.store.mutex:
            capture = self._capture()
            key = self._maintenance_job(capture)
        inputs = dict(capture=capture)
        definition = self.definition['configurations'][capture['config']['id']]
        def check():
            self._guard()
            if self._capture() != capture:
                raise Refused('maintenance configuration/cycle changed')
        def commit(result):
            self.store.put('instrument-cycle', self.owner, dict(id=self.owner, last=capture['cycle']))
        return self._run('maintain', key, inputs, definition['maintenance'],
            lambda: deepcopy(capture), commit, check)

    def observe(self, key, inputs, do, *, event_time=None, collected_at=None, event_id=None):
        """Run a trusted read-only callback with the captured definition.

        Callback receives (definition, capture, inputs) as copies. Its output
        is data; it cannot choose the receipt's configuration or activation.
        A delayed result may legitimately describe a previous activation.
        """
        if not callable(do):
            raise Refused('trusted observation callback required')
        metadata = observation_metadata(event_time=event_time,
            collected_at=collected_at, event_id=event_id)
        request = dict(inputs=deepcopy(inputs), metadata=metadata)
        encode(request)
        with self.store.mutex:
            saved = self._completed(self._key('observe', key), request)
            if saved is not None:
                return saved
            capture = self.maintain()
        definition = self.definition['configurations'][capture['config']['id']]
        first_check = True
        def check():
            nonlocal first_check
            self._guard()
            if first_check:
                if self._capture() != capture:
                    raise Refused('observation configuration/cycle changed before admission')
                first_check = False
            paid = self._completed(self._key('maintain', self._maintenance_job(capture)),
                                   dict(capture=capture))
            if paid != capture:
                raise Refused('observation lacks paid maintenance')
        def perform():
            data = do(deepcopy(definition), deepcopy(capture), deepcopy(request['inputs']))
            result = dict(data=data, **deepcopy(capture))
            result.update(observation_metadata(event_time=event_time, collected_at=collected_at,
                                               event_id=event_id, config=capture['config']))
            return result
        # Configuration is pinned in the governed identity, separate from the
        # caller request digest used to resolve historical retries.
        job_inputs = dict(request=request, capture=capture)
        job = self._key('observe', key)
        def publish(result):
            self.store.put('instrument-receipt', job, dict(id=job, owner=self.owner,
                operation='observe', inputs_digest=digest(request), result=result))
            self.store.event('instrument-observe', owner=self.owner, job=job,
                             config=capture['config'], epoch=capture['epoch'], cycle=capture['cycle'])
        return governed_job(self.runtime, job, target=self.target,
            operation='instrument.observe', cap=definition['observe'], inputs=job_inputs,
            do=perform, commit=publish, check=check)

    def snapshot_state(self):
        with self.store.mutex:
            return dict(schema=1, definition=self.store.get('instrument-definition', self.owner),
                        current=self.store.get('instrument-state', self.owner),
                        cycle=self.store.get('instrument-cycle', self.owner))

    def restore_state(self, state):
        if encode(state) != encode(self.snapshot_state()):
            raise Refused('durable instrument differs from owner cut; refusing rewind')
        self._guard()

    def register_with(self, continuation, name='instruments'):
        if continuation.store is not self.store:
            raise Refused('instrument continuation must share its authoritative Store')
        continuation.register(name, 1, self.snapshot_state, self.restore_state)
