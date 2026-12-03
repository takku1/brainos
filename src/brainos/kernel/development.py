"""Unified developmental operation interface.

Every developmental mutation — training, edge candidacy,
revalidation, growth trials — runs the same protocol:

    reserve (hold) -> compute -> charge-or-release -> journal -> permit

`spending` enforces the middle three so mechanisms cannot reinvent
them. Hold-refused (unfunded) and charge-refused (ledger moved
underneath us) stay distinguishable to the caller: the former means
nothing ran, the latter means work ran and must be rolled back and
journaled. Permits stay caller-side: each operation binds its own
operation name via Authority.
"""
from contextlib import contextmanager

from .contracts import Refused

__all__ = ["spending"]


@contextmanager
def spending(budgets, hold, cost, on_spent, fail_cost=None):
    """Charge-or-release around one computed candidate.

    `hold` is an existing reservation, `cost` the exact amount to
    charge, `on_spent()` journals the cause after a successful
    charge. `fail_cost` declares the consumed cost when computation
    FAILS after starting: state rolls back, resources do not —
    attempting work is expenditure even when the candidate is
    rejected. When `fail_cost` is None, failure releases the whole
    hold (correct only where failure means nothing ran, e.g. a
    permit/validation failure before computation).
    On charge refusal the remainder is released and Refused
    propagates so the caller can roll back and journal the skip.
    The hold is marked ``started`` before the work runs (ADR 0021), so a
    crash inside the block settles it as spent, never as a refund.
    """
    budgets.start(hold)
    try:
        yield hold
    except BaseException:
        if fail_cost is not None:
            # Attempted work is expenditure: charge the consumed
            # cost, then release the remainder so no HELD reservation
            # strands the budget.
            try:
                budgets.charge(hold, fail_cost)
                try:
                    budgets.release(hold)
                except Refused:
                    pass
            except Refused:
                try:
                    budgets.release(hold)
                except Refused:
                    pass
                raise
        else:
            try:
                budgets.release(hold)
            except Refused:
                pass
        raise
    try:
        budgets.charge(hold, cost)
    except Refused:
        try:
            budgets.release(hold)
        except Refused:
            pass
        raise
    on_spent()
