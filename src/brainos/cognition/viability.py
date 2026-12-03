"""Exact finite-horizon witness checking (doc 127 S2), without dispatch.

Trusted, deterministic callbacks supply finite kernels and observable-history
policies. No policy sees a model id or latent state. Certification is conditional
on these models; it is neither authority nor an infinite-horizon guarantee.
"""
import math
from fractions import Fraction


class _Exhausted(Exception):
    pass


class _Meter:
    def __init__(self, limit=None):
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError('budget must be a nonnegative integer')
        self.limit, self.used = limit, 0

    def tick(self):
        if self.limit is not None and self.used >= self.limit:
            raise _Exhausted
        self.used += 1


def _quantity(value):
    if type(value) not in (int, float, Fraction) or not math.isfinite(value) or value < 0:
        raise ValueError('probabilities must be finite nonnegative numbers')
    return Fraction(str(value)) if isinstance(value, float) else Fraction(value)


def _distribution(row, meter):
    if not isinstance(row, dict) or not row:
        raise ValueError('a nonempty finite distribution is required')
    result = {}
    for key, value in row.items():
        meter.tick()  # Include zero entries: enumeration is still work.
        result[key] = _quantity(value)
    total = sum(result.values())
    if not total or abs(total - 1) > Fraction(1, 10**12):
        raise ValueError('distribution must sum to one')
    # Only summation drift within the declared input tolerance is normalized.
    return {key: value / total for key, value in result.items() if value}


def _named(record, *, model=False):
    if (not isinstance(record, dict) or not isinstance(record.get('id'), str)
            or not record['id'] or not isinstance(record.get('version'), str)
            or not record['version']):
        raise ValueError('model and continuation require nonempty id/version strings')
    names = ('step', 'observe') if model else ('policy',)
    if not all(callable(record.get(name)) for name in names):
        raise ValueError('trusted kernel/policy callbacks required')


def _settings(horizon, include_now, viable):
    if type(horizon) is not int or horizon < 0:
        raise ValueError('horizon must be a nonnegative integer')
    if type(include_now) is not bool or not callable(viable):
        raise ValueError('explicit include_now and trusted viability predicate required')


def _survival(model, policy, belief, horizon, viable, include_now, meter):
    # Each branch carries observable history; once failed, it is never revived.
    branches = [(state, (), mass) for state, mass in _distribution(belief, meter).items()]
    safe_mass = Fraction(0)
    stack = [(state, history, mass, 0) for state, history, mass in branches]
    while stack:
        state, history, mass, depth = stack.pop()
        meter.tick()
        if depth or include_now:
            safe = viable(state)
            if type(safe) is not bool:
                raise ValueError('viable must return a bool')
            if not safe:
                continue
        if depth == horizon:
            safe_mass += mass
            continue
        action = policy(history)
        transitions = _distribution(model['step'](state, action), meter)
        for successor, p in transitions.items():
            if depth + 1 == horizon:
                # No later decision needs an observation at the terminal state.
                stack.append((successor, history, mass * p, depth + 1))
                continue
            observations = _distribution(model['observe'](successor), meter)
            for observation, likelihood in observations.items():
                stack.append((successor, history + ((action, observation),),
                              mass * p * likelihood, depth + 1))
    return safe_mass


def _history_policy(continuation):
    cache = {}

    def policy(history):
        if history not in cache:
            action = continuation['policy'](history)
            hash(action)  # Histories require immutable/hashable action tokens.
            cache[history] = action
        return cache[history]
    return policy


def path_survival(model, continuation, *, belief, horizon, viable, include_now):
    """Return finite path survival, rejecting malformed inputs with ValueError.

    Horizon counts transitions. include_now=False excludes only the initial
    state. History starts empty and then contains (action, observation) pairs.
    No initial observation or latent state is exposed. Trusted callbacks must
    terminate and remain pure; this convenience evaluator has no search cap.
    """
    _named(model, model=True)
    _named(continuation)
    _settings(horizon, include_now, viable)
    return float(_survival(model, _history_policy(continuation), belief, horizon,
                           viable, include_now, _Meter()))


