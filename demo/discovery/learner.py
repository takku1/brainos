"""One transparent acquisition learner; no predefined cognitive cell roles.

This supplied tabular representation and UCB search are engineering controls,
not learned algorithm invention or a counterfactual VOI estimator.
"""
import json
import math
import random


class AcquisitionLearner:
    def __init__(self, seed=1, strategy="learned"):
        if strategy not in ("learned", "random", "no-information"):
            raise ValueError("unknown strategy")
        self.strategy = strategy
        self.rng = random.Random(seed)
        self.queries = {}
        self.actions = {}
        self.steps = 0

    def _choose(self, options, table):
        unseen = [k for k in options if not table.get(k, [0])[0]]
        if unseen:
            return self.rng.choice(unseen)
        total = sum(table[k][0] for k in options)
        def score(k):
            n, mean = table[k]
            return mean + 4 * math.sqrt(math.log(total + 1) / n)
        return max(options, key=score)

    @staticmethod
    def _learn(table, key, reward):
        n, mean = table.get(key, [0, 0.0])
        table[key] = [n + 1, mean + (reward - mean) / (n + 1)]

    def step(self, port):
        acquired = port.perform("search")
        catalogue = acquired["observation"]
        # Supplied generic controller: investigate the least healthy entity.
        # The information source and actuator response are learned.
        endpoint = min(catalogue["endpoints"], key=lambda e: e["service"])["id"]
        sources = ["unobserved"] + catalogue["sources"]
        if self.strategy == "no-information":
            source = "unobserved"
        elif self.strategy == "random":
            source = self.rng.choice(sources)
        else:
            source = self._choose(sources, self.queries)
        cost = acquired["utility_cost"]
        value = None
        if source != "unobserved":
            observed = port.perform("query", endpoint=endpoint, source=source)
            value = observed["observation"]["value"]
            cost += observed["utility_cost"]
        context = json.dumps([source, value])
        table = self.actions.setdefault(context, {})
        action = self._choose(catalogue["actuators"], table)
        acted = port.perform("execute", endpoint=endpoint, action=action)
        cost += acted["utility_cost"]
        consequence = acted["observation"]
        reward = consequence["improvement"] - cost
        self._learn(table, action, reward)
        self._learn(self.queries, source, reward)
        self.steps += 1
        return {"tick": consequence["tick"], "source": source,
                "action": action, "endpoint": endpoint,
                "improvement": consequence["improvement"],
                "service_after": consequence["service_after"],
                "cost": cost, "net_improvement": reward}

    def snapshot(self):
        return {"version": 1, "strategy": self.strategy, "steps": self.steps,
                "queries": self.queries, "actions": self.actions,
                "rng": self.rng.getstate()}

    @classmethod
    def restore(cls, data):
        if data.get("version") != 1:
            raise ValueError("unsupported learner version")
        obj = cls(strategy=data["strategy"])
        obj.steps = data["steps"]
        obj.queries = data["queries"]
        obj.actions = data["actions"]
        def tuples(v):
            return tuple(tuples(x) for x in v) if isinstance(v, list) else v
        obj.rng.setstate(tuples(data["rng"]))
        return obj
