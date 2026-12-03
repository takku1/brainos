"""Finite pure-observation inquiry value (doc 127 S1), without dispatch.

Information bits are diagnostic. EVSI is gross decision benefit; net subtracts
the declared inquiry cost once. Values are conditional on supplied models,
common downstream decisions and a pure, negligible-time observation.
"""
import math

from ..kernel.contracts import Refused
from ..kernel.proposals import validate_proposal_v2


def _number(value, *, nonnegative=False):
    return (type(value) in (int, float) and math.isfinite(value)
            and (not nonnegative or value >= 0))


def _distribution(row, name):
    if (not isinstance(row, dict) or not row
            or any(not isinstance(k, str) or not k or not _number(v, nonnegative=True)
                   for k, v in row.items())
            or not math.isclose(math.fsum(row.values()), 1.0, rel_tol=0, abs_tol=1e-12)):
        raise ValueError(name + ' must be a finite normalized distribution')
    # Correct only admitted floating-point summation drift, not arbitrary inputs.
    total = math.fsum(row.values())
    return {k: v / total for k, v in row.items()}


def finite_probe_value(prior, likelihood, utility, *, cost, unit, pure_observation):
    """Return exact finite IG/EVSI or explicit unknown/no numeric estimate."""
    out = dict(status='unknown', reason=None, unit=unit,
               information_bits=None, evsi=None, net=None,
               decision_set=[], best_prior_action=None)
    if pure_observation is False:
        out.update(status='trajectory-comparison-required',
                   reason='state-changing or time-consuming inquiry needs full trajectories')
        return out
    if pure_observation is not True:
        out['reason'] = 'pure_observation must be explicitly True or False'
        return out
    try:
        if not isinstance(unit, str) or not unit or not _number(cost, nonnegative=True):
            raise ValueError('finite nonnegative cost and declared utility unit required')
        prior = _distribution(prior, 'prior')
        hypotheses = sorted(prior)
        if not isinstance(likelihood, dict) or set(likelihood) != set(prior):
            raise ValueError('likelihood must cover exactly the prior hypotheses')
        likelihood = {h: _distribution(likelihood[h], 'likelihood') for h in hypotheses}
        outcomes = sorted(likelihood[hypotheses[0]])
        if any(set(row) != set(outcomes) for row in likelihood.values()):
            raise ValueError('likelihood rows require a common outcome support')
        if (not isinstance(utility, dict) or not utility
                or any(not isinstance(a, str) or not a or not isinstance(row, dict)
                       or set(row) != set(prior) or not all(_number(u) for u in row.values())
                       for a, row in utility.items())):
            raise ValueError('every named decision requires a finite utility for every hypothesis')
        decisions = sorted(utility)
        prior_values = {a: math.fsum(prior[h] * utility[a][h] for h in hypotheses)
                        for a in decisions}
        best = max(decisions, key=prior_values.get)
        informed, information = [], []
        for y in outcomes:
            joint = {h: prior[h] * likelihood[h][y] for h in hypotheses}
            mass = math.fsum(joint.values())
            if not mass:
                continue
            # Joint masses avoid dividing tiny observation probabilities.
            informed.append(max(math.fsum(joint[h] * utility[a][h] for h in hypotheses)
                                for a in decisions))
            information.extend(joint[h] * math.log2(likelihood[h][y] / mass)
                               for h in hypotheses if joint[h] > 0)
        evsi = math.fsum(informed) - prior_values[best]
        bits = math.fsum(information)
        # Floating cancellation at exact zero is not negative information value.
        tolerance = 1e-12 * max(1, abs(prior_values[best]), abs(math.fsum(informed)))
        if evsi < -tolerance or bits < -1e-12:
            raise ValueError('finite arithmetic violated information-value bounds')
        evsi, bits = max(0.0, evsi), max(0.0, bits)
        net = evsi - cost
        if not all(math.isfinite(v) for v in (evsi, bits, net)):
            raise ValueError('inquiry arithmetic exceeds finite range')
        return dict(status='known', reason='exact conditional value in supplied finite model',
                    unit=unit, information_bits=bits, evsi=evsi, net=net,
                    decision_set=decisions, best_prior_action=best)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError) as exc:
        out['reason'] = str(exc)
        return out


def as_proposal_valuation(value, *, horizon, risk, rates):
    """Build a validated v2 block; benefit is gross EVSI, never net + bits.

    The caller must supply resource quantities/conversions matching inquiry
    cost exactly once. uncertainty=0 is conditional arithmetic, not empirical
    certainty about model adequacy. Unknown values retain None fields.
    """
    if not isinstance(value, dict) or not isinstance(value.get('unit'), str) or not value['unit']:
        raise Refused('declared inquiry utility unit required')
    known = value.get('status') == 'known'
    valuation = dict(status='known' if known else 'unknown',
                     reason=value.get('reason') or 'inquiry value unavailable',
                     benefit=value.get('evsi') if known else None,
                     uncertainty=0.0 if known else None, risk=risk,
                     horizon=horizon, unit=value['unit'], rates=rates)
    if not isinstance(rates, dict) or not rates:
        raise Refused('resource conversion rates required')
    # Use the actual v2 validator rather than duplicating its numeric/schema rules.
    validate_proposal_v2(dict(schema=2, id='inquiry-validation', objective='value',
        candidate='investigate', principal='validation', purpose='validation',
        activity='validation', operation='investigate', context_epoch=0, versions={},
        evidence=[], reference={'id': 'continue', 'version': 'validation'},
        resources={k: 0 for k in rates}, future_resources={k: 0 for k in rates},
        valuation=valuation, trial={'limit': 1, 'stop': 'cap', 'evaluate': 'independent',
                                  'promote': 'qualified'},
        recovery_owner='validation', conflict='validation'))
    return valuation
