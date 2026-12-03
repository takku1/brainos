"""Exact scalar-affine bounded-error consistency sets, doc 127 S3 / ADR 0013.

Finite model family, continuous scalar latent state, interval disturbances.
Membership means there exists ONE complete state trajectory explaining all
current-regime evidence. Membership is not probability or model adequacy.
"""
from copy import deepcopy
from fractions import Fraction
import math
import json


def _q(value):
    if type(value) not in (int, float, Fraction) or not math.isfinite(value):
        raise ValueError('finite numeric scalar required')
    return Fraction(str(value)) if type(value) is float else Fraction(value)


def _bound(value):
    value = _q(value)
    if value < 0:
        raise ValueError('disturbance bounds must be nonnegative')
    return value


def _name(value):
    if not isinstance(value, str) or not value:
        raise ValueError('nonempty identity/version required')
    return value


def _config(config):
    if not isinstance(config, dict) or set(config) != {'id', 'version'}:
        raise ValueError('explicit observation configuration id/version required')
    return _name(config['id']), _name(config['version'])


def _merge(intervals):
    out = []
    for lo, hi in sorted(intervals):
        if lo > hi:
            raise ValueError('interval endpoints reversed')
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(hi, out[-1][1]))
        else:
            out.append((lo, hi))
    return out


def _intervals(values):
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError('nonempty finite initial interval union required')
    result = []
    for interval in values:
        if not isinstance(interval, (list, tuple)) or len(interval) != 2:
            raise ValueError('interval needs two endpoints')
        result.append(tuple(_q(x) for x in interval))
    return _merge(result)


