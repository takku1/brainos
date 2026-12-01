"""Interoceptive regulation: viable bands, filtered pressure, shadow prices.

Rev2 Section 06. Internal sensing reports reserves, queue age, missed
deadlines, uncertain predictions, forgetting, redundant comms, measured
interference. Slow modulation changes local thresholds — it never mints
resources or bypasses permits. Minimum service + bounded gains +
anti-windup hold against starvation positive feedback.
"""

__all__ = ["band_error", "filter_pressure", "shadow_price_step",
           "reserve_step"]


def band_error(x, lower, upper):
    """Distance outside the viable band; 0 inside. Units are the
    signal's own units — the caller defines them, never the dashboard."""
    if x < lower:
        return lower - x
    if x > upper:
        return x - upper
    return 0.0


def filter_pressure(p, measured, tau):
    """First-order filtered pressure: p += (measured - p) / tau."""
    tau = max(1.0, float(tau))
    return float(p) + (float(measured) - float(p)) / tau


def shadow_price_step(lam, usage, baseline, eta=0.1, lam_max=10.0):
    """Dual-ascent shadow price: lam += eta * (usage - baseline)."""
    lam = float(lam) + float(eta) * (float(usage) - float(baseline))
    return max(0.0, min(float(lam_max), lam))


def reserve_step(reserve, income, charge, cap):
    """Actual reserves: R += income - charge, clamped to [0, cap]."""
    return max(0.0, min(float(cap), float(reserve) + float(income)
                         - float(charge)))
