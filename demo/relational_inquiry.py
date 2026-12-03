"""Bounded S6 hypothesis grammar, not an engine ontology or SQL executor.

All controls may use this grammar and the same catalog/schema observations.
Rules are supplied inductive bias. Enumeration discovers which distinctions
fit evidence; it does not invent arbitrary predicates or prove causality.
"""
from copy import deepcopy
from itertools import combinations, product
import math

from brainos.cognition.inquiry import finite_probe_value
from brainos.cognition.modelset import FiniteModelSet
from brainos.kernel.contracts import Refused, digest


VERSION = 'finite-relational-1'
CONFIG = {'id': 'probe', 'version': '1'}


def row(values):
    if (not isinstance(values, (list, tuple)) or len(values) != 2
            or any(v is not None and (type(v) is not int or not -2**31 <= v < 2**31) for v in values)):
        raise Refused('two bounded integer/null values required')
    return list(values)


def catalog_data(catalog):
    if (not isinstance(catalog, dict) or set(catalog) != {'estate', 'revision', 'entities', 'write_targets'}
            or not isinstance(catalog['estate'], str) or not catalog['estate']
            or type(catalog['revision']) is not int or catalog['revision'] < 0
            or not isinstance(catalog['entities'], list) or len(catalog['entities']) != 2
            or not isinstance(catalog['write_targets'], list) or len(catalog['write_targets']) != 1):
        raise Refused('bounded observed relational catalog required')
    entities = {}
    for entity in catalog['entities']:
        if (not isinstance(entity, dict) or set(entity) != {'name', 'columns', 'rows'}
                or not isinstance(entity['name'], str) or not entity['name']
                or entity['name'] in entities or not isinstance(entity['columns'], list)
                or len(entity['columns']) != 2 or len(set(entity['columns'])) != 2
                or any(not isinstance(c, str) or not c for c in entity['columns'])
                or not isinstance(entity['rows'], list) or len(entity['rows']) > 64):
            raise Refused('bounded two-column observed entities required')
        for values in entity['rows']:
            row(values)
        entities[entity['name']] = entity
    target = catalog['write_targets'][0]
    if not isinstance(target, str) or target not in entities:
        raise Refused('observed write target is unavailable')
    return entities, target


def _indices(value):
    if (not isinstance(value, list) or not 1 <= len(value) <= 2
            or any(type(i) is not int or i not in (0, 1) for i in value)
            or len(set(value)) != len(value)):
        raise Refused('bounded distinct column positions required')
    return value


def validate_rule(rule, catalog):
    entities, target = catalog_data(catalog)
    if (not isinstance(rule, dict) or set(rule) != {'atoms'}
            or not isinstance(rule['atoms'], list) or len(rule['atoms']) > 2):
        raise Refused('at most two declared predicate atoms required')
    seen = set()
    for atom in rule['atoms']:
        if not isinstance(atom, dict):
            raise Refused('typed predicate data required')
        kind = atom.get('kind')
        if kind == 'member':
            if set(atom) != {'kind', 'columns', 'entity', 'source_columns'}:
                raise Refused('membership predicate fields differ')
            indices, source = _indices(atom['columns']), _indices(atom['source_columns'])
            if (len(indices) != len(source) or not isinstance(atom['entity'], str)
                    or atom['entity'] not in entities or atom['entity'] == target):
                raise Refused('membership must reference an observed other entity')
        elif kind == 'unique':
            if set(atom) != {'kind', 'columns'}:
                raise Refused('uniqueness predicate fields differ')
            _indices(atom['columns'])
        elif kind == 'ordered':
            if set(atom) != {'kind', 'columns'} or _indices(atom['columns']) not in ([0, 1], [1, 0]):
                raise Refused('ordered pair predicate required')
        elif kind == 'nonnull':
            if set(atom) != {'kind', 'columns'} or len(_indices(atom['columns'])) != 1:
                raise Refused('single non-null column predicate required')
        else:
            raise Refused('unregistered relational predicate')
        identity = digest(atom)
        if identity in seen:
            raise Refused('duplicate predicate atom')
        seen.add(identity)
    return deepcopy(rule)


def predict(candidate, query):
    if not isinstance(query, dict) or set(query) != {'catalog', 'row'}:
        raise Refused('explicit observed catalog and candidate row required')
    catalog = query['catalog']
    values = row(query['row'])
    entities, target = catalog_data(catalog)
    rule = validate_rule(candidate['payload'], catalog)
    for atom in rule['atoms']:
        projected = tuple(values[i] for i in atom['columns'])
        kind = atom['kind']
        if kind == 'nonnull':
            accepted = projected[0] is not None
        elif any(value is None for value in projected):
            # SQLite FK, UNIQUE and comparison CHECK behavior; NOT NULL is
            # separate. This supplied semantic primitive must be disclosed.
            accepted = True
        elif kind == 'member':
            existing = {tuple(r[i] for i in atom['source_columns'])
                        for r in entities[atom['entity']]['rows']}
            accepted = projected in existing
        elif kind == 'unique':
            existing = {tuple(r[i] for i in atom['columns']) for r in entities[target]['rows']}
            accepted = projected not in existing
        else:
            accepted = projected[0] <= projected[1]
        if not accepted:
            return False
    return True


