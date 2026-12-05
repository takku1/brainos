"""Trusted, generated observation frontier for the minimal-origin O1 slice.

Environment generation is private. Learners get receipts, opaque component
identities and references; never rule-family metadata or the evaluator oracle.
This first slice demonstrates reference expansion, not open-ended concept birth.
"""
from copy import deepcopy
import random

from brainos.kernel.contracts import Refused, digest
from demo.behavioral_estate import BehavioralEstate
from demo.behavioral_families import member, unique, ORDERED, doc


class OriginEstate:
    def __init__(self, runtime, seed=1, components=6):
        if type(seed) is not int or type(components) is not int or not 2 <= components <= 24:
            raise Refused('integer seed and 2..24 components required')
        self.id = 'origin:' + digest([seed, components])
        self.runtime = runtime
        rng = random.Random(seed)
        self.components = {}
        # These are environment primitives, not names or labels exposed to the
        # agenda. All have exact declarations for a cheap initial integration
        # lane; vague/misleading/unsupported worlds remain qualification work.
        rules = [member([0, 1], [0, 1]), unique([0]), ORDERED]
        for index in range(components):
            rule = deepcopy(rng.choice(rules))
            spec = dict(family=self.id + ':' + str(index), rule=rule,
                        docs=[doc('formal', rule)], telemetry=dict(size=0, noise=0))
            component = BehavioralEstate(runtime, spec, seed + index)
            self.components[component.id] = component
        self.order = list(self.components)
        self.links = {key: self.order[i + 1:i + 2] for i, key in enumerate(self.order)}

    @staticmethod
    def observation_definitions():
        return {view: dict(version='1', configure={'flops': 1},
                           observe={'flops': 4}, maintenance={'flops': 1},
                           parameters={'view': view}) for view in ('frontier', 'inspect')}

    def read(self, definition, capture, inputs):
        if definition['parameters']['view'] == 'frontier':
            return dict(estate=self.id, components=self.order[:1])
        component = inputs.get('component')
        if component not in self.components:
            raise Refused('unknown component')
        return dict(estate=self.id, component=component,
                    revision=self.components[component].catalog()['revision'],
                    references=list(self.links[component]))
