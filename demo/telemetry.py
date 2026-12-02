"""Observatory telemetry: collect as much diagnostic data as possible.

Demo-local, stdlib only, never mutates src/ semantics. Three layers:

1. Per-cycle records (ring buffer): every snapshot is reduced to a
   flat record — kernel/budget/store state, per-net and per-edge
   distributions, resource burn, intent, science scalars — so trends
   and regressions are visible, exportable (JSONL/CSV), and testable
   without replaying the whole snapshot history.
2. Diagnostics ("what's wrong"): deterministic rules over the latest
   record + window. Each finding has code/severity/evidence. This is
   the answer to "see what's going on, what's wrong": starving nets,
   frozen learning, budget imbalance, pending effects, non-finite
   probes, concentration, divergence waste, sealed-science staleness,
   intent deficit, store growth.
3. Goal-0 sequential probe + src coverage: the demo previously had
   zero visibility into goal0/goal0_seq (the current open line,
   docs 48/49), the kernel (authority/resources/store/scheduler/
   lifecycle/medium), valuation, gating, and lifecycle. The probe
   runs the faithful SequentialGoal0 on synthetic engineering seeds
   (500s, never spent 31-110, never sealed 9021/9022) in a temp
   store; coverage() honestly maps every src module to
   live/partial/not-wired so nothing is silently simulated.
"""
import csv
import io
import json
import math
import tempfile
import time
from collections import Counter, deque
from pathlib import Path

CAP = 600  # per-cycle records kept in memory; export before loss


def _f(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) \
        and math.isfinite(v) else None


def _pct(vals, p):
    xs = sorted(v for v in vals if v is not None)
    if not xs:
        return None
    k = min(len(xs) - 1, max(0, int(round(p / 100.0 * (len(xs) - 1)))))
    return xs[k]


def _dist(vals):
    xs = [v for v in vals if v is not None]
    if not xs:
        return {"n": 0, "min": None, "p50": None, "p95": None,
                "max": None, "mean": None}
    return {"n": len(xs), "min": min(xs), "p50": _pct(xs, 50),
            "p95": _pct(xs, 95), "max": max(xs),
            "mean": sum(xs) / len(xs)}


def _entropy(counts):
    tot = sum(counts) or 0
    if not tot:
        return 0.0
    return -sum((c / tot) * math.log2(c / tot) for c in counts if c)


