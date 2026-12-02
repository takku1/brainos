"""Trusted simulator and a metered, label-free primitive interface (doc 93).

Private simulator attributes are not a Python security sandbox. Run untrusted
policies in a separate process before offering this interface to arbitrary code.
"""
import copy
import math
import random

from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed


class Estate:
    """Persistent endpoints with exogenous disturbances and actual interventions."""

    def __init__(self, seed, size=3, sources=6):
        if size < 1 or sources < 2:
            raise ValueError("need at least one endpoint and two sources")
        self._seed = seed
        self.tick = 0
        self.endpoints = ["e%d" % i for i in range(size)]
        self.sources = ["r%d" % i for i in range(sources)]
        rng = random.Random(seed)
        self._useful = rng.choice(self.sources)
        self._codes = rng.sample(range(4), 4)
        self._drivers = {e: 0 for e in self.endpoints}
        self._damage = {e: 0 for e in self.endpoints}
        self.records = []
        self._arrivals()

    def _rng(self, *parts):
        # Policy actions never consume the exogenous random stream.
        return random.Random("%s:%s:%s" % (self._seed, self.tick, parts))

    def _arrivals(self):
        for e in self.endpoints:
            rng = self._rng(e, "arrival")
            if rng.random() < 0.4 and self._drivers[e] == 0:
                self._drivers[e] = rng.randint(1, 3)
            self._damage[e] = max(0, self._damage[e] - 1)

    def service(self, endpoint):
        return 10 - 8 * bool(self._drivers[endpoint]) - self._damage[endpoint]

    def overview(self):
        return [{"id": e, "service": self.service(e)} for e in self.endpoints]

    def query(self, endpoint, source):
        code = (self._codes[self._drivers[endpoint]] if source == self._useful
                else self._rng(endpoint, source).randrange(4))
        return {"endpoint": endpoint, "source": source, "value": code,
                "tick": self.tick}

    def intervene(self, endpoint, action):
        before = sum(self.service(e) for e in self.endpoints)
        # Simulator mechanics only: no class name or correct action is returned.
        controls = {"allocate": 1, "refresh": 2, "restrict": 3}
        if action != "wait":
            if self._drivers[endpoint] == controls[action]:
                self._drivers[endpoint] = 0
            else:
                self._damage[endpoint] = min(5, self._damage[endpoint] + 2)
        after = sum(self.service(e) for e in self.endpoints)
        result = {"tick": self.tick, "endpoint": endpoint, "action": action,
                  "service_before": before, "service_after": after,
                  "improvement": after - before}
        self.records.append(dict(result))
        self.tick += 1
        self._arrivals()
        return result


class PrimitivePort:
    """Operator-authorized operations, finite funding, and public receipts only."""

    COSTS = {"search": 1, "read": 1, "query": 2, "inspect": 2,
             "remember": 1, "compare": 1, "request": 3, "execute": 3}
    ACTIONS = ("wait", "allocate", "refresh", "restrict")

    def __init__(self, world, runtime, *, allowed=None, utility_per_unit=0.1):
        if not math.isfinite(utility_per_unit) or utility_per_unit < 0:
            raise ValueError("cost conversion must be finite and nonnegative")
        self._world = world
        self._runtime = runtime
        self._allowed = frozenset(self.COSTS if allowed is None else allowed)
        self.utility_per_unit = utility_per_unit
        self._memory = {}
        self.receipts = []

    def purpose(self):
        return {"purpose": "maintain service while paying for operations",
                "operations": sorted(self._allowed),
                "prices": dict(self.COSTS),
                "utility_per_unit": self.utility_per_unit}

    def perform(self, operation, **args):
        if operation not in self.COSTS or operation not in self._allowed:
            raise Refused("operation not authorized")
        w = self._world
        endpoint = args.get("endpoint")
        if operation in ("query", "request", "execute") \
                and endpoint not in w.endpoints:
            raise Refused("unknown endpoint")
        if operation in ("query", "request") and args.get("source") not in w.sources:
            raise Refused("unknown source")
        if operation == "execute" and args.get("action") not in self.ACTIONS:
            raise Refused("unknown actuator")
        if operation == "read" and (
                type(args.get("limit", 10)) is not int
                or not 1 <= args.get("limit", 10) <= 32):
            raise Refused("record limit must be 1..32")
        if operation == "remember":
            if type(args.get("receipt")) is not int \
                    or not 0 <= args["receipt"] < len(self.receipts):
                raise Refused("only acquired observations can be remembered")
            if len(self._memory) >= 128:
                raise Refused("observation memory full")
        if operation == "compare":
            if any(not isinstance(args.get(k), str)
                   or args[k] not in self._memory for k in ("left", "right")):
                raise Refused("comparison needs remembered observations")
        units = self.COSTS[operation]
        if operation == "read":
            units *= args.get("limit", 10)
        rt = self._runtime

        def execute():
            if operation == "search":
                return {"endpoints": w.overview(), "sources": list(w.sources),
                        "actuators": list(self.ACTIONS), "tick": w.tick}
            if operation in ("query", "request"):
                return w.query(endpoint, args["source"])
            if operation == "read":
                return {"records": copy.deepcopy(w.records[-args.get("limit", 10):])}
            if operation == "inspect":
                return {"links": [{"from": a, "to": b,
                                   "count": w._rng(a, b).randint(0, 100)}
                                  for a, b in zip(w.endpoints, w.endpoints[1:])],
                        "tick": w.tick}
            if operation == "execute":
                return w.intervene(endpoint, args["action"])
            if operation == "remember":
                key = "m%d" % len(self._memory)
                self._memory[key] = copy.deepcopy(self.receipts[args["receipt"]])
                return {"key": key}
            if operation == "compare":
                left, right = (self._memory[args[k]]["observation"]
                               for k in ("left", "right"))
                return {"equal": left == right,
                        "left": copy.deepcopy(left), "right": copy.deepcopy(right)}

        observation = governed(
            rt.store, rt.budgets, rt.authority, rt.principal, rt.budget_id,
            kind="task", target="discovery-estate", operation=operation,
            cap={"units": units}, fail_cost={"units": units}, do=execute,
            journal=lambda result, actual: (
                "discovery-operation", {"operation": operation,
                                         "observation": result}))
        receipt = {"id": len(self.receipts), "operation": operation,
                   "units": units, "utility_cost": units * self.utility_per_unit,
                   "observation": copy.deepcopy(observation)}
        self.receipts.append(copy.deepcopy(receipt))
        return receipt