def admit(action, *, models, belief_by_model, continuations, horizon, viable,
          epsilon, include_now, budget, model_weights=None):
    """Certify ONE supplied continuation across ALL models within a work cap.

    No mutation or authority check occurs here. Caller checks authority first
    and dispatches only under the certified model/policy versions. budget counts
    branch visits and distribution entries, NOT FLOPs or callback runtime.
    Optional normalized model_weights produce a diagnostic mixture only.
    Unknown, failed, exhausted and empty searches never admit. One complete
    witness suffices; remaining alternatives need not be enumerated.
    """
    out = dict(admitted=False, status='invalid-input', reason=None, witness=None,
               worst_case=None, mixture=None, per_model={}, explored=0,
               evaluations=[], model_versions={}, horizon=horizon,
               include_now=include_now)
    meter = None
    try:
        if type(budget) is not int or budget < 0:
            raise ValueError('admission requires a finite nonnegative integer search budget')
        meter = _Meter(budget)
        _settings(horizon, include_now, viable)
        if horizon < 1:
            raise ValueError('action admission needs at least one transition')
        epsilon = _quantity(epsilon)
        if epsilon > 1:
            raise ValueError('epsilon must be between zero and one')
        if not isinstance(models, (list, tuple)) or not isinstance(continuations, (list, tuple)):
            raise ValueError('finite model and continuation sequences required')
        if not models:
            out.update(status='inconsistent-model-set', reason='empty model set requires investigation')
            return out
        for model in models:
            _named(model, model=True)
        for continuation in continuations:
            _named(continuation)
        ids = [model['id'] for model in models]
        if len(set(ids)) != len(ids) or len({c['id'] for c in continuations}) != len(continuations):
            raise ValueError('duplicate model or continuation identity')
        out['model_versions'] = {m['id']: m['version'] for m in models}
        if not isinstance(belief_by_model, dict) or set(belief_by_model) != set(ids):
            raise ValueError('beliefs must cover exactly the model set')
        weights = None
        if model_weights is not None:
            if not isinstance(model_weights, dict) or set(model_weights) != set(ids):
                raise ValueError('mixture weights must cover exactly the model set')
            weights = _distribution(model_weights, meter)
        best = None
        for continuation in continuations:
            meter.tick()  # Candidate examination also costs search work.
            policy = _history_policy(continuation)  # ONE cache across every model.
            if policy(()) != action:
                out['evaluations'].append(dict(id=continuation['id'], status='different-first-action'))
                continue
            values = {m['id']: _survival(m, policy, belief_by_model[m['id']], horizon,
                                        viable, include_now, meter) for m in models}
            worst = min(values.values())
            mixture = (sum(weights.get(mid, 0) * p for mid, p in values.items())
                       if weights is not None else None)
            evaluation = dict(id=continuation['id'], version=continuation['version'],
                              status='checked', worst_case=float(worst),
                              mixture=float(mixture) if mixture is not None else None,
                              per_model={mid: float(p) for mid, p in values.items()})
            out['evaluations'].append(evaluation)
            if best is None or worst > best:
                best = worst
                out.update({key: evaluation[key] for key in ('worst_case', 'mixture', 'per_model')})
            # Exact rational comparison: tiny failure mass cannot round into a certificate.
            if worst >= 1 - epsilon:
                out.update(admitted=True, status='certified', reason='common finite-horizon witness',
                           witness={'id': continuation['id'], 'version': continuation['version']})
                return out
        out.update(status='no-certified-continuation',
                   reason='supplied witnesses do not certify; this is not proof of unsafety')
    except _Exhausted:
        out.update(status='search-exhausted', reason='enumeration budget exhausted')
    except (ValueError, TypeError, OverflowError) as exc:
        out.update(status='invalid-input', reason=str(exc))
    except Exception as exc:
        out.update(status='evaluation-failed', reason=f'{type(exc).__name__}: {exc}')
    finally:
        if meter is not None:
            out['explored'] = meter.used
    return out
