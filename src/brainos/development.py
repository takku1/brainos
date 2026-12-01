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
def spending(budgets, hold, cost, on_spent):
    """Charge-or-release around one computed candidate.

    `hold` is an existing reservation, `cost` the exact amount to
    charge, `on_spent()` journals the cause after a successful
    charge. On compute failure the hold is released and the error
    propagates (nothing is charged for work that never finished).
    On charge refusal the hold is released and Refused propagates
    so the caller can roll back and journal the skip.
    """
    try:
        yield hold
    except BaseException:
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