# ---------------------------------------------------------------- coverage
# Honest map: module -> (status, what telemetry shows, source).
# live = exercised by the running demo loop; partial = read/derived;
# not-wired = exists in src, demo never invokes it (named, not faked).
COVERAGE = [
    ("authority", "live", "permits via intent allocate + forest ops",
     "snapshot.resources/governance, telemetry.kernel"),
    ("resources (Budgets)", "live", "holds/charges/audit every cycle",
     "resources.audit, burn, reserves"),
    ("store (Store)", "live", "journal + records + effects counts",
     "telemetry.kernel.store_records/effects/journal"),
    ("contracts", "live", "Refused paths surface as blocked/fault",
     "intent.blocked, diagnostics"),
    ("forest", "live", "population stepped per cycle; core "
     "add_net/remove_net membership (cell-added/removed)",
     "nets/edges/science/history"),
    ("nets (TinyNet)", "live", "per-net mse/flops/gains/params",
     "nets[], competence_history"),
    ("edges (EdgeAdapter)", "live", "state/w/evidence/removal delta",
     "edges[], science.edge_utility"),
    ("seasons + controls (ENVS)", "live", "regime schedule + env select",
     "regime/schedule/config.env"),
    ("complement", "live", "error_report/pearson/complementarity",
     "science.correlations/collective"),
    ("gating", "live", "1B-R gate verdicts + edge promotion/retirement",
     "edges[].verdict, verdict tallies"),
    ("valuation", "live", "GainPerCost + candidate contracts in Regulator",
     "science.econ.gain_per_flop, health.regulation"),
    ("development", "live", "per-cycle spending + burn breakdown",
     "resources.burn/lifetime"),
    ("topology (edge_seed)", "live", "fixed/learned/dynamic seeding",
     "config.edge_mode, forest._discovery"),
    ("operational", "live", "per-cell purpose/objective/action/contribution",
     "nets[].operational, intent_view"),
    ("cognition.regulation (Regulator)", "live",
     "disagreement diagnosis + persistence-gated response selection",
     "health.regulation"),
    ("goal0_seq (SequentialGoal0)", "probe",
     "governed sequential arms on synthetic seeds, temp store",
     "/api/goal0 (on demand)"),
    ("goal0 (retrospective, DEPRECATED doc49)", "probe",
     "shown only as deprecated; never presented as evidence",
     "/api/goal0.deprecated_note"),
    ("scheduler (Scheduler)", "live",
     "cells registered & ticked via Scheduler.step per cycle",
     "runtime.scheduler_*"),
    ("lifecycle (Lifecycle)", "live",
     "assess() per cycle; dorm/wake/retire wired to DevOps",
     "runtime.lifecycle"),
    ("medium (Medium)", "live",
     "two-plane semantic topics + regulatory gain/pressure",
     "runtime.medium"),
    ("runtime (Runtime)", "live",
     "Engine opens via Runtime.open_forest composition root",
     "runtime, telemetry.kernel"),
    ("cell (Cell)", "live",
     "each TinyNet paired with a Cell in Scheduler.cells",
     "runtime.cells"),
    ("ecology.responsibility", "live",
     "core responsibility router selects trainees and verifies moves",
     "routing, nets[].operational"),
    ("cognition.devmemory", "live",
     "latent unit traces and contextual penalties; checkpointed via router",
     "routing.memory"),
    ("ecology.interoception", "not-wired",
     "standalone interoceptive model; demo health instruments compute their own signals",
     "coverage only"),
    ("ecology.inheritance", "not-wired",
     "critical adoption is used by organization fixtures; live division copies weights",
     "coverage only"),
    ("ecology.structure", "not-wired",
     "standalone structural transactions; Forest implements its own growth trials",
     "coverage only"),
    ("kernel.governance", "live",
     "permit and budget gated developmental operations",
     "governance"),
    ("kernel.proposals", "live",
     "reference selector used by cognition.regulation",
     "health.regulation"),
    ("capabilities.skills", "not-wired",
     "skill registry is separate from the demo task learner",
     "coverage only"),
    ("spiral.cell", "not-wired",
     "optional PyTorch cell; separate demo/spiral_bench runners; Forest uses TinyNet",
     "coverage only"),
    ("cognition.development (DevelopmentLoop)", "not-wired",
     "domain-free doc 80 loop tested in fixture; demo uses devops.py",
     "coverage only"),
    ("ecology.organization (Organization)", "not-wired",
     "31-op doc 80 organization tested in fixture; not in live Forest",
     "coverage only"),
    ("cognition.epistemic", "not-wired",
     "research-as-a-service retention tested in fixture; not live",
     "coverage only"),
    ("cognition.reliability", "not-wired",
     "Brier-weighted hallucination defense tested in fixture; not live",
     "coverage only"),
    ("exp1a/1b/1bc/1br/1e/1f, exp_goal0*", "not-wired",
     "batch experiments; run via their own mains, not the live demo",
     "coverage only"),
]


def coverage():
    return [{"module": m, "status": s, "detail": d, "telemetry": t}
            for m, s, d, t in COVERAGE]


