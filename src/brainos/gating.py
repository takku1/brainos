"""Promotion gate and overflow-safe probe math (extracted from forest).

The 1B-R gate and its guards live here so experimental runners,
tests, and future mechanisms share one definition. Forest re-exports
every name for backward compatibility.
"""
import math

__all__ = ["PROMOTE_MARGIN_REL", "PROMOTE_MARGIN_ABS",
           "gate_decision", "_safe_mse", "_diverged"]

# Promotion margins (declared resource/evidence price of a new edge):
# the candidate must beat the no-edge baseline AND the shuffled
# control by at least 1% relative and 1e-9 absolute MSE.
PROMOTE_MARGIN_REL = 0.01
PROMOTE_MARGIN_ABS = 1e-9


def _safe_mse(f_vals, targets):
    """Mean squared error that cannot raise on overflow.

    Squared residuals beyond float range yield +inf, which the gate
    treats as automatic rejection on the divergent path (see
    _diverged). The journal only ever carries finite values.
    """
    tot = 0.0
    n = len(targets)
    try:
        for f, t in zip(f_vals, targets):
            d = f - t
            tot += d * d
    except OverflowError:
        return float("inf")
    return tot / max(1, n)


def _diverged(*vals):
    """True when any present measurement is non-finite.

    None means 'no control' (e.g. a missing stale probe) -- unknown,
    not divergence. inf/nan mean the candidate fit blew up: reject it,
    roll it back, and journal a finite verdict, never the raw values.
    """
    return any(v is not None and not math.isfinite(v) for v in vals)


def gate_decision(base, true, shuf, stale=None):
    """1B-R promotion gate: beat doing nothing AND beat noise.

    base: held-probe loss with no message. true: with the candidate
    message. shuf: with a shuffled (content-destroyed) message.
    stale (optional): with a previous-block message; reported, and
    when present the candidate must beat it too.
    """
    if not (true + PROMOTE_MARGIN_ABS < base):
        return False
    if (base - true) / max(base, 1e-12) < PROMOTE_MARGIN_REL:
        return False
    if not (true + PROMOTE_MARGIN_ABS < shuf):
        return False
    if stale is not None and not (true + PROMOTE_MARGIN_ABS < stale):
        return False
    return True
