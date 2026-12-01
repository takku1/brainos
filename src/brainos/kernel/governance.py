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


def _as_units(value, default_unit="flops"):
    if value is None:
        return {}
    if isinstance(value, dict):
        return {k: int(v) for k, v in value.items()}
    return {default_unit: int(value)}


def _dominates(units):
    return sum(max(0, v) for v in units.values())


def governed(store, budgets, authority, principal, budget_id, *,
             kind, target, operation, cap, do, cost=None,
             fail_cost=None, journal=None, ttl=600, deadline=None,
             preconditions=None, idempotency_key=None, receipt=None):
    """Run `do()` inside the governed boundary; return its result.

    cap: flops reserved before execution (0 means unpriced: permit
      and journal only). A dict reserves multi-unit holdings
      (e.g. {"flops": n, "ticks": m}); an int means flops.
    cost: units actually charged; an int/dict, or a callable taking
      the result (each unit must be <= cap). Defaults to cap.
    fail_cost: units charged if `do()` raises (None: release all).
      New code SHOULD pass an explicit fail_cost: attempted work is
      expenditure (Rev2 Section 16).
    journal: (event_kind, fields) or a callable(result, actual) ->
      (event_kind, fields); written after the charge, with the
      actual units merged into fields. None journals nothing.
    deadline/preconditions/idempotency_key/receipt: proposal metadata
      (Rev2 Sections 07/16), journaled with the operation when given.
    """
    permit(authority, principal, kind, target, operation, ttl=ttl)
    cap_units = _as_units(cap)
    hold = None
    if _dominates(cap_units) > 0:
        hold = budgets.hold(budget_id, principal, dict(cap_units))
    try:
        result = do()
    except BaseException:
        if hold is not None:
            if fail_cost:
                fail_units = _as_units(
                    fail_cost(result) if callable(fail_cost) else fail_cost)
                capped = {k: max(0, min(cap_units.get(k, 0), v))
                          for k, v in fail_units.items()
                          if k in cap_units}
                try:
                    if _dominates(capped) > 0:
                        budgets.charge(hold, capped)
                except Refused:
                    pass
            _release(budgets, hold)
        raise
    raw = cost(result) if callable(cost) else (cap if cost is None
                                                else cost)
    actual_units = _as_units(raw)
    actual_units = {k: max(0, min(cap_units.get(k, 0), v))
                    for k, v in actual_units.items() if k in cap_units}
    if hold is not None:
        try:
            if _dominates(actual_units) > 0:
                budgets.charge(hold, actual_units)
        except Refused:
            _release(budgets, hold)
            raise
        _release(budgets, hold)
    if journal is not None:
        ev, fields = journal(result, actual_units.get("flops", actual_units)) \
            if callable(journal) else journal
        meta = dict(fields)
        meta.update(actual_units)
        if deadline is not None:
            meta["deadline"] = deadline
        if preconditions is not None:
            meta["preconditions"] = preconditions
        if idempotency_key is not None:
            meta["idempotency_key"] = idempotency_key
        if receipt is not None:
            meta["receipt"] = receipt
        with store.transaction():
            store.event(ev, **meta)
    return result
