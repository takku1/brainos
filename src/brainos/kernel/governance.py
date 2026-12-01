"""One governed-operation primitive for every effectful mechanism.

    permit -> hold(cap) -> execute -> charge(actual) -> release
    remainder -> journal

Before this module, the same sequence was hand-rolled in structural
operations, the research service and several demo paths, with small
drifts (some released on failure, some charged a fail cost, some
journaled in a separate transaction, some never released an unspent
remainder). `governed` is the single implementation; mechanisms state
only what differs: the scope, the cap, how actual cost is read from
the result, what failure consumed, and what to journal.

Failure semantics (doc 54, Gate A closure):
- permit or hold refused: nothing ran; Refused propagates.
- execution raises: `fail_cost` None means nothing was consumed (the
  whole hold is released, e.g. validation failed before compute);
  otherwise `fail_cost` is charged (attempted work is expenditure),
  the remainder released, and the exception propagates.
- charge refused after execution (ledger moved underneath us): the
  hold is released and Refused propagates so the caller can roll back.
Journal entries are written only after a successful charge.
"""
from .authority import Scope
from .contracts import Refused

__all__ = ["governed", "permit"]


def permit(authority, principal, kind, target, operation, ttl=600):
    """Issue and immediately check an operation-bound permit."""
    tok = authority.issue(Scope(kind, target, principal, operation),
                          ttl=ttl)
    authority.check(tok, principal, kind, target, operation)
    return tok


def _release(budgets, hold):
    try:
        budgets.release(hold)
    except Refused:
        pass


def governed(store, budgets, authority, principal, budget_id, *,
             kind, target, operation, cap, do, cost=None,
             fail_cost=None, journal=None, ttl=600):
    """Run `do()` inside the governed boundary; return its result.

    cap: flops reserved before execution (0 means unpriced: permit
      and journal only).
    cost: flops actually charged; an int, or a callable taking the
      result (must be <= cap). Defaults to cap.
    fail_cost: flops charged if `do()` raises (None: release all).
    journal: (event_kind, fields) or a callable(result, actual) ->
      (event_kind, fields); written after the charge, with `flops`
      added to fields. None journals nothing (caller journals).
    """
    permit(authority, principal, kind, target, operation, ttl=ttl)
    cap = int(cap)
    hold = None
    if cap > 0:
        hold = budgets.hold(budget_id, principal, {"flops": cap})
    try:
        result = do()
    except BaseException:
        if hold is not None:
            if fail_cost:
                try:
                    budgets.charge(hold, {"flops": min(cap, int(fail_cost))})
                except Refused:
                    pass
            _release(budgets, hold)
        raise
    actual = cost(result) if callable(cost) else (cap if cost is None
                                                  else cost)
    actual = max(0, min(cap, int(actual))) if cap > 0 else 0
    if hold is not None:
        try:
            if actual > 0:
                budgets.charge(hold, {"flops": actual})
        except Refused:
            _release(budgets, hold)
            raise
        if actual < cap:
            _release(budgets, hold)
    if journal is not None:
        ev, fields = journal(result, actual) if callable(journal) \
            else journal
        with store.transaction():
            store.event(ev, **dict(fields, flops=actual))
    return result
