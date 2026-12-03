"""Operator-owned purpose versions; named data contracts, never executable code.

Trusted local API. Learners receive PurposeView rather than this writer/Store.
This follows existing kernel operator identity semantics, not a Python sandbox.
"""
from copy import deepcopy
import math
from .contracts import Refused, digest, encode


def _name(value):
    if not isinstance(value, str) or not value or len(value) > 256:
        raise Refused('bounded nonempty identifier required')
    return value


class PurposeView:
    __slots__ = ('_lookup',)

    def __init__(self, lookup):
        self._lookup = lookup

    def get(self, purpose_id, version=None):
        return self._lookup(purpose_id, version)

    def resolve(self, purpose_id, version):
        if type(version) is not int or version < 1:
            raise Refused('explicit positive purpose version required')
        current = self._lookup(purpose_id)
        if version != current['version']:
            raise Refused('stale purpose version')
        return current

    def guard(self, proposal):
        from .proposals import validate_proposal_v2
        saved = deepcopy(proposal)
        def check():
            validate_proposal_v2(saved, purpose_reader=self, require_purpose=True)
        return check


class Purposes:
    def __init__(self, store, operators=frozenset({'operator'})):
        if not operators or any(not isinstance(p, str) or not p for p in operators):
            raise Refused('configured operator identities required')
        self.store, self.operators = store, frozenset(operators)

    def readonly(self):
        return PurposeView(self.get)

    @staticmethod
    def _fields(*, utility_unit, horizon, viability, constraints):
        if (type(horizon) not in (int, float) or not math.isfinite(horizon) or horizon <= 0
                or not isinstance(constraints, list) or any(not isinstance(c, str) or not c for c in constraints)
                or len(set(constraints)) != len(constraints)):
            raise Refused('positive finite horizon and distinct named constraints required')
        for constraint in constraints:
            _name(constraint)
        return dict(utility_unit=_name(utility_unit), horizon=horizon,
                    viability=_name(viability), constraints=list(constraints))

    def authorize(self, purpose_id, *, utility_unit, horizon, viability, constraints, issued_by):
        if issued_by not in self.operators:
            raise Refused('only an operator may authorize purposes')
        purpose_id = _name(purpose_id)
        fields = self._fields(utility_unit=utility_unit, horizon=horizon,
                              viability=viability, constraints=constraints)
        with self.store.transaction():
            if self.store.find('purpose-head', id=purpose_id):
                raise Refused('purpose already exists; revise explicitly')
            return self._write(purpose_id, 1, fields, issued_by, 'purpose-authorized')

    def revise(self, purpose_id, *, issued_by, **fields):
        if issued_by not in self.operators:
            raise Refused('only an operator may revise purposes')
        allowed = {'utility_unit', 'horizon', 'viability', 'constraints'}
        if not fields or set(fields) - allowed:
            raise Refused('explicit purpose-field revision required')
        with self.store.transaction():
            current = self.get(purpose_id)
            candidate = {key: current[key] for key in allowed}
            candidate.update(fields)
            return self._write(purpose_id, current['version'] + 1,
                self._fields(**candidate), issued_by, 'purpose-revised')

    def _write(self, pid, version, fields, issuer, event):
        record = dict(id=pid, version=version, **fields, issued_by=issuer)
        record['digest'] = digest(record)
        key = digest([pid, version])
        if self.store.find('purpose-version', key=key):
            raise Refused('immutable purpose version already exists')
        self.store.put('purpose-version', key, dict(key=key, **record))
        self.store.put('purpose-head', pid, dict(id=pid, version=version))
        self.store.event(event, purpose=pid, version=version, issued_by=issuer, digest=record['digest'])
        return deepcopy(record)

    def get(self, purpose_id, version=None):
        purpose_id = _name(purpose_id)
        with self.store.mutex:
            if version is None:
                version = self.store.get('purpose-head', purpose_id)['version']
            if type(version) is not int or version < 1:
                raise Refused('positive purpose version required')
            record = self.store.get('purpose-version', digest([purpose_id, version]))
            record.pop('key')
            if record['id'] != purpose_id or record['version'] != version:
                raise Refused('purpose identity mismatch')
            if digest({k: v for k, v in record.items() if k != 'digest'}) != record['digest']:
                raise Refused('purpose content digest mismatch')
            return record

    def snapshot_state(self):
        with self.store.mutex:
            return dict(schema=1, heads=sorted(self.store.find('purpose-head'), key=lambda r: r['id']),
                        versions=sorted(self.store.find('purpose-version'), key=lambda r: r['key']))

    def restore_state(self, state):
        # No independent mutable cache. Only Continuation restores verified DBs;
        # this owner must not rewrite an advanced authority ledger to an old cut.
        if encode(state) != encode(self.snapshot_state()):
            raise Refused('durable purposes differ from owner cut; refusing authority rewind')

    def register_with(self, continuation, name='purposes'):
        if continuation.store is not self.store:
            raise Refused('purpose continuation must share its authoritative Store')
        continuation.register(name, 1, self.snapshot_state, self.restore_state)
