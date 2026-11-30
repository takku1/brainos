"""Composition root: one runtime wires kernel + ecology together.

Replaces the old split (Runtime here, taxis runners there, tools
elsewhere) with a single object: journal, authority, budgets,
scheduler, lifecycle, and the two-plane medium. Developmental code
gets permits and holdings; it never touches the store directly.
"""
import time

from .authority import Authority, Scope
from .lifecycle import Lifecycle
from .medium import Medium
from .resources import Budgets
from .scheduler import Scheduler
from .store import Store

__all__ = ["Runtime", "Scope"]


class Runtime:
    def __init__(self, path, *, clock=time.time,
                 operators=frozenset({"operator"}), principal="operator",
                 capacity=None):
        self.store = Store(path)
        self.authority = Authority(self.store, clock)
        self.budgets = Budgets(self.store, clock, operators)
        self.principal = principal
        self.clock = clock
        self.budget_id = self.budgets.create(
            principal, dict(capacity or {"ticks": 10000}),
            issued_by="operator" if "operator" in operators else next(iter(operators)))
        self.scheduler = Scheduler(self.store, self.budgets, self.budget_id,
                                   principal, clock)
        self.scheduler.medium = Medium()
        self.lifecycle = Lifecycle(self.store, self.scheduler, clock,
                                   authority=self.authority,
                                   principal=principal)

    def close(self):
        self.store.close()

    def permit(self, kind, target, operation, ttl=300):
        return self.authority.issue(
            Scope(kind=kind, target=target, principal=self.principal,
                  operation=operation), ttl)