# ---------------------------------------------------------------- diagnostics
def diagnose(rec, window=()):
    """Deterministic what's-wrong rules. rec = latest cycle record,
    window = recent records (oldest..newest). Returns findings list."""
    out = []

    def add(code, sev, msg, evidence=None):
        out.append({"code": code, "severity": sev, "message": msg,
                    "evidence": evidence or {}})

    if not rec:
        add("no_data", "warn", "no cycles recorded yet")
        return out
    k = rec.get("kernel") or {}
    if k.get("audit_balanced") is False:
        add("budget_imbalanced", "crit",
            "budget audit unbalanced: available+spent+held != capacity",
            {"audit": k.get("audit")})
    if (k.get("effects_pending") or 0) > 0:
        add("effects_pending", "warn",
            "journaled effects not yet acknowledged (reconcile owed)",
            {"pending": k["effects_pending"]})
    if rec.get("fault"):
        add("engine_fault", "crit", "engine fault / breaker state present",
            {"fault": rec["fault"], "fail_streak": rec.get("fail_streak")})
    nets = rec.get("nets") or []
    starving = [n["id"] for n in nets if (n.get("idle_cycles") or 0) >= 12]
    if starving:
        add("nets_starving", "warn",
            "%d net(s) idle >=12 cycles (starvation/floor may not fire)"
            % len(starving), {"nets": starving})
    nonfinite = [n["id"] for n in nets if n.get("mse") is None]
    if nonfinite and (rec.get("cycle") or 0) > 5:
        add("probe_nonfinite", "warn",
            "%d net(s) with non-finite/unevaluated held-probe MSE"
            % len(nonfinite), {"nets": nonfinite})
    if (rec.get("concentration") or 0) > 0.5:
        add("compute_concentrated", "warn",
            "compute concentration (HHI) > 0.5: one net dominates spend",
            {"concentration": rec["concentration"]})
    if (rec.get("div_waste_flops") or 0) > 0:
        add("divergence_waste", "info",
            "flops charged on divergent attempts (wasted compute)",
            {"flops": rec["div_waste_flops"],
             "by_regime": rec.get("div_by_regime")})
    if rec.get("frozen"):
        add("learning_frozen", "crit",
            "no learning in window while messages still flow",
            {"cycles_since_learning": rec.get("cycles_since_learning")})
    res = rec.get("resources") or {}
    cap = res.get("reserve_cap") or 0
    if cap and (res.get("reserves") or 0) < 0.05 * cap:
        add("reserves_low", "warn", "reserves below 5% of cap",
            {"reserves": res.get("reserves"), "cap": cap})
    intent = rec.get("intent") or {}
    if intent.get("availability") is not None and \
            intent["availability"] < (intent.get("target") or 0.99):
        add("intent_below_target", "warn",
            "intent availability below target",
            {"availability": intent["availability"],
             "target": intent.get("target"),
             "deficit_pp": intent.get("deficit_pp"),
             "blocked": intent.get("blocked")})
    if (intent.get("blocked") or 0) > 0:
        add("intent_blocked_ticks", "info",
            "intent ticks blocked by Refused (budget/permit)",
            {"blocked": intent["blocked"]})
    if rec.get("science_stale"):
        add("science_stale", "info",
            "science block not recomputed this cycle",
            {"science_cycle": rec.get("science_cycle"),
             "cycle": rec.get("cycle")})
    # window trends: store growth + mse regression
    if len(window) >= 10:
        first, last = window[0], window[-1]
        g = (last.get("store_total") or 0) - (first.get("store_total") or 0)
        if g > 1000:
            add("store_growing_fast", "info",
                "store records grew %d in window (reclaim candidate)" % g,
                {"delta": g, "total": last.get("store_total")})
        # Same-regime only: comparing MSE across a regime rotation
        # cries wolf (live run: fired 19x while MSE improved).
        same = [r for r in list(window) + [rec]
                if r.get("regime") == rec.get("regime")
                and r.get("avg_mse") is not None]
        if len(same) >= 3:
            a, b = same[0]["avg_mse"], same[-1]["avg_mse"]
            if b > a * 1.5 and b - a > 0.01:
                add("mse_regressing", "warn",
                    "avg held-probe MSE regressed >50 pct within "
                    "regime " + str(rec.get("regime")),
                    {"from": a, "to": b, "regime": rec.get("regime"),
                     "samples": len(same)})
    sev_rank = {"crit": 0, "warn": 1, "info": 2}
    out.sort(key=lambda d: sev_rank.get(d["severity"], 3))
    return out


GOAL0_DIAG = [
    ("g2_not_beating_g1", "warn",
     "G2 (scored diagnosis) does not beat G1 (fixed rules): "
     "formation claim unsupported (docs 48/49)"),
    ("goal0_blocked", "info",
     "Goal-0 episodes had blocked ticks (budget refusal, unserved)"),
    ("goal0_over_ceiling", "crit",
     "Goal-0 episode spend exceeded CEILING"),
    ("goal0_high_unknown", "info",
     "G2 frequently rejects to UNKNOWN/defer (posterior < 0.45)"),
]


