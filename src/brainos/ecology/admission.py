"""Bounded exploration beside preferred work; caller supplies eligibility/time."""


def admit_fairly(preferred, candidates, *, cycle, last_served, max_idle=12, slots=1):
    if max_idle < 0 or slots < 0:
        raise ValueError("nonnegative admission limits required")
    selected = list(dict.fromkeys(preferred))
    overdue = [c for c in dict.fromkeys(candidates) if c not in selected
               and cycle - last_served.get(c, cycle) >= max_idle]
    overdue.sort(key=lambda c: (last_served.get(c, cycle), str(c)))
    return selected + overdue[:slots]
