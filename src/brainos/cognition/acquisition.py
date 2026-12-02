"""Domain-free learning of acquisition and conditional action values.

Callers supply opaque identifiers, JSON observations, measured utility gain
and costs in compatible utility units. UCB and the tabular representation are
supplied mechanisms. Empirical returns are not counterfactual VOI estimates.
"""
import copy
import json
import math
import random

__all__ = ["AcquisitionLearner"]


class AcquisitionLearner:
    NO_INFORMATION = "unobserved"

    def __init__(self, seed=1, strategy="learned"):
        if strategy not in ("learned", "random", "no-information"):
            raise ValueError("unknown strategy")
        self.strategy = strategy
        self.rng = random.Random(seed)
        self.queries = {}
        self.actions = {}
        self.steps = 0

    def _choose(self, options, table):
        if not options or any(not isinstance(k, str) or not k for k in options):
            raise ValueError("nonempty string choices required")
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
        delta = reward - mean
        updated = (mean + delta / (n + 1) if math.isfinite(delta)
                   else mean * (n / (n + 1)) + reward / (n + 1))
        table[key] = [n + 1, updated]

    @staticmethod
    def _context(source, observation):
        return json.dumps([source, observation], sort_keys=True, allow_nan=False)

    def choose_source(self, sources):
        sources = list(sources)
        if any(not isinstance(s, str) or not s for s in sources) \
                or len(set(sources)) != len(sources) or self.NO_INFORMATION in sources:
            raise ValueError("unique source names required; unobserved is reserved")
        options = [self.NO_INFORMATION] + sources
        if self.strategy == "no-information":
            return self.NO_INFORMATION
        if self.strategy == "random":
            return self.rng.choice(options)
        return self._choose(options, self.queries)

    def choose_action(self, source, observation, actions):
        context = self._context(source, observation)
        return self._choose(list(actions), self.actions.get(context, {}))

    def observe(self, source, observation, action, *, utility_gain, cost):
        """Credit measured consequences; volume itself earns no credit.

        Cost includes acquisition, decision and intervention expenditure the
        caller has converted to utility units, including failed attempts.
        """
        if not math.isfinite(utility_gain) or not math.isfinite(cost) or cost < 0:
            raise ValueError("finite utility and finite nonnegative cost required")
        if not isinstance(source, str) or not source \
                or not isinstance(action, str) or not action:
            raise ValueError("source and action identifiers required")
        reward = utility_gain - cost
        if not math.isfinite(reward):
            raise ValueError("net utility must be finite")
        context = self._context(source, observation)
        self._learn(self.actions.setdefault(context, {}), action, reward)
        self._learn(self.queries, source, reward)
        self.steps += 1
        return reward

    def forget_source(self, source):
        """Drop a source's return estimate, e.g. after its representation
        changed: returns earned under a retired representation are stale
        evidence about the source under the new one."""
        return self.queries.pop(source, None) is not None

    def snapshot(self):
        return copy.deepcopy({"version": 1, "strategy": self.strategy,
                              "steps": self.steps, "queries": self.queries,
                              "actions": self.actions, "rng": self.rng.getstate()})

    @classmethod
    def restore(cls, data):
        data = copy.deepcopy(data)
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