def _pack(value):
    if isinstance(value, Fraction):
        return {'rational': [value.numerator, value.denominator]}
    if isinstance(value, dict):
        return {k: _pack(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_pack(v) for v in value]
    return value


def _unpack(value):
    if isinstance(value, dict):
        if set(value) == {'rational'}:
            pair = value['rational']
            if (not isinstance(pair, list) or len(pair) != 2
                    or any(type(x) is not int for x in pair) or pair[1] <= 0):
                raise ValueError('invalid encoded rational')
            return Fraction(*pair)
        return {k: _unpack(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_unpack(v) for v in value]
    return value


class ModelSet:
    def __init__(self, candidates, *, process_bound, measurement_bound,
                 initial_states, regime=0):
        if type(regime) is not int or regime < 0:
            raise ValueError('nonnegative regime integer required')
        if not isinstance(candidates, (list, tuple)) or not candidates:
            raise ValueError('nonempty finite candidate family required')
        self._models = {}
        for raw in candidates:
            if not isinstance(raw, dict) or set(raw) != {'id', 'version', 'dynamics', 'observations'}:
                raise ValueError('explicit affine candidate contract required')
            mid, version = _name(raw['id']), _name(raw['version'])
            if mid in self._models:
                raise ValueError('duplicate candidate id')
            dynamics = raw['dynamics']
            if not isinstance(dynamics, dict) or set(dynamics) != {'a', 'b', 'c'}:
                raise ValueError('affine dynamics require a/b/c')
            observations = raw['observations']
            if not isinstance(observations, list) or not observations:
                raise ValueError('versioned observation models required')
            configs = {}
            for obs in observations:
                if not isinstance(obs, dict) or set(obs) != {'id', 'version', 'scale', 'offset'}:
                    raise ValueError('observation requires id/version/scale/offset')
                key = (_name(obs['id']), _name(obs['version']))
                if key in configs:
                    raise ValueError('duplicate observation configuration')
                configs[key] = (_q(obs['scale']), _q(obs['offset']))
            self._models[mid] = dict(version=version,
                dynamics=tuple(_q(dynamics[k]) for k in ('a', 'b', 'c')), configs=configs)
        if not isinstance(initial_states, dict) or set(initial_states) != set(self._models):
            raise ValueError('initial interval unions must cover exactly the candidates')
        self._initial = {mid: _intervals(row) for mid, row in initial_states.items()}
        self._process = _bound(process_bound)
        self._measurement = _bound(measurement_bound)
        self._start_regime = self.regime = regime
        self._events = []
        self._reachable = deepcopy(self._initial)

    @property
    def members(self):
        return sorted(mid for mid, intervals in self._reachable.items() if intervals)

    def state_intervals(self, mid):
        """Exact interval union (immutable endpoints), never a probability row."""
        return list(self._reachable[mid])

    def update(self, u, y, *, config):
        u, y, key = _q(u), _q(y), _config(config)
        # Validate every model, including previously excluded ones, to distinguish
        # an unsupported instrument from evidence against a physical model.
        if any(key not in m['configs'] for m in self._models.values()):
            raise ValueError('observation configuration not modeled by the complete family')
        staged = {}
        before = set(self.members)
        for mid, m in self._models.items():
            a, b, c = m['dynamics']
            scale, offset = m['configs'][key]
            observation = None
            if scale:
                ends = ((y - self._measurement - offset) / scale,
                        (y + self._measurement - offset) / scale)
                observation = min(ends), max(ends)
            impossible = not scale and abs(y - offset) > self._measurement
            intervals = []
            for lo, hi in self._reachable[mid]:
                ends = a * lo + b * u + c, a * hi + b * u + c
                lower, upper = min(ends) - self._process, max(ends) + self._process
                if impossible:
                    continue
                if observation is not None:
                    lower, upper = max(lower, observation[0]), min(upper, observation[1])
                if lower <= upper:
                    intervals.append((lower, upper))
            staged[mid] = _merge(intervals)
        self._reachable = staged
        self._events.append(dict(kind='observation', regime=self.regime, u=u, y=y,
                                 config=dict(config)))
        members = self.members
        return dict(members=members, removed=sorted(before - set(members)),
                    empty=not members, regime=self.regime)

    def cut_regime(self, reason):
        _name(reason)
        self.regime += 1
        self._reachable = deepcopy(self._initial)
        self._events.append(dict(kind='regime-cut', regime=self.regime, reason=reason))
        return self.regime

    def admission_models(self, registry):
        """Select trusted S2 kernels by exact id/version; never derive a prior.

        Caller supplies explicit probabilistic kernels and beliefs separately.
        Interval membership alone supplies neither. Empty membership stays empty.
        """
        selected = []
        for mid in self.members:
            model = registry.get(mid)
            if not isinstance(model, dict) or model.get('id') != mid or model.get('version') != self._models[mid]['version']:
                raise ValueError('S2 registry is missing the matching candidate version')
            selected.append(dict(model))
        return selected

    def _setup(self):
        return _pack(dict(models={mid: dict(version=m['version'], dynamics=m['dynamics'],
            configs=[dict(id=k[0], version=k[1], scale=v[0], offset=v[1])
                     for k, v in sorted(m['configs'].items())]) for mid, m in self._models.items()},
            initial=self._initial, process=self._process, measurement=self._measurement,
            start_regime=self._start_regime))

    def snapshot_state(self):
        return dict(schema=1, setup=self._setup(), regime=self.regime,
                    events=_pack(self._events), reachable=_pack(self._reachable))

    def restore_state(self, state):
        """Validate/replay a JSON snapshot before adopting any mutable state."""
        def exact(left, right):
            # Python structural equality conflates True, 1 and 1.0. Persisted
            # type identity is part of this schema, not a numeric approximation.
            try:
                return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)
            except (TypeError, ValueError) as exc:
                raise ValueError('snapshot must contain finite JSON values') from exc
        if (not isinstance(state, dict) or set(state) != {'schema', 'setup', 'regime', 'events', 'reachable'}
                or type(state['schema']) is not int or state['schema'] != 1
                or not exact(state['setup'], self._setup()) or not isinstance(state['events'], list)):
            raise ValueError('model-set snapshot/setup mismatch')
        trial = deepcopy(self)
        trial.regime = self._start_regime
        trial._events = []
        trial._reachable = deepcopy(self._initial)
        for event in _unpack(state['events']):
            if not isinstance(event, dict):
                raise ValueError('invalid history event')
            if event.get('kind') == 'regime-cut' and set(event) == {'kind', 'regime', 'reason'}:
                trial.cut_regime(event['reason'])
            elif event.get('kind') == 'observation' and set(event) == {'kind', 'regime', 'u', 'y', 'config'}:
                trial.update(event['u'], event['y'], config=event['config'])
            else:
                raise ValueError('unknown model-set history event')
            if type(event['regime']) is not int or event['regime'] != trial.regime:
                raise ValueError('invalid causal regime ordering')
        if not exact(trial.snapshot_state(), state):
            raise ValueError('snapshot state differs from history replay')
        self.regime, self._events, self._reachable = trial.regime, trial._events, trial._reachable
