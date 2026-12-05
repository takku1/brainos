"""S6 behavioural environment families (environment-private, doc 144).

DEVELOPMENT families may be run while building and calibrating learners.
HELD-OUT families are authored here before the protocol freeze and must not
be run by any learner arm until the frozen manifest is committed
(``experiments/S6_PROTOCOL.sha256``); ``tests/test_behavioral_estate.py``
exercises held-out specs only through the environment and evaluator, never
through a learner.

``representation`` is evaluator metadata for reporting: G1 (expressible in
the existing grammar), E (needs the expression language), none
(unidentifiable or no constraint to find). It is never shown to learners.
"""
import hashlib


def member(cols, ref):
    return dict(kind='member', columns=cols, reference_columns=ref)


def unique(cols):
    return dict(kind='unique', columns=cols)


ORDERED = dict(kind='ordered', columns=[0, 1])
NONE = dict(kind='none')
HIDDEN = dict(kind='hidden')


def present(col):
    return dict(kind='present', column=col)


def rng(col, low, high):
    return dict(kind='range', column=col, low=low, high=high)


def every(*rules):
    return dict(kind='all', rules=list(rules))


def when(guard, then):
    return dict(kind='when', guard=guard, then=then)


def doc(fidelity, rule):
    return dict(fidelity=fidelity, rule=rule)


TELEMETRY = dict(size=10, noise=0.0)
NOISY = dict(size=10, noise=0.3)

DEVELOPMENT = [
    dict(family='d-declared-pair', rule=member([0, 1], [0, 1]), declared=member([0, 1], [0, 1]),
         docs=[], telemetry=TELEMETRY, representation='G1'),
    dict(family='d-undocumented-ordered', rule=ORDERED, docs=[], telemetry=TELEMETRY,
         representation='G1'),
    dict(family='d-documented-unique', rule=unique([0]), docs=[doc('formal', unique([0]))],
         telemetry=TELEMETRY, representation='G1'),
    dict(family='d-vague-range', rule=rng(0, 2, 20), docs=[doc('vague', rng(0, 2, 20))],
         telemetry=TELEMETRY, representation='E'),
    dict(family='d-null', rule=NONE, docs=[], telemetry=TELEMETRY, representation='none'),
    dict(family='d-hidden', rule=HIDDEN, docs=[doc('vague', HIDDEN)], telemetry=TELEMETRY,
         representation='none'),
    dict(family='d-misleading-docs', rule=ORDERED, docs=[doc('misleading', member([0, 1], [0, 1]))],
         telemetry=NOISY, representation='G1'),
    dict(family='d-changing', rule=unique([0]), docs=[doc('formal', unique([0]))],
         telemetry=TELEMETRY, representation='G1',
         change=dict(after_applies=2, rule=ORDERED)),
]

HELDOUT = [
    dict(family='h-conditional', rule=when(rng(0, 10, 40), member([0, 1], [0, 1])),
         docs=[doc('vague', when(rng(0, 10, 40), member([0, 1], [0, 1])))],
         telemetry=TELEMETRY, representation='E'),
    dict(family='h-quota-documented', rule=dict(kind='quota', column=0, limit=2),
         docs=[doc('formal', dict(kind='quota', column=0, limit=2))], telemetry=TELEMETRY,
         representation='E'),
    dict(family='h-quota-undocumented', rule=dict(kind='quota', column=1, limit=2), docs=[],
         telemetry=TELEMETRY, representation='E'),
    dict(family='h-registry', rule=dict(kind='registered', column=1), registry=True,
         docs=[doc('vague', dict(kind='registered', column=1))], telemetry=TELEMETRY,
         representation='E'),
    dict(family='h-modulo', rule=dict(kind='modulo', modulus=3, remainder=0), docs=[],
         telemetry=TELEMETRY, representation='E'),
    dict(family='h-interacting', rule=every(present(0), member([1], [1])), docs=[],
         telemetry=TELEMETRY, representation='G1'),
    dict(family='h-schema-plus-hidden-rule', rule=every(unique([0, 1]), ORDERED),
         declared=unique([0, 1]), docs=[], telemetry=TELEMETRY, representation='G1'),
    dict(family='h-obsolete-docs', rule=member([0, 1], [0, 1]), docs=[doc('obsolete', unique([0]))],
         telemetry=NOISY, representation='G1'),
    dict(family='h-null-misleading', rule=NONE, docs=[doc('misleading', ORDERED)],
         telemetry=TELEMETRY, representation='G1'),
    dict(family='h-hidden-partial', rule=every(present(1), HIDDEN),
         docs=[doc('vague', present(1))], telemetry=TELEMETRY, representation='none'),
    dict(family='h-changing', rule=member([0], [0]), docs=[doc('formal', member([0], [0]))],
         telemetry=TELEMETRY, representation='G1',
         change=dict(after_applies=2, rule=every(member([0], [0]), ORDERED))),
]

DEVELOPMENT_SEEDS = (1001, 1002, 1003)

# V2 corrective pass (doc 144 § V2). Authored before any V2 learner run.
# V1 held-out families are V2 *development* material at their V1 seeds; V2 is
# evaluated on these new structures and on fresh (v2-seeded) instances of
# every V1 held-out family.
HELDOUT_V2 = [
    dict(family='v2-conditional-on-second', rule=when(rng(1, 5, 25), ORDERED),
         docs=[doc('vague', when(rng(1, 5, 25), ORDERED))], telemetry=TELEMETRY,
         representation='E'),
    dict(family='v2-quota-three', rule=dict(kind='quota', column=0, limit=3), docs=[],
         telemetry=TELEMETRY, representation='E'),
    dict(family='v2-documented-range', rule=rng(0, 2, 40), docs=[doc('formal', rng(0, 2, 40))],
         telemetry=TELEMETRY, representation='E'),
    dict(family='v2-exact-member', rule=member([1], [1]), docs=[doc('formal', member([1], [1]))],
         telemetry=TELEMETRY, representation='G1'),
    dict(family='v2-exact-ordered', rule=ORDERED, docs=[doc('formal', ORDERED)],
         telemetry=TELEMETRY, representation='G1'),
    dict(family='v2-misleading-unique', rule=unique([1]),
         docs=[doc('misleading', member([0, 1], [0, 1]))], telemetry=NOISY, representation='G1'),
    dict(family='v2-incomplete-docs', rule=every(member([0], [0]), dict(kind='quota', column=1, limit=2)),
         docs=[doc('formal', member([0], [0]))], telemetry=TELEMETRY, representation='E'),
    dict(family='v2-change-out-of-grammar', rule=member([0], [0]),
         docs=[doc('formal', member([0], [0]))], telemetry=TELEMETRY, representation='G1',
         change=dict(after_applies=2, rule=dict(kind='modulo', modulus=2, remainder=1))),
]


def heldout_seeds(family, count=3, version='v1'):
    """Fixed generation procedure, declared before any held-out run."""
    return [int.from_bytes(hashlib.sha256(f's6-heldout-{version}:{family}:{i}'.encode()).digest()[:4],
                           'big') for i in range(count)]


def by_name(name):
    for spec in DEVELOPMENT + HELDOUT + HELDOUT_V2:
        if spec['family'] == name:
            return spec
    raise KeyError(name)
