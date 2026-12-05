"""Receipt-backed functional rehearsal tasks on the existing Forest interface.

No simulator oracle is available here. Rows/labels come only from completed
Instruments probe receipts. Audit examples never enter train/probe datasets.
"""
from copy import deepcopy
import math
import random

from brainos.kernel.contracts import Refused, digest, encode
from demo import behavioral_inquiry as B


def encode_row(catalog, values):
    entities, target, source = B.roles(catalog)
    left, right = values
    def scalar(value):
        return -1.0 if value is None else math.tanh(value / 20)
    reference = entities[source]['rows']
    targets = entities[target]['rows']
    return [scalar(left), scalar(right),
            1.0 if list(values) in reference else -1.0,
            1.0 if any(row[0] == left for row in targets) else -1.0]


def function_identity(skill):
    """Role-normalized retained rules, never a component ID or family label."""
    rules = sorted((r['payload'] for r in skill['rules']), key=encode)
    return 'acquired-' + digest(rules)[:16], rules


def function_description(rules):
    # Describe the actual acquired expressions. No security-role taxonomy.
    parts = []
    for rule in rules[:2]:
        if 'g1' in rule:
            parts.append(' + '.join(atom['kind'] + ' ' + str(atom['columns'])
                                    for atom in rule['g1'].get('atoms', [])) or 'unrestricted writes')
        else:
            parts.append('expression ' + encode(rule.get('expr', rule))[:100])
    return ' / '.join(parts)[:180] or 'write behavior'


class LearnedContexts:
    def __init__(self, base):
        self.base = base
        self.tasks = {}
        self.current = getattr(base, 'current', base.schedule()[0])

    def __getattr__(self, name):
        return getattr(self.base, name)

    def register(self, key, label, samples, component, evidence):
        if not key.startswith('acquired-') or len(samples.get('train', [])) < 4:
            raise Refused('receipt-backed functional training examples required')
        task = self.tasks.setdefault(key, dict(label=label, components={}, evidence={}))
        task['components'][component] = deepcopy(samples)
        task['evidence'][component] = list(evidence)

    def schedule(self):
        return list(dict.fromkeys(self.base.schedule() + sorted(self.tasks)))

    def regime_at(self, cycle):
        original = self.base.regime_at(cycle)
        # Rehearsal competes with the existing stream, without creating cells.
        # Each acquired task has one slot in the pool; repeated components do
        # not multiply its allocation weight.
        choices = [original] + sorted(self.tasks)
        self.current = choices[cycle % len(choices)]
        return self.current

    def train_block(self, regime, seed, salt=0):
        if regime not in self.tasks:
            return self.base.train_block(regime, seed, salt)
        from brainos.ecology.seasons import QUAL_SEEDS
        if seed in QUAL_SEEDS:
            raise ValueError('QUAL seed sealed: no training data')
        task = self.tasks[regime]
        train, probe = [], []
        for samples in task['components'].values():
            train.extend(deepcopy(samples['train']))
            probe.extend(deepcopy(samples['probe']))
        rng = random.Random(encode([regime, seed, salt]))
        rng.shuffle(train)
        rng.shuffle(probe)
        return train, probe

    def intel(self, regime):
        if regime in self.tasks:
            return dict(tactic='acquired function: ' + self.tasks[regime]['label'], severity=1,
                        playbook='rehearse verified probe outcomes; evaluate held-out competence')
        return self.base.intel(regime)

    def qual_set(self, regime, seed):
        if regime in self.tasks:
            raise Refused('retained rehearsal is not a fresh-world qualification set')
        return self.base.qual_set(regime, seed)