def diagnose_goal0(probe):
    if not probe or not probe.get("arms"):
        return []
    out = []
    arms = probe["arms"]
    g1, g2 = arms.get("G1"), arms.get("G2")
    if g1 and g2 and g2["appropriate_mean"] <= g1["appropriate_mean"]:
        out.append({"code": GOAL0_DIAG[0][0], "severity": GOAL0_DIAG[0][1],
                    "message": GOAL0_DIAG[0][2],
                    "evidence": {"G1": g1["appropriate_mean"],
                                 "G2": g2["appropriate_mean"]}})
    blocked = sum(a.get("blocked_ticks_total", 0) for a in arms.values())
    if blocked:
        out.append({"code": "goal0_blocked", "severity": "info",
                    "message": GOAL0_DIAG[1][2],
                    "evidence": {"blocked_ticks": blocked}})
    if any(a.get("over_ceiling_n", 0) for a in arms.values()):
        out.append({"code": "goal0_over_ceiling", "severity": "crit",
                    "message": GOAL0_DIAG[2][2], "evidence": {}})
    if g2 and (g2.get("unknown_rate") or 0) > 0.4:
        out.append({"code": "goal0_high_unknown", "severity": "info",
                    "message": GOAL0_DIAG[3][2],
                    "evidence": {"unknown_rate": g2["unknown_rate"]}})
    return out


# ---------------------------------------------------------------- collector
def record_from_snapshot(snap, kernel=None):
    """Reduce one engine snapshot to a flat, exportable cycle record.
    kernel = {audit, store_records, effects_pending, effects_total,
    journal_events, db_bytes} gathered by the server (store access
    stays server-side; this function is pure)."""
    kernel = kernel or {}
    nets = snap.get("nets") or []
    edges = snap.get("edges") or []
    metrics = snap.get("metrics") or {}
    resources = snap.get("resources") or {}
    science = snap.get("science") or {}
    coll = science.get("collective") or {}
    store_records = kernel.get("store_records") or resources.get(
        "store_records") or {}
    rec = {
        "ts": time.time(), "cycle": snap.get("cycle"),
        "regime": snap.get("regime"), "env": snap.get("env"),
        "running": snap.get("running"), "fault": snap.get("fault"),
        "fail_streak": snap.get("fail_streak"),
        "avg_mse": _f(metrics.get("avg_mse")),
        "best_mse": _f(metrics.get("best_mse")),
        "best_owner_mse": _f(metrics.get("best_owner_mse")),
        "active_edges": metrics.get("active_edges"),
        "deliveries": metrics.get("deliveries"),
        "spent": metrics.get("spent"),
        "compute_pct": _f(metrics.get("compute_pct")),
        "diversity": _f(metrics.get("diversity")),
        "concentration": _f(metrics.get("concentration")),
        "total_params": metrics.get("total_params"),
        "measured_flops": metrics.get("measured_flops"),
        "mse_dist": _dist([n.get("mse") for n in nets]),
        "flops_dist": _dist([n.get("flops") for n in nets]),
        "gains_mean": (sum(g for n in nets for g in (n.get("gains") or []))
                       / max(1, sum(len(n.get("gains") or []) for n in nets))),
        "edge_states": dict(Counter(e.get("state") for e in edges)),
        "edge_w_dist": _dist([e.get("w") for e in edges
                              if e.get("state") == "active"]),
        "nets": [{"id": n.get("id"), "mse": _f(n.get("mse")),
                  "flops": n.get("flops"), "slots": n.get("slots"),
                  "idle_cycles": n.get("idle_cycles"),
                  "status": n.get("status"), "skips": n.get("skips"),
                  "rho": _f(n.get("rho"))} for n in nets],
        "resources": {"reserves": resources.get("reserves"),
                      "reserve_cap": resources.get("reserve_cap"),
                      "income": resources.get("income"),
                      "burn": resources.get("burn"),
                      "lifetime_charged_train":
                          resources.get("lifetime_charged_train")},
        "kernel": {"audit_balanced": (resources.get("audit") or {}).get(
                       "balanced"),
                   "audit": (resources.get("audit") or {}).get("detail"),
                   "store_records": store_records,
                   "effects_pending": kernel.get("effects_pending"),
                   "effects_total": kernel.get("effects_total"),
                   "journal_events": kernel.get("journal_events"),
                   "db_bytes": kernel.get("db_bytes"),
                   "permits_active": kernel.get("permits_active"),
                   "permits_revoked": kernel.get("permits_revoked"),
                   "permits_expired": kernel.get("permits_expired"),
                   "holdings_live": kernel.get("holdings_live"),
                   "holdings_terminal": kernel.get("holdings_terminal"),
                   "ckpt_count": kernel.get("ckpt_count"),
                   "ckpt_bytes": kernel.get("ckpt_bytes"),
                   "step_ms": kernel.get("step_ms")},
        "store_total": sum(store_records.values()),
        "intent": snap.get("intent"),
        "science": {"deploy": _f(coll.get("deploy")),
                    "best_solo": _f(coll.get("best_solo")),
                    "complementarity": _f(coll.get("complementarity")),
                    "mean_signed": _f((science.get("correlations") or {})
                                      .get("mean_signed")),
                    "mean_sq": _f((science.get("correlations") or {})
                                  .get("mean_sq"))},
        "science_cycle": snap.get("science_cycle"),
        # Stale only when science has fallen behind its own cadence:
        # it runs every `science_every` cycles by design (doc 76), so
        # a gap shorter than that is the schedule, not staleness.
        "science_stale": (snap.get("science_cycle") is not None
                          and snap.get("cycle") is not None
                          and snap["cycle"] - snap["science_cycle"]
                          >= max(1, (((snap.get("health") or {})
                                      .get("spend") or {})
                                     .get("science_every") or 1)) + 1),
        "frozen": bool((snap.get("freeze") or {}).get("frozen")),
        "cycles_since_learning": (snap.get("freeze") or {}).get(
            "cycles_since_learning"),
        "div_waste_flops": (snap.get("stability") or {}).get(
            "div_waste_flops"),
        "div_by_regime": (snap.get("stability") or {}).get(
            "div_by_regime"),
        "gov_counts": dict(snap.get("science", {}).get("governance") or {}),
        "event_kinds": dict(Counter(e.get("kind") for e in
                                    (snap.get("events") or []))),
    }
    rec["diagnostics"] = diagnose(rec)
    return rec


