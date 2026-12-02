"""Operator-registered primitive capabilities with finite metering and receipts.

The framework knows operation contracts, not their domain. Registration and
allowlists belong to trusted setup. Callbacks own rollback of external effects;
this interface is not an arbitrary-code sandbox.
"""
import copy
import math
from collections.abc import Callable
from dataclasses import dataclass

from ..kernel.contracts import Refused
from ..kernel.governance import governed

__all__ = ["Primitive", "PrimitiveExecutor"]


@dataclass(frozen=True)
class Primitive:
    execute: Callable
    cost: int | Callable
    validate: Callable | None = None


class PrimitiveExecutor:
    def __init__(self, runtime, operations, *, target, allowed=None,
                 unit="units", utility_per_unit=1.0, keep=None):
        if not math.isfinite(utility_per_unit) or utility_per_unit < 0:
            raise ValueError("cost conversion must be finite and nonnegative")
        self._runtime = runtime
        self._operations = dict(operations)
        self.allowed = frozenset(operations if allowed is None else allowed)
        if not self.allowed <= self._operations.keys():
            raise ValueError("allowlist contains unregistered operations")
        self.target, self.unit = target, unit
        self.utility_per_unit = utility_per_unit
        # Receipts kept in memory (None = all, for bounded harness runs;
        # a long-lived service passes a bound). The journal keeps every
        # execution regardless; ids stay unique via the running count.
        self.keep = keep
        self._receipts = []
        self._count = 0

    @property
    def receipts(self):
        return copy.deepcopy(self._receipts)

    def perform(self, operation, **args):
        if operation not in self.allowed:
            raise Refused("operation not authorized")
        spec = self._operations[operation]
        args = copy.deepcopy(args)
        if spec.validate is not None:
            spec.validate(args)
        units = spec.cost(args) if callable(spec.cost) else spec.cost
        if type(units) is not int or units < 0:
            raise Refused("primitive must declare a nonnegative integer cost")
        try:
            utility_cost = units * self.utility_per_unit
        except OverflowError as exc:
            raise Refused("utility cost exceeds finite range") from exc
        if not math.isfinite(utility_cost):
            raise Refused("utility cost exceeds finite range")
        rt = self._runtime
        observation = governed(
            rt.store, rt.budgets, rt.authority, rt.principal, rt.budget_id,
            kind="task", target=self.target, operation=operation,
            cap={self.unit: units}, fail_cost={self.unit: units},
            do=lambda: spec.execute(args),
            journal=lambda result, actual: (
                "primitive-executed", {"target": self.target,
                                       "operation": operation, "observation": result}))
        receipt = {"id": self._count, "operation": operation,
                   "units": units, "utility_cost": utility_cost,
                   "observation": copy.deepcopy(observation)}
        self._receipts.append(copy.deepcopy(receipt))
        self._count += 1
        if self.keep is not None:
            del self._receipts[:-self.keep]
        return receipt
