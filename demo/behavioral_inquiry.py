"""Learner representations for the S6 behavioural environments (doc 144).

Two representations, both fixed before held-out evaluation:

- G1, the existing finite relational grammar (``relational_inquiry``),
  applied by *role*: the non-target entity is ``@source`` rather than a
  table name, so a rule can transfer between renamed instances.
- E, a bounded expression language over the written row, observed entities
  and observed components, with SQL CHECK three-valued semantics: a write is
  predicted accepted unless the expression is definitely false. Documentation
  translation and semantic proposals compile into E; E is never enumerated.

Nothing here reads the environment's private state, its family spec or the
evaluator oracle. Inputs are governed observation data only.
"""
from copy import deepcopy
import math

from brainos.cognition.modelset import FiniteModelSet
from brainos.kernel.contracts import Refused, digest
from demo import relational_inquiry as g1

VERSION = 'behavioral-2'
CONFIG = g1.CONFIG
MAX_NODES, MAX_DEPTH = 40, 6
CMP = {'<': lambda a, b: a < b, '<=': lambda a, b: a <= b, '==': lambda a, b: a == b,
       '!=': lambda a, b: a != b, '>=': lambda a, b: a >= b, '>': lambda a, b: a > b}


# ------------------------------------------------------------------ helpers
def roles(catalog):
    entities, target = g1.catalog_data(catalog)
    source = next(name for name in entities if name != target)
    return entities, target, source


def _to_role(rule, source):
    out = deepcopy(rule)
    for atom in out['atoms']:
        if atom.get('kind') == 'member':
            atom['entity'] = '@source' if atom['entity'] == source else atom['entity']
    return out


def _from_role(rule, source):
    out = deepcopy(rule)
    for atom in out['atoms']:
        if atom.get('kind') == 'member':
            atom['entity'] = source if atom['entity'] == '@source' else atom['entity']
    return out


def candidate(payload, origin):
    """A typed model candidate; identity ignores where it came from."""
    if set(payload) not in ({'g1'}, {'expr'}):
        raise Refused('typed representation payload required')
    return dict(id=digest(payload), version=VERSION, payload=dict(payload)), origin


# -------------------------------------------------------- E: validation
def _term(t, depth, count):
    count[0] += 1
    if depth > MAX_DEPTH or count[0] > MAX_NODES or not isinstance(t, dict) or len(t) != 1:
        raise Refused('bounded expression term required')
    (op, arg), = t.items()
    if op == 'col':
        if arg not in (0, 1) or type(arg) is not int:
            raise Refused('column 0 or 1 required')
    elif op == 'const':
        if type(arg) is not int or abs(arg) > 10**6:
            raise Refused('bounded integer constant required')
    elif op in ('add', 'sub', 'mul'):
        if not isinstance(arg, list) or len(arg) != 2:
            raise Refused('binary arithmetic required')
        for a in arg:
            _term(a, depth + 1, count)
    elif op == 'mod':
        if (not isinstance(arg, list) or len(arg) != 2 or type(arg[1]) is not int
                or not 1 <= arg[1] <= 1000):
            raise Refused('modulus 1..1000 required')
        _term(arg[0], depth + 1, count)
    else:
        raise Refused('unregistered expression term')


def _setref(s):
    if not isinstance(s, dict) or len(s) != 1:
        raise Refused('set reference required')
    (name, cols), = s.items()
    if name == 'registry':
        if cols is not True:
            raise Refused('registry reference takes true')
    elif name in ('source', 'target'):
        if (not isinstance(cols, list) or not 1 <= len(cols) <= 2
                or any(type(c) is not int or c not in (0, 1) for c in cols)):
            raise Refused('entity columns 0/1 required')
    else:
        raise Refused('unknown set reference')


