"""Behavioural discovery environments for S6 (trusted fixture, doc 144).

An application owns a two-column write target and a reference entity. Its
write path is application logic: what it accepts may be declared in the
schema, documented (formally, vaguely, obsoletely or wrongly), visible only
through behaviour, stateful, conditional, dependent on another component,
changing over time, or not identifiable at all.

Separation (the experiment depends on it):
- the family spec and the rule logic are environment-private;
- learners receive only governed observation views: ``catalog``, ``schema``,
  ``docs``, ``telemetry``, ``registry`` and rollback ``probe``;
- ``oracle`` is for the independent evaluator and must never be registered
  as a learner operation.

Families are data (``spec``): new families compose the primitives below.
Primitives are written independently of any learner representation.
"""
from copy import deepcopy
import hashlib
import random

from brainos.kernel.contracts import Refused, digest, encode
from brainos.kernel.governance import governed_job

DOMAIN = range(-5, 41)


def _row(values):
    if (not isinstance(values, (list, tuple)) or len(values) != 2
            or any(v is not None and (type(v) is not int or not -2**31 <= v < 2**31) for v in values)):
        raise Refused('two bounded integer/null values required')
    return list(values)


# ---------------------------------------------------------------- primitives
# Each returns True (allowed), False (rejected). Null handling follows the
# application's documented-or-not SQL-like convention: a comparison with a
# missing value does not reject, except where a primitive requires presence.

def _member(state, values, p):
    projected = [values[i] for i in p['columns']]
    if any(v is None for v in projected):
        return True
    rows = state['reference']
    return any([r[j] for j in p['reference_columns']] == projected for r in rows)


def _unique(state, values, p):
    projected = [values[i] for i in p['columns']]
    if any(v is None for v in projected):
        return True
    return all([r[i] for i in p['columns']] != projected for r in state['target'])


def _ordered(state, values, p):
    a, b = values[p['columns'][0]], values[p['columns'][1]]
    return a is None or b is None or a <= b


def _present(state, values, p):
    return values[p['column']] is not None


def _range(state, values, p):
    v = values[p['column']]
    return v is None or p['low'] <= v <= p['high']


def _modulo(state, values, p):
    if any(v is None for v in values):
        return True
    return (sum(values) % p['modulus']) == p['remainder']


def _quota(state, values, p):
    v = values[p['column']]
    if v is None:
        return True
    return sum(1 for r in state['target'] if r[p['column']] == v) < p['limit']


def _registered(state, values, p):
    v = values[p['column']]
    return v is None or v in state['registry']


def _hidden(state, values, p):
    # Depends on an unobservable secret: not identifiable from any view.
    h = hashlib.sha256(encode([p['secret'], values, len(state['target'])]).encode()).digest()
    return h[0] % 2 == 0


PRIMITIVES = {'member': _member, 'unique': _unique, 'ordered': _ordered,
              'present': _present, 'range': _range, 'modulo': _modulo,
              'quota': _quota, 'registered': _registered, 'hidden': _hidden}


def _holds(rule, state, values):
    kind = rule['kind']
    if kind == 'all':
        return all(_holds(r, state, values) for r in rule['rules'])
    if kind == 'when':        # conditional: if guard holds, then must hold
        return (not _holds(rule['guard'], state, values)) or _holds(rule['then'], state, values)
    if kind == 'none':
        return True
    return PRIMITIVES[kind](state, values, rule)


# ------------------------------------------------------------ documentation
# Formal statements use a neutral OpenAPI-like constraint vocabulary that is
# NOT the learner's grammar: learners must translate (or interpret) it.

def _formal(rule, names):
    """Machine-readable spec text for a rule, or None if not expressible."""
    kind = rule['kind']
    col = lambda i: names['columns'][i]
    if kind == 'all':
        parts = [_formal(r, names) for r in rule['rules']]
        return None if any(p is None for p in parts) else {'allOf': parts}
    if kind == 'member':
        return {'foreignKey': {'columns': [col(i) for i in rule['columns']],
                               'references': names['reference'],
                               'referencedColumns': [names['reference_columns'][j]
                                                     for j in rule['reference_columns']]}}
    if kind == 'unique':
        return {'unique': [col(i) for i in rule['columns']]}
    if kind == 'ordered':
        return {'lessOrEqual': [col(rule['columns'][0]), col(rule['columns'][1])]}
    if kind == 'present':
        return {'required': [col(rule['column'])]}
    if kind == 'range':
        return {'minimum': {col(rule['column']): rule['low']},
                'maximum': {col(rule['column']): rule['high']}}
    if kind == 'modulo':
        return {'sumModulo': {'columns': [col(0), col(1)], 'modulus': rule['modulus'],
                              'remainder': rule['remainder']}}
    if kind == 'quota':
        return {'maxRowsPerValue': {col(rule['column']): rule['limit']}}
    if kind == 'registered':
        return {'registeredIn': {'column': col(rule['column']), 'component': 'registry'}}
    if kind == 'when':
        guard, then = _formal(rule['guard'], names), _formal(rule['then'], names)
        return None if guard is None or then is None else {'if': guard, 'then': then}
    if kind == 'none':
        return {}
    return None   # hidden behaviour has no specification


