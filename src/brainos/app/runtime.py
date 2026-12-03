"""Composition root: one runtime wires kernel + ecology together.

Replaces the old split (Runtime here, taxis runners there, tools
elsewhere) with a single object: journal, authority, budgets,
scheduler, lifecycle, and the two-plane medium. Developmental code
gets permits and holdings; it never touches the store directly.
"""
import time

from ..kernel.authority import Authority, Scope
from ..ecology.lifecycle import Lifecycle
from ..ecology.medium import Medium
from ..kernel.resources import Budgets
from ..ecology.scheduler import Scheduler
from ..kernel.store import Store

__all__ = ["Runtime", "Scope"]


def _settle_dead_attempts(runtime):
    """Governed-job attempts left ``running`` by a dead process (ADR 0021).

    No attempt of this session exists yet, so every running attempt on the
    resumed budget is orphaned. Its settlement belongs to ``reconcile_job``
    (charge the cap, record ``unknown``, never re-run the effect); this only
    makes sure the owner is invoked for standalone attempts that no adapter
    reconciles. Recovery owners (undo-to-cut, continuation) keep theirs.
    """
    if _recovery_owner(runtime.store):
        return
    from ..kernel.governance import reconcile_job
    for job in runtime.store.find("governed-job", status="running",
                                  budget=runtime.budget_id):
        if job.get("principal") == runtime.principal:
            reconcile_job(runtime, job["id"])


def _recovery_owner(store):
    """True when a recovery owner has claimed this Store's liabilities."""
    db = store.db
    has_cut = db.execute("SELECT 1 FROM sqlite_master WHERE type='table'"
                         " AND name='recovery_cut'").fetchone()
    if has_cut and db.execute("SELECT 1 FROM recovery_cut").fetchone():
        return True
    return bool(db.execute("SELECT 1 FROM records WHERE kind='continuation'"
                           " LIMIT 1").fetchone())


class Runtime:
    def __init__(self, path, *, clock=time.time,
                 operators=frozenset({"operator"}), principal="operator",
                 capacity=None, flops_capacity=None, resume_budget_id=None):
        self.store = Store(path)
        self.authority = Authority(self.store, clock)
        self.budgets = Budgets(self.store, clock, operators)
        try:
            # Reservations left by a dead session (ADR 0021). One settler per
            # liability: governed-job attempts stay with reconcile_job, and a
            # Store claimed by undo-to-cut or a continuation profile is settled
            # by that owner's recovery, which needs the unmoved ledger.
            if not _recovery_owner(self.store):
                self.budgets.reconcile_abandoned()
        except BaseException:
            self.store.close()
            raise
        self.principal = principal
        self.clock = clock
        if resume_budget_id is not None:
            from ..kernel.contracts import Refused, require_owner
            if capacity is not None or flops_capacity is not None:
                self.store.close()
                raise Refused("resume cannot issue a fresh capacity")
            try:
                require_owner(self.store.get("budget", resume_budget_id), principal)
            except BaseException:
                self.store.close()
                raise
            self.budget_id = resume_budget_id
            try:
                _settle_dead_attempts(self)
            except BaseException:
                self.store.close()
                raise
        else:
            self.budget_id = self.budgets.create(
                principal, dict(capacity or {"ticks": 10000}),
                issued_by="operator" if "operator" in operators else next(iter(operators)))
        # Optional finite parent pool for developmental flops.
        # Population budgets carve from here instead of being minted
        # beside it, so training, communication, evolution, and
        # inference all draw from one finite pool. Absent by default:
        # open_forest() then mints standalone (legacy) budgets.
        self.flops_pool_id = None
        if flops_capacity is not None:
            self.flops_pool_id = self.budgets.create(
                principal, dict(flops_capacity),
                issued_by="operator" if "operator" in operators
                else next(iter(operators)))
        self.scheduler = Scheduler(self.store, self.budgets, self.budget_id,
                                   principal, clock)
        self.scheduler.medium = Medium()
        self.lifecycle = Lifecycle(self.store, self.scheduler, clock,
                                   authority=self.authority,
                                   principal=principal)

    def close(self):
        self.store.close()

    def open_activities(self, handlers, *, concurrent=False, workers=4,
                        cell_capacity=1, read_only=()):
        """Opt-in Rev3 jobs on this runtime's existing worker registry."""
        from ..cognition.activities import Activities
        if getattr(self.scheduler, "activities", None) is not None:
            raise ValueError("activity execution already attached")
        activities = Activities(self, handlers, concurrent=concurrent, workers=workers,
                                cell_capacity=cell_capacity, read_only=read_only)
        self.scheduler.activities = activities
        return activities

    def permit(self, kind, target, operation, ttl=300):
        return self.authority.issue(
            Scope(kind=kind, target=target, principal=self.principal,
                  operation=operation), ttl)

    def open_forest(self, n_nets=8, hidden=6, arm="F0", edge_mode="none",
                    growth=False, capacity=None, seed=11,
                    epochs_per_slot=6, lr=0.05, seasons=None,
                    resume_budget_id=None, measure_bid=None):
        """Integrated population path (E7 groundwork): a Forest that
        lives inside this runtime's governance instead of a standalone
        script. Same store (journaled), same authority (operation-bound
        permits work with runtime-issued tokens), and a SEPARATE
        training budget so population spend never mingles with the
        scheduler's tick budget. Capacity is required and explicit:
        there is no sensible default development allowance.
        resume_budget_id continues an existing budget instead, and
        measure_bid an existing measurement budget (else Forest mints one).
        """
        from ..ecology.forest import Forest
        from ..kernel.contracts import Refused
        if resume_budget_id is not None:
            # Continue an existing training budget (checkpoint restore):
            # reserves and lifetime spend carry over instead of a restart
            # minting a fresh full allowance. Ownership is still checked.
            from ..kernel.contracts import require_owner
            require_owner(self.store.get("budget", resume_budget_id), self.principal)
            budget_id = resume_budget_id
        elif capacity is None:
            raise Refused("population capacity must be declared")
        elif self.flops_pool_id is not None:
            budget_id = self.budgets.carve(
                self.flops_pool_id, self.principal, dict(capacity),
                issued_by="operator"
                if "operator" in self.budgets.operators
                else next(iter(self.budgets.operators)))
        else:
            budget_id = self.budgets.create(
                self.principal, dict(capacity),
                issued_by="operator"
                if "operator" in self.budgets.operators
                else next(iter(self.budgets.operators)))
        return Forest(self.store, self.authority, self.budgets,
                      budget_id, self.principal, seed=seed,
                      n_nets=n_nets, hidden=hidden, arm=arm,
                      epochs_per_slot=epochs_per_slot, lr=lr,
                      edge_mode=edge_mode, clock=self.clock,
                      growth=growth, seasons=seasons,
                      measure_bid=measure_bid), budget_id