def validate_expr(e, depth=0, count=None):
    count = count if count is not None else [0]
    count[0] += 1
    if depth > MAX_DEPTH or count[0] > MAX_NODES or not isinstance(e, dict) or len(e) != 1:
        raise Refused('bounded expression required')
    (op, arg), = e.items()
    if op in ('and', 'or'):
        if not isinstance(arg, list) or not 1 <= len(arg) <= 6:
            raise Refused('one to six operands required')
        for a in arg:
            validate_expr(a, depth + 1, count)
    elif op == 'not':
        validate_expr(arg, depth + 1, count)
    elif op == 'implies':
        if not isinstance(arg, list) or len(arg) != 2:
            raise Refused('implication needs two operands')
        for a in arg:
            validate_expr(a, depth + 1, count)
    elif op == 'cmp':
        if not isinstance(arg, list) or len(arg) != 3 or arg[0] not in CMP:
            raise Refused('comparison [op, term, term] required')
        _term(arg[1], depth + 1, count)
        _term(arg[2], depth + 1, count)
    elif op == 'in':
        if not isinstance(arg, list) or len(arg) != 2 or not isinstance(arg[0], list):
            raise Refused('membership [terms, set] required')
        for t in arg[0]:
            _term(t, depth + 1, count)
        _setref(arg[1])
        cols = next(iter(arg[1].values()))
        if cols is not True and len(cols) != len(arg[0]):
            raise Refused('membership arity differs')
        if cols is True and len(arg[0]) != 1:
            raise Refused('registry membership is single-valued')
    elif op == 'null':
        _term(arg, depth + 1, count)
    elif op == 'count_lt':
        if (not isinstance(arg, dict) or set(arg) != {'column', 'limit'}
                or arg['column'] not in (0, 1) or type(arg['limit']) is not int
                or not 1 <= arg['limit'] <= 64):
            raise Refused('count_lt {column, limit} required')
    elif op == 'true':
        if arg is not True:
            raise Refused('true takes true')
    else:
        raise Refused('unregistered expression operator')
    return deepcopy(e)


# -------------------------------------------------------- E: evaluation
def _value(t, row):
    (op, arg), = t.items()
    if op == 'col':
        return row[arg]
    if op == 'const':
        return arg
    if op == 'mod':
        v = _value(arg[0], row)
        return None if v is None else v % arg[1]
    a, b = _value(arg[0], row), _value(arg[1], row)
    if a is None or b is None:
        return None
    return a + b if op == 'add' else a - b if op == 'sub' else a * b


def _eval(e, row, ctx):
    (op, arg), = e.items()
    if op == 'true':
        return True
    if op == 'and':
        vals = [_eval(a, row, ctx) for a in arg]
        return False if False in vals else None if None in vals else True
    if op == 'or':
        vals = [_eval(a, row, ctx) for a in arg]
        return True if True in vals else None if None in vals else False
    if op == 'not':
        v = _eval(arg, row, ctx)
        return None if v is None else not v
    if op == 'implies':   # three-valued: (not a) or b
        return _eval({'or': [{'not': arg[0]}, arg[1]]}, row, ctx)
    if op == 'cmp':
        a, b = _value(arg[1], row), _value(arg[2], row)
        return None if a is None or b is None else CMP[arg[0]](a, b)
    if op == 'null':
        return _value(arg, row) is None
    if op == 'count_lt':
        v = row[arg['column']]
        if v is None:
            return None
        return sum(1 for r in ctx['target'] if r[arg['column']] == v) < arg['limit']
    if op == 'in':
        vals = [_value(t, row) for t in arg[0]]
        if any(v is None for v in vals):
            return None
        (name, cols), = arg[1].items()
        if name == 'registry':
            if ctx.get('registry') is None:
                return None     # component not observed: no claim either way
            return vals[0] in ctx['registry']
        rows = ctx['source'] if name == 'source' else ctx['target']
        return any([r[c] for c in cols] == vals for r in rows)
    raise Refused('unregistered expression operator')


def predict(cand, query):
    """Unified prediction for FiniteModelSet: G1 by role, or E."""
    if not isinstance(query, dict) or set(query) != {'catalog', 'row', 'registry'}:
        raise Refused('catalog, row and observed registry required')
    catalog, values = query['catalog'], g1.row(query['row'])
    entities, target, source = roles(catalog)
    payload = cand['payload']
    if 'g1' in payload:
        return g1.predict(dict(payload=_from_role(payload['g1'], source)),
                          dict(catalog=catalog, row=values))
    ctx = dict(source=entities[source]['rows'], target=entities[target]['rows'],
               registry=query['registry'])
    return _eval(validate_expr(payload['expr']), values, ctx) is not False


