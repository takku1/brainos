"""Adaptive population cap (demo-only): toward not needing the
8-node cap, without unblocking it.

The fixed cap of 8 was a blunt overload guard. This replaces the
number with a governed ramp:

  * Start at INITIAL (8). The cap is still a cap — creation and
    division remain blocked at it.
  * Every REVIEW_EVERY cycles the cap is reviewed against health
    gates computed from telemetry: budget audit balanced, no
    engine fault, reserves above RESERVE_FLOOR of issued capacity,
    every active node actually earning slots (utilisation), and
    children surviving (recent pruned fraction low).
  * All gates pass for a review -> cap += STEP (2). Slow by
    design: reaching 16 takes four consecutive healthy windows.
  * Any gate fails -> hold. Overload signals (fault, reserves
    critical, audit unbalanced) -> cap -= STEP, floored at
    INITIAL. Lowering never kills nodes; it only blocks new
    creation until the population is below the cap again.
  * CEILING (32) is the hard safety bound that reviews can never
    cross in this demo. Removing it is a separate decision.

Health is measured, not assumed: a review with insufficient data
(no telemetry record yet) holds the cap.
"""


class AdaptiveCap:
    INITIAL = 8
    STEP = 2
    CEILING = 32
    REVIEW_EVERY = 50
    RESERVE_FLOOR = 0.20
    MIN_UTILISATION = 0.5    # fraction of nodes with slots > 0

    def __init__(self, initial=INITIAL, ceiling=CEILING):
        self.current = initial
        self.initial = initial
        self.ceiling = ceiling
        self.last_review_cycle = 0
        self.history = []      # {cycle, before, after, gates}

    def __call__(self):
        return self.current

    def review(self, cycle, health):
        """health = {audit_balanced, fault, reserves_frac,
        utilisation, child_survival, has_data}. Returns the cap."""
        if cycle - self.last_review_cycle < self.REVIEW_EVERY:
            return self.current
        self.last_review_cycle = cycle
        before = self.current
        if not health.get("has_data"):
            gates = {"has_data": False}
            self.history.append({"cycle": cycle, "before": before,
                                 "after": before, "gates": gates})
            return self.current
        gates = {
            "audit_balanced": bool(health.get("audit_balanced")),
            "no_fault": not health.get("fault"),
            "no_starvation": not health.get("starving", 0),
            "reserves_ok": (health.get("reserves_frac") or 0)
                           >= self.RESERVE_FLOOR,
            "utilised": (health.get("utilisation") or 0)
                        >= self.MIN_UTILISATION,
            "children_surviving": (health.get("child_survival")
                                   or 0) >= 0.5,
        }
        overloaded = (health.get("fault")
                      or not health.get("audit_balanced")
                      or (health.get("reserves_frac") or 0) < 0.05)
        if overloaded:
            self.current = max(self.initial, self.current - self.STEP)
        elif all(gates.values()):
            self.current = min(self.ceiling, self.current + self.STEP)
        # else: hold
        self.history.append({"cycle": cycle, "before": before,
                             "after": self.current, "gates": gates,
                             "overloaded": bool(overloaded)})
        return self.current

    def block(self):
        return {"current": self.current, "initial": self.initial,
                "ceiling": self.ceiling, "step": self.STEP,
                "review_every": self.REVIEW_EVERY,
                "last_review_cycle": self.last_review_cycle,
                "history": list(self.history[-6:]),
                "note": "cap earns +2 per fully healthy window; "
                        "holds on any failed gate; steps back under "
                        "overload; never exceeds the safety ceiling"}