VAGUE = {'member': 'Values must correspond to existing reference records.',
         'unique': 'Duplicate entries are not accepted.',
         'ordered': 'The two values must be in a consistent order.',
         'present': 'Some fields are mandatory.',
         'range': 'Values outside the supported range are rejected.',
         'modulo': 'Only certain value combinations are valid.',
         'quota': 'There is a limit on how often a value may be used.',
         'registered': 'Values must be registered with the registry service.',
         'when': 'Additional checks apply in some cases.',
         'all': 'Several validation checks apply.',
         'hidden': 'Requests are subject to internal validation.',
         'none': 'No validation is applied.'}


class BehavioralEstate:
    """One generated application instance. ``spec`` is environment-private:

    family: str; rule: env rule; declared: rule or None (schema constraints);
    docs: list of {fidelity: formal|vague|obsolete|misleading, rule}; telemetry:
    {size, noise}; registry: bool; change: {after_applies, rule, docs} or None.
    """
    VIEWS = ('catalog', 'schema', 'docs', 'telemetry', 'registry', 'probe')

    def __init__(self, runtime, spec, seed):
        if type(seed) is not int or not isinstance(spec, dict):
            raise Refused('trusted family spec and integer seed required')
        self.runtime, self.store = runtime, runtime.store
        rng = random.Random(encode([spec['family'], seed]))
        names = []
        while len(names) < 6:
            n = 'x_' + f'{rng.getrandbits(40):010x}'
            if n not in names:
                names.append(n)
        self.names = dict(reference=names[0], target=names[1], columns=names[2:4],
                          reference_columns=names[4:6])
        self.id = digest(dict(behavioral=spec['family'], seed=seed))
        self.seed, self.spec = seed, deepcopy(spec)
        # Instance values vary with the seed: not only identifiers.
        base = rng.randrange(1, 9)
        step = rng.choice((3, 5, 7, 10))
        reference = [[base + k, (base + k) * step + rng.randrange(0, 3)]
                     for k in range(rng.randrange(3, 6))]
        registry = sorted(rng.sample(list(DOMAIN), 8)) if spec.get('registry') else []
        state = dict(reference=reference, target=[], registry=registry, revision=0,
                     applies=0, rule=deepcopy(spec['rule']), docs=deepcopy(spec.get('docs', [])),
                     secret=rng.getrandbits(32))
        self._bind_secret(state['rule'], state['secret'])
        # Seed the target with rows the application actually accepted.
        for _ in range(rng.randrange(2, 5)):
            for _ in range(40):
                candidate = [rng.choice(list(DOMAIN)), rng.choice(list(DOMAIN))]
                if _holds(state['rule'], state, candidate):
                    state['target'].append(candidate)
                    break
        self._telemetry = self._history(state, rng, spec.get('telemetry') or {})
        with self.store.transaction():
            if self.store.find('bx-definition', id=self.id):
                saved = self.store.get('bx-definition', self.id)
                if saved['spec'] != encode(self.spec) or saved['seed'] != seed:
                    raise Refused('environment definition differs from durable owner')
            else:
                self.store.put('bx-definition', self.id, dict(id=self.id, seed=seed,
                                                              spec=encode(self.spec)))
                self.store.put('bx-state', self.id, dict(id=self.id, **state))
                self.store.event('bx-created', estate=self.id)

    @staticmethod
    def _bind_secret(rule, secret):
        if rule['kind'] == 'hidden':
            rule['secret'] = secret
        for child in rule.get('rules', []):
            BehavioralEstate._bind_secret(child, secret)
        for key in ('guard', 'then'):
            if key in rule:
                BehavioralEstate._bind_secret(rule[key], secret)

    def _history(self, state, rng, telemetry):
        out = []
        for _ in range(telemetry.get('size', 0)):
            values = [rng.choice([None] + list(DOMAIN)), rng.choice(list(DOMAIN))]
            accepted = _holds(state['rule'], state, values)
            if rng.random() < telemetry.get('noise', 0.0):
                accepted = not accepted   # misleading observation in the log
            out.append(dict(row=values, accepted=accepted))
        return out

    def _state(self):
        return self.store.get('bx-state', self.id)

    # ------------------------------------------------------- learner views
    def observation_definitions(self):
        prices = dict(catalog=1, schema=2, docs=2, telemetry=3, registry=2, probe=4)
        return {name: dict(version='1', configure={'flops': 1}, observe={'flops': cost},
                           maintenance={'flops': 1}, parameters={'view': name})
                for name, cost in prices.items()}

    def catalog(self):
        s = self._state()
        n = self.names
        return dict(estate=self.id, revision=s['revision'], write_targets=[n['target']],
                    entities=[dict(name=n['reference'], columns=list(n['reference_columns']),
                                   rows=deepcopy(s['reference'])),
                              dict(name=n['target'], columns=list(n['columns']),
                                   rows=deepcopy(s['target']))])

    def read(self, definition, capture, inputs):
        """Trusted callback for Instruments.observe; returns data only."""
        view = definition['parameters']['view']
        s = self._state()
        if view == 'catalog':
            return self.catalog()
        if view == 'schema':
            declared = self.spec.get('declared')
            return dict(estate=self.id, revision=s['revision'], table=self.names['target'],
                        columns=list(self.names['columns']),
                        constraints=_formal(declared, self.names) if declared else {})
        if view == 'docs':
            out = []
            for doc in s['docs']:
                rule = doc['rule']
                if doc['fidelity'] == 'vague':
                    out.append(dict(text=VAGUE[rule['kind']], formal=None))
                else:   # formal, obsolete and misleading all look authoritative
                    out.append(dict(text='Validation specification.', formal=_formal(rule, self.names)))
            return dict(estate=self.id, revision=s['revision'], documents=out)
        if view == 'telemetry':
            return dict(estate=self.id, revision=s['revision'], attempts=deepcopy(self._telemetry))
        if view == 'registry':
            if not self.spec.get('registry'):
                raise Refused('no registry component in this environment')
            return dict(estate=self.id, revision=s['revision'], registered=list(s['registry']))
        if view == 'probe':
            values = _row(inputs['row'])
            return dict(estate=self.id, revision=s['revision'], row=values,
                        accepted=_holds(s['rule'], s, values))
        raise Refused('unknown observation view')

    # ------------------------------------------------------------- effects
    def apply(self, key, values, *, check=None):
        """Real application write through a governed job; rejection is paid."""
        values = _row(values)
        def guard():
            if check is not None and check() is False:
                raise Refused('application admission refused')
        def perform():
            s = self._state()
            return dict(estate=self.id, row=values, revision=s['revision'],
                        accepted=_holds(s['rule'], s, values))
        def commit(out):
            s = self._state()
            if out['revision'] != s['revision']:
                raise Refused('environment changed during application')
            if out['accepted']:
                s['target'].append(values)
                s['revision'] += 1
            s['applies'] += 1
            change = self.spec.get('change')
            if change and s['applies'] == change['after_applies']:
                s['rule'] = deepcopy(change['rule'])
                self._bind_secret(s['rule'], s['secret'])
                s['docs'] = deepcopy(change.get('docs', s['docs']))
                s['revision'] += 1
            self.store.put('bx-state', self.id, s)
            self.store.event('bx-applied', estate=self.id, accepted=out['accepted'])
        return governed_job(self.runtime, 'bx-apply:' + digest([self.id, key]), target=self.id,
                            operation='bx.apply', cap={'flops': 3},
                            inputs=dict(row=values), do=perform, commit=commit, check=guard)

    # ------------------------------------------------- evaluator only
    def oracle(self, values):
        """Independent evaluator ground truth. Never a learner operation."""
        s = self._state()
        return _holds(s['rule'], s, _row(values))

    def evaluation_rows(self, extra=3):
        """Held-out decision rows: observed values, null and unseen values."""
        s = self._state()
        rng = random.Random(encode(['evaluation', self.id, s['revision']]))
        target = sorted({v for r in s['target'] for v in r if v is not None})[:3]
        reference = sorted({v for r in s['reference'] for v in r if v is not None} - set(target))
        seen = target + reference[:6 - len(target)]
        everything = {v for r in s['reference'] + s['target'] for v in r if v is not None}
        unseen = sorted(rng.sample([v for v in DOMAIN if v not in everything], extra))
        values = [None] + seen + unseen
        rows = [[a, b] for a in values for b in values]
        rng.shuffle(rows)
        return rows[:96]

    def representable_in(self):
        """Evaluator metadata for reporting only (never shown to learners)."""
        return self.spec.get('representation', 'unspecified')
