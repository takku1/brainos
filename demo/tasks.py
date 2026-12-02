"""Task learning (demo-only): from sensing to doing.

Vision layer for the cyber ecosystem: installed on a business
server, the agent should not only get better at *detecting* — it
should learn to *do tasks* (triage, isolate, reset, throttle,
verify, ticket) against real systems. This module is the demo
implementation of that layer; src/ stays the pure framework.

Safety/governance contract (the point of the design):
  * Connectors are explicit. The default connector is SIMULATED
    (deterministic, seeded). A real hardware/business connector is
    a configuration decision: `ConnectorConfig.configured` must be
    True AND high-risk tasks still need operator approval — an
    unconfigured real connector REFUSES, it never fakes success.
  * Every executed task runs under a permit + budget hold/charge
    (wired by the server via the kernel); a Refused task is blocked
    and recorded, never half-done.
  * Learning is measured: per-task skill = EMA of observed success
    weighted by reward (outcome quality - cost - latency), and
    task selection is UCB over those skills per campaign regime.
    Capability unlocks are earned (skill threshold), not granted.
"""
import hashlib
import math
import random

# task -> regime affinity, difficulty, risk, flops cost, connector kind
TASKS = {
    "triage-alert": {"regimes": ("phishing", "baseline", "insider"),
                     "difficulty": 0.3, "risk": "low", "flops": 300,
                     "connector": "business", "label": "triage alert queue"},
    "reset-credentials": {"regimes": ("phishing", "insider"),
                          "difficulty": 0.4, "risk": "medium",
                          "flops": 500, "connector": "business",
                          "label": "force credential reset"},
    "throttle-traffic": {"regimes": ("ddos",),
                         "difficulty": 0.4, "risk": "medium",
                         "flops": 600, "connector": "hardware",
                         "label": "rate-limit at edge router"},
    "isolate-endpoint": {"regimes": ("ransomware", "insider"),
                         "difficulty": 0.6, "risk": "high",
                         "flops": 900, "connector": "hardware",
                         "label": "isolate endpoint from LAN"},
    "verify-backups": {"regimes": ("ransomware", "baseline"),
                       "difficulty": 0.3, "risk": "low", "flops": 400,
                       "connector": "hardware",
                       "label": "verify backup integrity"},
    "pin-vendor-build": {"regimes": ("supply-chain",),
                         "difficulty": 0.5, "risk": "medium",
                         "flops": 500, "connector": "business",
                         "label": "pin + verify vendor build"},
    "open-ticket": {"regimes": ("baseline", "phishing", "ddos",
                                "ransomware", "insider", "supply-chain"),
                    "difficulty": 0.2, "risk": "low", "flops": 200,
                    "connector": "business", "label": "open/track ticket"},
    "segment-vendor-access": {"regimes": ("supply-chain", "insider"),
                              "difficulty": 0.7, "risk": "high",
                              "flops": 1000, "connector": "hardware",
                              "label": "segment vendor network access"},
}
UNLOCK_SKILL = 0.55   # high-risk tasks unlock only at this skill
UCB_C = 0.7