class TelemetryCollector:
    """Bounded ring buffer of cycle records + latest diagnostics."""

    def __init__(self, capacity=CAP):
        self.buf = deque(maxlen=capacity)
        self.capacity = capacity
        self.dropped = 0

    def record(self, rec):
        if len(self.buf) >= self.capacity:
            self.dropped += 1
        # refresh diagnostics with window context
        rec["diagnostics"] = diagnose(rec, list(self.buf)[-20:])
        self.buf.append(rec)
        return rec

    def record_snapshot(self, snap, kernel=None):
        return self.record(record_from_snapshot(snap, kernel))

    def latest(self):
        return self.buf[-1] if self.buf else None

    def history(self, limit=120):
        return list(self.buf)[-limit:]

    def clear(self):
        self.buf.clear()
        self.dropped = 0

    def summary(self):
        last = self.latest()
        hist = list(self.buf)
        return {
            "records": len(hist), "capacity": self.capacity,
            "dropped": self.dropped,
            "first_cycle": hist[0]["cycle"] if hist else None,
            "last_cycle": last["cycle"] if last else None,
            "diagnostics": (last or {}).get("diagnostics") or [],
            "diag_counts": dict(Counter(
                d["code"] for r in hist for d in r.get("diagnostics") or [])),
            "event_kind_totals": dict(sum(
                (Counter(r.get("event_kinds") or {}) for r in hist),
                Counter())),
            "mse_trend": [{"cycle": r["cycle"], "avg_mse": r["avg_mse"],
                           "best_mse": r["best_mse"]} for r in hist[-60:]],
            "burn_totals": {
                k: sum(((r.get("resources") or {}).get("burn") or {}).get(k, 0)
                       or 0 for r in hist)
                for k in ("cell_train", "edge_total", "measured")},
            "latest": last,
        }

    def export_jsonl(self):
        return "\n".join(json.dumps(r, default=str) for r in self.buf)

    def export_csv(self):
        cols = ["ts", "cycle", "regime", "env", "avg_mse", "best_mse",
                "active_edges", "deliveries", "spent", "compute_pct",
                "concentration", "diversity", "store_total",
                "effects_pending", "frozen"]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in self.buf:
            row = dict(r)
            row["effects_pending"] = (r.get("kernel") or {}).get(
                "effects_pending")
            w.writerow(row)
        return buf.getvalue()

    def export_json(self):
        return json.dumps({"records": list(self.buf),
                           "summary_diag_counts": self.summary()
                           ["diag_counts"]}, default=str)


# ---------------------------------------------------------------- goal-0 probe
_GOAL0_CACHE = {}