def candidates(catalog):
    entities, target = catalog_data(catalog)
    source = next(name for name in entities if name != target)
    atoms = []
    for left, right in product((0, 1), repeat=2):
        atoms.append(dict(kind='member', columns=[left], entity=source, source_columns=[right]))
    for order in ([0, 1], [1, 0]):
        atoms.append(dict(kind='member', columns=[0, 1], entity=source, source_columns=order))
        atoms.append(dict(kind='ordered', columns=order))
    for columns in ([0], [1], [0, 1]):
        atoms.append(dict(kind='unique', columns=columns))
    for column in (0, 1):
        atoms.append(dict(kind='nonnull', columns=[column]))
    rules = [dict(atoms=[])]
    rules.extend(dict(atoms=[atom]) for atom in atoms)
    rules.extend(dict(atoms=list(pair)) for pair in combinations(atoms, 2))
    return [dict(id=digest(rule), version=VERSION, payload=rule) for rule in rules]


def new_models(catalog):
    return FiniteModelSet(candidates(catalog), predict=predict, configurations=[CONFIG])


def query_rows(catalog):
    """Explore values already encountered, null and bounded adjacent values."""
    entities, _ = catalog_data(catalog)
    observed = sorted({v for entity in entities.values() for values in entity['rows']
                       for v in values if v is not None})
    if len(observed) > 6:
        observed = observed[:3] + observed[-3:]
    novel = next((v for v in range(8) if v not in observed), 8)
    values = [None] + observed + [novel]
    return [list(pair) for pair in product(values, repeat=2)]  # at most 64


def choose_probe(models, catalog, rows, *, decisions, cost):
    """One-step EVSI under an explicit uniform *design* prior, not truth odds.

    Downstream decisions independently label at most 64 declared future rows. Cost
    is in that same utility unit. Unknown-unknown value is not fabricated.
    Caller admits the bounded computation and observations separately.
    """
    catalog_data(catalog)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise Refused('one to 64 possible probes required')
    if not isinstance(decisions, list) or not 1 <= len(decisions) <= 64:
        raise Refused('one to 64 future decision opportunities required')
    if type(cost) not in (int,float) or not math.isfinite(cost) or cost < 0:
        raise Refused('finite nonnegative inquiry utility cost required')
    rows, decisions = [row(r) for r in rows], [row(r) for r in decisions]
    if not models.members:
        return dict(status='inconsistent-model-set', selected=None, alternatives=[])
    prior = {mid: 1 / len(models.members) for mid in models.members}
    future = [models.predictions(dict(catalog=catalog, row=r), config=CONFIG) for r in decisions]
    alternatives = []
    for values in rows:
        predictions = models.predictions(dict(catalog=catalog, row=values), config=CONFIG)
        likelihood = {mid: {'accept': int(value), 'reject': int(not value)}
                      for mid, value in predictions.items()}
        # There is no coupling constraint between future binary labels, so
        # max(sum utility) = sum(max utility), before and after observing.
        # This is the exact factorization of the 2**N joint decision set.
        parts = [finite_probe_value(prior, likelihood,
            {str(label): {mid: int(label == outcome[mid]) for mid in models.members}
             for label in (False,True)}, cost=0,
            unit='correct-future-decisions', pure_observation=True) for outcome in future]
        if all(part['status']=='known' for part in parts):
            evsi = math.fsum(part['evsi'] for part in parts)
            value = dict(status='known',reason='exact factorized finite decision value under design prior',
                unit='correct-future-decisions',evsi=evsi,net=evsi-cost,
                information_bits=parts[0]['information_bits'])
        else:
            value = dict(status='unknown',reason='finite decision valuation failed',net=None,evsi=None,
                         information_bits=None,unit='correct-future-decisions')
        alternatives.append(dict(row=values, value=value))
    known = [a for a in alternatives if a['value']['status'] == 'known']
    best = max(known, key=lambda a: (a['value']['net'], a['value']['information_bits'])) if known else None
    if best is None or best['value']['net'] <= 1e-12:
        return dict(status='no-positive-one-step-value', selected=None, alternatives=alternatives)
    return dict(status='selected', selected=deepcopy(best), alternatives=alternatives)


def consensus(models, catalog, values):
    predictions = models.predictions(dict(catalog=catalog, row=row(values)), config=CONFIG)
    outcomes = set(predictions.values())
    return next(iter(outcomes)) if len(outcomes) == 1 else None


def check_semantic_rule(proposal, catalog, observations):
    """Check typed proposal against supplied observations, never certify it.

    Receipt authentication remains the caller's job. Passing observed cases
    only means not-yet-refuted, and never removes competing model candidates.
    """
    if (not isinstance(proposal, dict) or set(proposal) != {'kind', 'statement', 'payload'}
            or proposal['kind'] not in {'hypothesis', 'procedure'}):
        raise Refused('typed semantic rule proposal required')
    rule = validate_rule(proposal['payload'], catalog)
    failed = []
    if not isinstance(observations, list) or len(observations) > 512:
        raise Refused('bounded observed counterexamples required')
    for observation in observations:
        if type(observation.get('accepted')) is not bool:
            raise Refused('actual explicit observation outcome required')
        if predict({'payload': rule}, {'catalog': catalog, 'row': observation['row']}) != observation['accepted']:
            failed.append(deepcopy(observation))
    return dict(status='refuted' if failed else 'not-yet-refuted',
                rule=rule, counterexamples=failed, qualified=False)