def _rng(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return random.Random(eff % (2 ** 31))


class ConnectorRefused(Exception):
    """A connector that will not act: unconfigured real target, or
    approval missing. Surfaces as a blocked task, never a fake win."""


class SimulatedConnector:
    """Deterministic simulated estate: success probability rises
    with the acting sensor's measured detection and falls with
    task difficulty. Same (task, regime, cycle-class) -> same roll."""

    kind = "simulated"

    def __init__(self, name="sim-estate"):
        self.name = name

    def execute(self, task_id, regime, detection, salt=0):
        spec = TASKS[task_id]
        p = 0.25 + 0.65 * (detection or 0.0) - 0.35 * spec["difficulty"]
        p = max(0.05, min(0.97, p))
        rng = _rng("task", task_id, regime, salt)
        ok = rng.random() < p
        latency = round(20 + 180 * spec["difficulty"]
                        + rng.random() * 40, 1)
        return {"ok": ok, "latency_ms": latency,
                "detail": "simulated %s on %s" % (task_id, regime),
                "connector": self.name}


class RealConnector:
    """Placeholder for actual hardware/business systems (router API,
    IdP, ticketing, hypervisor...). Refuses until explicitly
    configured with a target + credentials reference; even then the
    server must pass operator approval for high-risk tasks. This
    class intentionally performs no real action in the demo."""

    kind = "real"

    def __init__(self, name, configured=False, target=None):
        self.name, self.configured, self.target = name, configured, target

    def execute(self, task_id, regime, detection, salt=0):
        if not self.configured or not self.target:
            raise ConnectorRefused(
                "real connector '%s' not configured (no target); "
                "refusing to fake execution" % self.name)
        raise ConnectorRefused(
            "real execution is out of demo scope; wire the target "
            "system's API here behind operator approval")


class TaskLearner:
    """Per-task skill from observed outcomes + UCB task selection."""

    def __init__(self):
        self.stats = {t: {"attempts": 0, "successes": 0, "skill": 0.5,
                          "reward_ema": 0.0, "latency_ema": None}
                      for t in TASKS}
        self.history = []       # recent executions (bounded in server)
        self.total = 0          # completed executions (observed)
        self.blocked_total = 0  # executions refused before outcome

    def record_blocked(self):
        self.blocked_total += 1

    def unlocked(self, task_id):
        if TASKS[task_id]["risk"] != "high":
            return True
        # Earned: some related experience must have paid off first.
        proven = [s for t, s in self.stats.items()
                  if TASKS[t]["risk"] != "high" and s["attempts"] >= 2
                  and s["skill"] >= UNLOCK_SKILL]
        return bool(proven)

    def choose(self, regime, detection):
        """UCB over regime-relevant, unlocked tasks. Exploration is
        explicit (bonus shrinks with attempts); blocked-by-lock
        tasks are reported by the caller, never silently chosen."""
        # Unclassified live contexts have no campaign-to-profession mapping.
        # Primitive availability and observed outcomes determine exploration.
        cands = [t for t, s in TASKS.items()
                 if (regime.startswith("context-") or regime in s["regimes"])
                 and self.unlocked(t)]
        if not cands:
            cands = ["open-ticket"]
        def score(t):
            s = self.stats[t]
            bonus = UCB_C * math.sqrt(
                math.log(self.total + 2) / (s["attempts"] + 1))
            return s["skill"] + bonus
        return max(cands, key=score)

    def observe(self, task_id, result, flops):
        s = self.stats[task_id]
        s["attempts"] += 1
        self.total += 1
        ok = bool(result.get("ok"))
        s["successes"] += int(ok)
        lat = result.get("latency_ms") or 0.0
        reward = (1.0 if ok else -0.5) - 0.001 * flops - 0.001 * lat
        s["reward_ema"] = 0.8 * s["reward_ema"] + 0.2 * reward
        s["skill"] = 0.85 * s["skill"] + 0.15 * (1.0 if ok else 0.0)
        s["latency_ema"] = lat if s["latency_ema"] is None else (
            0.8 * s["latency_ema"] + 0.2 * lat)
        return reward

    def block(self):
        """Snapshot block for /api + CYBER view."""
        return {
            "vision": "learn to do tasks against business/hardware "
                      "systems; simulated connectors until a real "
                      "target is explicitly configured + approved",
            "tasks": {t: {"label": s["label"], "risk": s["risk"],
                          "connector_kind": s["connector"],
                          "unlocked": self.unlocked(t),
                          "attempts": self.stats[t]["attempts"],
                          "successes": self.stats[t]["successes"],
                          "skill": round(self.stats[t]["skill"], 3),
                          "reward_ema": round(
                              self.stats[t]["reward_ema"], 3),
                          "latency_ema": self.stats[t]["latency_ema"]}
                      for t, s in TASKS.items()},
            "recent": list(self.history[-12:]),
            # Denominators reconciled (external review): attempts =
            # executions started, completed = outcomes observed,
            # blocked = refused before outcome, pending = 0 here.
            # Success rate is over COMPLETED only; never mix bases.
            "total_executions": self.total,
            "denominators": {
                "executions_started": self.total + self.blocked_total,
                "completed_outcomes": sum(
                    s["attempts"] for s in self.stats.values()),
                "successes": sum(s["successes"]
                                 for s in self.stats.values()),
                "blocked_before_outcome": self.blocked_total,
                "pending": 0,
                "success_rate_completed": (
                    sum(s["successes"] for s in self.stats.values())
                    / max(1, sum(s["attempts"]
                                 for s in self.stats.values())))},
            "capabilities_earned": sorted(
                t for t in TASKS if TASKS[t]["risk"] == "high"
                and self.unlocked(t)),
        }
