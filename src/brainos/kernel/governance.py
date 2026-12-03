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

__all__ = ["governed", "permit", "governed_job", "reconcile_job"]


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
    """Validate resource reports without truncating, coercing or hiding cost."""
    if value is None:
        return {}
    units = value if isinstance(value, dict) else {default_unit: value}
    if any(not isinstance(k, str) or not k or type(v) is not int or v < 0
           for k, v in units.items()):
        raise Refused("resource reports must contain nonnegative integer quantities")
    return dict(units)


def _bounded_report(reported, reserved):
    charged = {k: min(reserved[k], v) for k, v in reported.items() if k in reserved}
    excess = {k: v - reserved.get(k, 0) for k, v in reported.items()
              if v > reserved.get(k, 0)}
    return charged, excess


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
      the result (each unit must be <= cap). Defaults to cap. Invalid
      reports/pricing exceptions conservatively charge cap and propagate.
      Overruns charge only the reserved portion, journal the excess and
      raise Refused: completed side effects are NOT rolled back here.
    fail_cost: units charged if `do()` raises (None: release all), or
      a callable taking the ORIGINAL EXCEPTION and returning units.
      If failure pricing itself fails, charge the reserved cap
      conservatively and preserve the original exception with a note.
      New code SHOULD pass an explicit fail_cost: attempted work is
      expenditure (Rev2 Section 16).
    journal: (event_kind, fields) or a callable(result, actual) ->
      (event_kind, fields); written after the charge, with the
      actual units merged into fields. None journals nothing.
    deadline/preconditions/idempotency_key/receipt: proposal metadata
      (Rev2 Sections 07/16), journaled with the operation when given.
    """
    cap_units = _as_units(cap)
    permit(authority, principal, kind, target, operation, ttl=ttl)
    hold = None
    if _dominates(cap_units) > 0:
        # Admission is the start of the attempt (ADR 0021): a crash in do()
        # settles this reservation as spent, never as a refund.
        hold = budgets.hold(budget_id, principal, dict(cap_units), started=True)

    def settle(units):
        if hold is not None:
            try:
                if _dominates(units) > 0:
                    budgets.charge(hold, units)
            finally:
                _release(budgets, hold)

    def diagnostic(kind, **fields):
        with store.transaction():
            store.event(kind, operation=operation, target=target,
                        reserved=cap_units, **fields)

    try:
        result = do()
    except BaseException as exc:
        # Retain legacy fail_cost=None semantics: caller declares no
        # consumption (e.g. validation before work). Broken meters cannot
        # turn explicitly priced attempted work into a refund.
        event = None
        try:
            reported = _as_units(fail_cost(exc) if callable(fail_cost) else fail_cost)
            charged, excess = _bounded_report(reported, cap_units)
            if excess:
                exc.add_note("Failure cost exceeds reserved resources; excess recorded")
                event = ("governed-overrun", dict(reported=reported, excess=excess, phase="failure"))
        except BaseException as pricing_error:
            charged = cap_units
            exc.add_note(f"Failure pricing raised {type(pricing_error).__name__}; reserved cap charged")
            event = ("governed-pricing-failed", dict(phase="failure", error=type(pricing_error).__name__))
        try:
            settle(charged)
        except BaseException as settlement_error:
            exc.add_note(f"Failure settlement raised {type(settlement_error).__name__}: {settlement_error}")
        if event:
            try:
                diagnostic(event[0], **event[1])
            except BaseException as journal_error:
                exc.add_note(f"Settlement diagnostic raised {type(journal_error).__name__}")
        raise
    try:
        raw = cost(result) if callable(cost) else (cap if cost is None else cost)
        if raw is None:
            raise Refused("success pricing must report resource quantities")
        reported = _as_units(raw)
    except BaseException as exc:
        # Successful work has already happened. Charge its reservation
        # before propagating broken/invalid success pricing.
        try:
            settle(cap_units)
        except BaseException as settlement_error:
            exc.add_note(f"Pricing-failure settlement raised {type(settlement_error).__name__}: {settlement_error}")
        try:
            diagnostic("governed-pricing-failed", phase="success", error=type(exc).__name__)
        except BaseException as journal_error:
            exc.add_note(f"Settlement diagnostic raised {type(journal_error).__name__}")
        raise
    actual_units, excess = _bounded_report(reported, cap_units)
    settle(actual_units)
    if excess:
        # The ledger cannot pay beyond a reservation; do not silently call
        # the operation successful or manufacture funds. The caller must
        # reconcile/roll back its side effect; governance records the breach.
        diagnostic("governed-overrun", reported=reported, excess=excess, phase="success")
        raise Refused("reported operation cost exceeds reserved resources")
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


def governed_job(runtime, key, *, target, operation, cap, inputs, do,
                 commit, deadline=None, checkpoint=None, check=None):
    """Durable staged job, with one terminal receipt per scoped input key.

    Unlike legacy governed(), admission is committed before invoking do().
    commit(result) may mutate this Store only; external effects are unsupported.
    Interrupted attempts remain running/unknown until explicit reconciliation.
    All attempted work is conservatively priced at cap, including failures.
    check is a trusted setup callback, never read from input data. It runs
    under the Store transaction before admission and again before commit;
    raise to refuse. Completed retries remain historical results, not dispatch.
    """
    from .contracts import digest, quantities
    cap = quantities(cap)
    if check is not None and not callable(check):
        raise Refused("trusted precondition callback required")
    store, budgets = runtime.store, runtime.budgets
    identity = digest(dict(principal=runtime.principal, budget=runtime.budget_id,
                           target=target, operation=operation, cap=cap,
                           inputs=inputs, deadline=deadline))
    with store.transaction():
        rows = store.db.execute("SELECT 1 FROM records WHERE kind=? AND id=?",
                                ("governed-job", key)).fetchone()
        if rows:
            saved = store.get("governed-job", key)
            if saved["identity"] != identity:
                raise Refused("job key reused with different scope or inputs")
            if saved["status"] == "completed":
                return saved["result"]
            raise Refused("job already attempted: " + saved["status"])
        if deadline is not None and runtime.clock() > deadline:
            raise Refused("job deadline expired")
        if check is not None and check() is False:
            raise Refused("trusted precondition refused admission")
        token = permit(runtime.authority, runtime.principal, "task", target, operation)
        # The running attempt record owns this hold (reconcile_job settles it).
        hold = budgets.hold(runtime.budget_id, runtime.principal, cap,
                            attempt=key, started=True)
        saved = dict(id=key, identity=identity, status="running", hold=hold,
                     cap=cap, token=token, target=target, operation=operation,
                     principal=runtime.principal, budget=runtime.budget_id)
        store.put("governed-job", key, saved)
        store.event("job-admitted", job=key, hold=hold, target=target)
        if checkpoint is not None:
            checkpoint()
    try:
        result = do()
        # Refuse unserializable results before any staged promotion.
        digest(result)
        with store.transaction():
            current = store.get("governed-job", key)
            if current["status"] != "running":
                raise Refused("job no longer owns its attempt")
            runtime.authority.check(token, runtime.principal, "task", target, operation)
            if deadline is not None and runtime.clock() > deadline:
                raise Refused("job deadline expired before promotion")
            if check is not None and check() is False:
                raise Refused("trusted precondition refused promotion")
            commit(result)
            budgets.charge(hold, cap)
            saved.update(status="completed", result=result)
            store.put("governed-job", key, saved)
            store.event("job-completed", job=key, charged=cap)
            if checkpoint is not None:
                checkpoint()
        return result
    except Exception as exc:
        with store.transaction():
            current = store.get("governed-job", key)
            if current["status"] == "running":
                budgets.charge(hold, cap)
                current.update(status="failed", error=str(exc))
                store.put("governed-job", key, current)
                store.event("job-failed", job=key, charged=cap, error=str(exc))
                if checkpoint is not None:
                    checkpoint()
        raise


def reconcile_job(runtime, key, *, checkpoint=None):
    """Record crash uncertainty without invoking an unknown effect again."""
    with runtime.store.transaction():
        saved = runtime.store.get("governed-job", key)
        if saved["principal"] != runtime.principal or saved["budget"] != runtime.budget_id:
            raise Refused("job reconciliation scope mismatch")
        if saved["status"] == "running":
            runtime.budgets.charge(saved["hold"], saved["cap"])
            saved.update(status="unknown", error="interrupted attempt; no automatic retry")
            runtime.store.put("governed-job", key, saved)
            runtime.store.event("job-unknown", job=key, charged=saved["cap"])
            if checkpoint is not None:
                checkpoint()
        return saved
