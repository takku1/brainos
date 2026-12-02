"""Trusted simulator and a metered, label-free primitive interface (doc 93).

Private simulator attributes are not a Python security sandbox. Run untrusted
policies in a separate process before offering this interface to arbitrary code.
"""
import copy
import random
from typing import ClassVar

from brainos.capabilities.primitives import Primitive, PrimitiveExecutor
from brainos.kernel.contracts import Refused


class Estate:
    """Persistent endpoints with exogenous disturbances and actual interventions."""

    def __init__(self, seed, size=3, sources=6):
        if size < 1 or sources < 2:
            raise ValueError("need at least one endpoint and two sources")
        self._seed = seed
        self.tick = 0
        self.endpoints = [f"e{i}" for i in range(size)]
        self.sources = [f"r{i}" for i in range(sources)]
        rng = random.Random(seed)
        self._useful = rng.choice(self.sources)
        self._codes = rng.sample(range(4), 4)
        self._drivers = {e: 0 for e in self.endpoints}
        self._damage = {e: 0 for e in self.endpoints}
        self.records = []
        self._arrivals()

    def snapshot(self, records=64):
        """Simulator state for checkpoints (trusted side only)."""
        return copy.deepcopy({"version": 1, "seed": self._seed, "tick": self.tick,
                              "drivers": self._drivers, "damage": self._damage,
                              "records": self.records[-records:]})

    @classmethod
    def restore(cls, data):
        if data.get("version") != 1:
            raise ValueError("unsupported estate version")
        w = cls(data["seed"])
        w.tick = int(data["tick"])
        w._drivers = {e: int(v) for e, v in data["drivers"].items()}
        w._damage = {e: int(v) for e, v in data["damage"].items()}
        w.records = copy.deepcopy(data.get("records", []))
        return w

    def _rng(self, *parts):
        # Policy actions never consume the exogenous random stream.
        return random.Random(f"{self._seed}:{self.tick}:{parts}")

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

    COSTS: ClassVar[dict[str, int]] = {
        "search": 1, "read": 1, "query": 2, "inspect": 2,
        "remember": 1, "compare": 1, "request": 3, "execute": 3}
    ACTIONS = ("wait", "allocate", "refresh", "restrict")

    def __init__(self, world, runtime, *, allowed=None, utility_per_unit=0.1,
                 keep=None):
        self._world = world
        self.utility_per_unit = utility_per_unit
        self._memory = {}
        operations = {
            name: Primitive(
                execute=lambda args, op=name: self._execute(op, args),
                validate=lambda args, op=name: self._validate(op, args),
                cost=lambda args, op=name: self.COSTS[op] * (
                    args.get("limit", 10) if op == "read" else 1))
            for name in self.COSTS}
        self._executor = PrimitiveExecutor(
            runtime, operations, target="discovery-estate", allowed=allowed,
            utility_per_unit=utility_per_unit, keep=keep)

    @property
    def receipts(self):
        return self._executor.receipts

    def purpose(self):
        return {"purpose": "maintain service while paying for operations",
                "operations": sorted(self._executor.allowed),
                "prices": dict(self.COSTS),
                "utility_per_unit": self.utility_per_unit}

    def perform(self, operation, **args):
        return self._executor.perform(operation, **args)

    def _validate(self, operation, args):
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
        if operation == "compare" and any(
                not isinstance(args.get(k), str) or args[k] not in self._memory
                for k in ("left", "right")):
            raise Refused("comparison needs remembered observations")

    def _execute(self, operation, args):
        w = self._world
        if operation == "search":
            return {"endpoints": w.overview(), "sources": list(w.sources),
                    "actuators": list(self.ACTIONS), "tick": w.tick}
        if operation in ("query", "request"):
            return w.query(args["endpoint"], args["source"])
        if operation == "read":
            return {"records": copy.deepcopy(w.records[-args.get("limit", 10):])}
        if operation == "inspect":
            return {"links": [{"from": a, "to": b,
                               "count": w._rng(a, b).randint(0, 100)}
                              for a, b in zip(w.endpoints, w.endpoints[1:])],
                    "tick": w.tick}
        if operation == "execute":
            return w.intervene(args["endpoint"], args["action"])
        if operation == "remember":
            key = f"m{len(self._memory)}"
            self._memory[key] = copy.deepcopy(self.receipts[args["receipt"]])
            return {"key": key}
        if operation == "compare":
            left, right = (self._memory[args[k]]["observation"]
                           for k in ("left", "right"))
            return {"equal": left == right,
                    "left": copy.deepcopy(left), "right": copy.deepcopy(right)}