# ----------------------------------------------- documentation translation
def translate(formal, columns, reference, reference_columns):
    """Neutral constraint vocabulary -> E. Returns None when untranslatable.

    This is reading documentation, not knowing the environment: the
    vocabulary is what the environment publishes, and anything unknown is
    reported untranslatable rather than guessed.
    """
    if formal is None:
        return None
    if formal == {}:
        return {'true': True}
    index = {name: i for i, name in enumerate(columns)}
    parts = []
    try:
        for key, spec in formal.items():
            if key == 'allOf':
                sub = [translate(s, columns, reference, reference_columns) for s in spec]
                if any(s is None for s in sub):
                    return None
                parts.extend(sub)
            elif key == 'foreignKey':
                if spec['references'] != reference:
                    return None
                parts.append({'in': [[{'col': index[c]} for c in spec['columns']],
                                     {'source': [reference_columns.index(c)
                                                 for c in spec['referencedColumns']]}]})
            elif key == 'unique':
                cols = [index[c] for c in spec]
                parts.append({'not': {'in': [[{'col': c} for c in cols], {'target': cols}]}})
            elif key == 'lessOrEqual':
                parts.append({'cmp': ['<=', {'col': index[spec[0]]}, {'col': index[spec[1]]}]})
            elif key == 'required':
                parts.extend({'not': {'null': {'col': index[c]}}} for c in spec)
            elif key == 'minimum':
                parts.extend({'cmp': ['>=', {'col': index[c]}, {'const': v}]} for c, v in spec.items())
            elif key == 'maximum':
                parts.extend({'cmp': ['<=', {'col': index[c]}, {'const': v}]} for c, v in spec.items())
            elif key == 'sumModulo':
                parts.append({'cmp': ['==', {'mod': [{'add': [{'col': 0}, {'col': 1}]}, spec['modulus']]},
                                      {'const': spec['remainder']}]})
            elif key == 'maxRowsPerValue':
                parts.extend({'count_lt': {'column': index[c], 'limit': v}} for c, v in spec.items())
            elif key == 'registeredIn':
                parts.append({'in': [[{'col': index[spec['column']]}], {'registry': True}]})
            elif key == 'if':
                then = translate(formal['then'], columns, reference, reference_columns)
                guard = translate(spec, columns, reference, reference_columns)
                if guard is None or then is None:
                    return None
                parts.append({'implies': [guard, then]})
            elif key == 'then':
                continue
            else:
                return None
    except (KeyError, ValueError, TypeError, IndexError):
        return None
    if not parts:
        return None
    expr = parts[0] if len(parts) == 1 else {'and': parts}
    try:
        return validate_expr(expr)
    except Refused:
        return None


# --------------------------------------------------------- model sets
def grammar(catalog):
    """G1 by role: the existing finite family, unchanged in content."""
    _, _, source = roles(catalog)
    return [candidate({'g1': _to_role(c['payload'], source)}, 'grammar')[0]
            for c in g1.candidates(catalog)]


def model_set(candidates):
    seen, unique = set(), []
    for c in candidates:
        if c['id'] not in seen:
            seen.add(c['id'])
            unique.append(c)
    return FiniteModelSet(unique[:128], predict=predict, configurations=[CONFIG], max_evidence=512)


def prior_for(models, informed, weight=0.5):
    """Frozen design prior: informed candidates (schema, docs, retained,
    verified proposals) share ``weight``; the rest share the remainder."""
    members = list(models.members)
    lead = [m for m in members if m in informed]
    rest = [m for m in members if m not in informed]
    if not lead or not rest:
        return {m: 1 / len(members) for m in members}
    return {**{m: weight / len(lead) for m in lead}, **{m: (1 - weight) / len(rest) for m in rest}}