def run_goal0_probe(seeds=range(500, 504), arms=("G0-none", "G0-scheduled",
                                                 "G1", "G2", "D1", "Random"),
                    cells=None, ticks=100, force=False):
    """Governed SequentialGoal0 on synthetic engineering seeds only.
    Temp store: the live observatory DB is never touched. Calibration
    is fit in-memory (C0 family 21) and hashed; nothing is written to
    results/ and no frozen artifact is regenerated on disk."""
    key = (tuple(seeds), tuple(arms), tuple(cells or ()), ticks)
    if not force and key in _GOAL0_CACHE:
        return _GOAL0_CACHE[key]
    from brainos.kernel.authority import Authority
    from brainos.cognition.goal0_seq import (CELLS as SEQ_CELLS, SequentialGoal0,
                                   _cal_hash, fit_calibration)
    from brainos.kernel.resources import Budgets
    from brainos.kernel.store import Store
    cells = tuple(cells or SEQ_CELLS)
    cal = fit_calibration()
    rows = []
    with tempfile.TemporaryDirectory() as d:
        store = Store(str(Path(d) / "goal0-probe.db"))
        try:
            auth = Authority(store)
            budgets = Budgets(store)
            bid = budgets.create("operator", {"flops": 10 ** 9})
            runner = SequentialGoal0(store, budgets, auth, bid,
                                     "operator", cal)
            for seed in seeds:
                for cell in cells:
                    for arm in arms:
                        r = runner.run(cell, seed, arm, ticks=ticks)
                        r["seed"] = seed
                        r["arm"] = arm
                        if r.get("posterior"):
                            r["posterior"] = r["posterior"]
                        rows.append(r)
            audit = budgets.audit(bid)
        finally:
            store.close()
    # _score has no posterior field passthrough for all arms; keep rows
    # JSON-clean (drop non-finite).
    def clean(o):
        if isinstance(o, float) and not math.isfinite(o):
            return None
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        return o
    rows = [clean(r) for r in rows]
    agg = {}
    for arm in arms:
        rs = [r for r in rows if r["arm"] == arm]
        if not rs:
            continue
        agg[arm] = {
            "n": len(rs),
            "appropriate_mean": sum(r["appropriate"] for r in rs) / len(rs),
            "explanation_accuracy": sum(
                1 for r in rs if r["explanation_correct"]) / len(rs),
            "availability_full_mean": sum(
                r["availability_full"] for r in rs) / len(rs),
            "waste_excess_mean": sum(r["waste_excess"] for r in rs) / len(rs),
            "spend_mean": sum(r["spend"] for r in rs) / len(rs),
            "invest_spend_mean": sum(r["invest_spend"] for r in rs) / len(rs),
            "blocked_ticks_total": sum(r["blocked_ticks"] for r in rs),
            "over_ceiling_n": sum(1 for r in rs if r["spend_over_ceiling"]),
            "fired_rate": sum(1 for r in rs if r["fired_at"] is not None)
            / len(rs),
            "unknown_rate": sum(1 for r in rs
                                if r.get("explanation") in (None, "unknown"))
            / len(rs),
            "by_cell": {c: (sum(r["appropriate"] for r in rs
                                if r["cell"] == c)
                            / max(1, sum(1 for r in rs if r["cell"] == c)))
                        for c in cells},
        }
    confusion = {}
    for r in rows:
        if r["arm"] in ("G1", "G2"):
            confusion.setdefault(r["arm"], {}).setdefault(
                r["cell"], Counter())[r.get("explanation") or "none"] += 1
    probe = {
        "protocol": "engineering validation only (doc 49); synthetic "
                    "seeds 500s; not scientific evaluation",
        "deprecated_note": "goal0.py retrospective classifier (doc 48 "
                           "numbers) is DEPRECATED per doc 49 and is "
                           "not run here; only goal0_seq is probed",
        "calibration_sha256": _cal_hash(cal),
        "seeds": list(seeds), "cells": list(cells), "arms": list(arms),
        "ticks": ticks, "budget_audit_balanced": audit["balanced"],
        "arms_agg": agg, "arms": agg,  # alias for diagnose_goal0
        "confusion": {a: {c: dict(v) for c, v in m.items()}
                      for a, m in confusion.items()},
        "rows": rows,
    }
    probe["diagnostics"] = diagnose_goal0(probe)
    _GOAL0_CACHE[key] = probe
    return probe