def choose_probe(models, catalog, registry, rows, *, decisions, cost, prior):
    """One-step value of information over binary future decisions, under an
    explicit design prior (not truth odds). Exact factorisation as in G1."""
    from brainos.cognition.inquiry import finite_probe_value
    if not models.members:
        return dict(status='inconsistent-model-set', selected=None)
    q = lambda r: dict(catalog=catalog, row=r, registry=registry)
    future = [models.predictions(q(r), config=CONFIG) for r in decisions]
    best = None
    for values in rows:
        pred = models.predictions(q(values), config=CONFIG)
        if len(set(pred.values())) < 2:
            continue      # every member agrees: no information
        likelihood = {m: {'accept': int(v), 'reject': int(not v)} for m, v in pred.items()}
        total = 0.0
        for outcome in future:
            part = finite_probe_value(prior, likelihood,
                {str(label): {m: int(label == outcome[m]) for m in models.members}
                 for label in (False, True)}, cost=0, unit='correct-future-decisions',
                pure_observation=True)
            if part['status'] != 'known':
                total = None
                break
            total += part['evsi']
        if total is None:
            continue
        net = total - cost
        if best is None or net > best['net']:
            best = dict(row=values, evsi=total, net=net)
    if best is None or best['net'] <= 1e-12:
        return dict(status='no-positive-value', selected=None)
    return dict(status='selected', selected=best)


def consensus(models, catalog, registry, values):
    pred = models.predictions(dict(catalog=catalog, row=g1.row(values), registry=registry), config=CONFIG)
    outcomes = set(pred.values())
    return next(iter(outcomes)) if len(outcomes) == 1 else None


def decision_rows(catalog):
    return g1.query_rows(catalog)


def _constants(node, out):
    """Integer constants appearing in candidate payloads (boundary sources)."""
    if isinstance(node, dict):
        if 'const' in node and type(node['const']) is int:
            out.add(node['const'])
        for v in node.values():
            _constants(v, out)
    elif isinstance(node, list):
        for v in node:
            _constants(v, out)
    return out


def counterexample_rows(models, catalog, registry, *, prefer, count, structure, salt, exclude=()):
    """V2 independent verification: rows chosen to *refute* the current belief.

    Pool: boundary values (observed extremes and neighbours, every constant a
    surviving candidate names and its neighbours, values beyond the observed
    envelope, null) plus the target's most repeated values (count-dependent
    behaviour).

    1. Rival cover (when ``prefer`` names a belief, e.g. declarations or
       retained rules): greedily choose rows that separate the belief from
       the most not-yet-separated rivals, assuming the belief. If the truth
       is any member of the model set, a wrong belief is then contradicted.
       Rivals that disagree with the belief somewhere on the pool but could
       not be separated within ``count`` are returned as ``unresolved``.
    2. Structure checks (``structure`` rows): rows on which the belief
       under test (``prefer`` members, else every member) agrees, stratified by value band and by the *full grammar's*
       prediction signature, preferring strata with no evidence yet. A
       contradiction there is structure no current member represents.
    """
    import random
    entities, target, _ = roles(catalog)
    members = list(models.members)
    if not members:
        return dict(rows=[], unresolved=0)
    belief = [m for m in members if m in set(prefer)]
    seen = sorted({v for e in entities.values() for r in e['rows'] for v in r if v is not None})
    low, high = (seen[0], seen[-1]) if seen else (0, 10)
    span = max(high - low, 10)
    consts = set()
    for m in members:
        _constants(models.candidate(m)['payload'], consts)
    rng = random.Random(digest(['counterexample', salt]))
    # Space-filling: observed quantiles plus an even grid over the envelope,
    # since the learner cannot know where an unrepresented boundary lies.
    quantiles = {seen[len(seen) * k // 8] for k in range(1, 8)} if seen else set()
    quantiles |= {low + (high - low) * k // 8 for k in range(1, 8)}
    pool = {None, low - 1, low, low + 1, high - 1, high, high + 1, low - span, high + span} | quantiles
    for k in consts:
        pool |= {k - 1, k, k + 1}
    order = lambda v: (v is not None, v if v is not None else 0)
    if len(pool) > 32:
        keep = {None, low - span, low, high, high + span} | quantiles
        pool = keep | set(rng.sample(sorted((v for v in pool if v not in keep), key=order),
                                     max(0, 32 - len(keep))))
    multiplicity = [{}, {}]
    for r in entities[target]['rows']:
        for i in (0, 1):
            if r[i] is not None:
                multiplicity[i][r[i]] = multiplicity[i].get(r[i], 0) + 1
    repeated = [sorted(m, key=lambda v: (-m[v], v))[:2] for m in multiplicity]
    pool = sorted(pool, key=order)
    rows = [[a, b] for a in pool for b in pool]
    rows += [[a, b] for a in repeated[0] for b in pool] + [[a, b] for a in pool for b in repeated[1]]
    skip = {digest(r) for r in exclude}
    rows = [r for r in rows if digest(r) not in skip]
    q = lambda r: dict(catalog=catalog, row=g1.row(r), registry=registry)
    preds = {digest(r): models.predictions(q(r), config=CONFIG) for r in rows}
    chosen, used, unresolved = [], set(), 0
    if belief:
        rivals = set(members) - set(belief)
        table = []
        for r in rows:
            p = preds[digest(r)]
            b = {p[m] for m in belief}
            if len(b) == 1:
                v = next(iter(b))
                table.append((r, {m for m in rivals if p[m] != v}))
        open_rivals = set().union(*(t[1] for t in table)) if table else set()
        while open_rivals and len(chosen) < count:
            r, covers = max(table, key=lambda t: (len(t[1] & open_rivals), -len(chosen)))
            if not covers & open_rivals:
                break
            chosen.append(r)
            used.add(digest(r))
            open_rivals -= covers
        unresolved = len(open_rivals)
    full = model_set(grammar(catalog))
    def band(v):
        if v is None:
            return 'null'
        if v < low or v > high:
            return 'outside-%s' % ('below' if v < low else 'above')
        return 'q%d' % min(3, int(4 * (v - low) / max(high - low, 1)))

    def stratum(r, label):
        sig = full.predictions(q(r), config=CONFIG)
        return (band(r[0]), band(r[1]), digest(sorted(sig.items())), label)

    # The belief under test: the preferred members if named, else all.
    judged = belief or members

    def verdict(p):
        labels = {p[m] for m in judged}
        return next(iter(labels)) if len(labels) == 1 else None
    observed = set()
    for r in exclude:
        p = models.predictions(q(r), config=CONFIG)
        if verdict(p) is not None:
            observed.add(stratum(r, verdict(p)))
    strata = {}
    for r in rows:
        p = preds[digest(r)]
        if verdict(p) is not None and digest(r) not in used:
            strata.setdefault(stratum(r, verdict(p)), []).append(r)
    fresh = [k for k in sorted(strata, key=str) if k not in observed]
    stale = [k for k in sorted(strata, key=str) if k in observed]
    rng.shuffle(fresh)
    rng.shuffle(stale)
    # Alternate predicted acceptance and rejection (acceptance leading: a false
    # accept is an unverified mutation, but a false reject is still an error).
    def alternate(keys):
        yes, no = [k for k in keys if k[3]], [k for k in keys if not k[3]]
        return [k for pair in zip(yes, no) for k in pair] + yes[len(no):] + no[len(yes):]
    fresh, stale = alternate(fresh), alternate(stale)
    # Count-dependent checks: for each column and each most-repeated value,
    # one row the belief accepts that writes that value again.
    # Only values already present more than once can reveal count limits.
    counted = []
    for _, i, v in sorted((-multiplicity[c][x], c, x) for c in (0, 1) for x in repeated[c]
                          if multiplicity[c][x] > 1):
        options = [r for r in rows if r[i] == v and digest(r) not in used
                   and verdict(preds[digest(r)]) is True]
        if options:
            counted.append(options[rng.randrange(len(options))])
    counted.reverse()      # popped from the end: most repeated first
    extra, keys = [], fresh + stale
    while len(extra) < structure and (keys or counted):
        if counted and (len(extra) < 2 or len(extra) % 3 == 2):
            r = counted.pop()
        elif keys:
            k = keys.pop(0)
            r = strata[k][rng.randrange(len(strata[k]))]
        else:
            r = counted.pop()
        if digest(r) not in used:
            used.add(digest(r))
            extra.append(r)
    return dict(rows=chosen + extra, unresolved=unresolved)


def skill_predict(skill, catalog, registry, values):
    """Retained competence: consensus of retained candidates, else abstain."""
    if not isinstance(skill, dict) or skill.get('version') != VERSION or not skill.get('rules'):
        return None
    labels = {predict(c, dict(catalog=catalog, row=g1.row(values), registry=registry))
              for c in skill['rules']}
    return next(iter(labels)) if len(labels) == 1 else None


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)
