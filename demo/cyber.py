"""SOC translation layer (demo-only): turn observatory measurements
into a cybersecurity operations picture — without inventing src data.

Honesty contract: every number here is either (a) measured by the
engine (held-probe MSE, edge deliveries, journal outcomes, budget
state, telemetry diagnostics) or (b) a clearly-labelled demo scenario
translation of (a) (incident estimates from regime severity x
detection error). Nothing is presented as a real-world detection
claim; this is a simulated estate for exercising BrainOS.

Mapping (demo interpretation, stated in the UI):
  cells        -> sensors / defender agents (identity from measured evidence)
  regimes      -> attack campaigns (cyber_env.INTEL)
  probe MSE    -> detection error (lower = sensor sees clearly)
  deliveries   -> intel sharing between sensors
  active edges -> corroboration links
  blocked/refusals, starving, frozen (telemetry) -> SOC faults
  sunlight/budget -> SOC operating budget (governed response spend)
"""
import math

from cyber_env import INTEL

THREAT_LEVELS = ("low", "guarded", "elevated", "high", "critical")

# Terminology (principal's definition, demo-wide):
#   GOAL   = what a node is for — its enduring purpose.
#   INTENT = the actions the node selects to pursue that goal right
#            now: train, execute a response task, send intel to a
#            neighbour, or request corroboration from one. Intent is
#            a stream of chosen actions, not a second purpose.
#
# Nodes are NOT predefined (principal correction): every node starts
# BLANK — no assigned role, no assigned goal. What a node becomes is
# formed by the system and only ever DESCRIBED from measured data:
# which signal family its learned gain mask concentrates on, and
# which campaigns it is measurably competent or deficient on. A
# descriptive label below is a post-hoc reading of formed state,
# never an input to the node. Until evidence forms, the honest
# state is "blank — no identity formed yet".
SIGNAL_FAMILIES = ("auth anomaly", "traffic spike",
                   "file entropy", "lateral movement")


def formed_identity(net, competence=None):
    if net.get('functional_role'):
        role = net['functional_role']
        return dict(state='evidence-backed', description=role['description'],
                    basis=role['status'], evidence=role.get('evidence', []),
                    focus=None, best_campaign=None, worst_campaign=None)
    """Describe what a blank node has BECOME, from measurements
    only. Returns {state, focus, best_campaign, worst_campaign,
    evidence}. state is 'blank' until mask focus or campaign
    competence actually differentiates — no evidence, no identity."""
    gains = net.get("gains") or []
    focus_spread = (max(gains) - min(gains)) if len(gains) >= 2 else 0.0
    focus = None
    if len(gains) >= 2 and focus_spread > 0.05:
        signals = [k for k, g in enumerate(gains)
                   if g >= min(gains) + .5 * focus_spread]
        def label(k):
            return SIGNAL_FAMILIES[k] if k < len(SIGNAL_FAMILIES) else "signal %d" % k
        focus = {"family": "attention: " + ", ".join(label(k) for k in signals),
                 "signals": signals,
                 "dominant_signal": label(max(range(len(gains)), key=lambda k: gains[k])),
                 "gains": [round(g, 3) for g in gains],
                 "spread": round(focus_spread, 3)}
    per = {r: v for r, v in ((competence or {}).get(net.get("id"))
                             or {}).items() if v is not None}
    best = min(per, key=per.get) if per else None
    worst = max(per, key=per.get) if per else None
    formed = focus is not None or (best is not None and worst is not None
                                   and per[worst] - per[best] > 1e-6)
    return {"state": "formed" if formed else "blank",
            "focus": focus, "best_campaign": best,
            "worst_campaign": worst,
            "description": (
                "%s; strongest on %s, weakest on %s"
                % (focus["family"], best, worst) if focus and best
                else "competence-differentiated on %s (best) vs %s"
                     % (best, worst) if formed
                else "blank — no identity formed yet")}


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def detection_score(avg_mse):
    """Measured probe error -> 0..1 detection clarity. None (no
    measurement yet) stays None: unknown, never flattered."""
    if avg_mse is None or not isinstance(avg_mse, (int, float)) \
            or not math.isfinite(avg_mse):
        return None
    return _clamp(1.0 / (1.0 + max(0.0, avg_mse)))


def soc_block(snap):
    """Build the SOC picture from one observatory snapshot.
    Returns None outside the cyber environment."""
    if not snap or snap.get("env") != "cyber":
        return None
    regime = snap.get("regime") or "baseline"
    intel = snap.get("scenario_intel") or INTEL.get(regime, INTEL["baseline"])
    metrics = snap.get("metrics") or {}
    det = detection_score(metrics.get("avg_mse"))
    severity = intel["severity"]  # 1..5 scenario pressure
    # Threat level: campaign severity discounted by measured clarity.
    pressure = severity * (1.0 - 0.6 * (det or 0.0))
    level = THREAT_LEVELS[min(4, max(0, int(round(pressure)) - 1))] \
        if det is not None else "unknown"
    # Scenario incident arithmetic (labelled estimates, per cycle):
    # more pressure + worse detection -> more incidents slip through.
    est_incidents = round(severity * 4 * (1.2 - (det or 0.0)), 1)
    contained = round(est_incidents * _clamp(det or 0.0), 1)
    compromised = round(max(0.0, est_incidents - contained), 1)
    edges = snap.get("edges") or []
    out_targets = {}
    for e in edges:
        if e.get("state") == "active":
            out_targets.setdefault(e.get("source"), []).append(
                e.get("target"))
    competence = (snap.get("science") or {}).get("competence") or {}
    sensors = []
    for n in snap.get("nets") or []:
        d = detection_score(n.get("mse"))
        ident = formed_identity(n, competence)
        # Intent = actions selected now in pursuit of the purpose.
        # A blank node's intent is exploration/learning, not a role.
        intent = []
        if n.get("status") == "learning":
            intent.append("train on %s campaign" % regime)
        if n.get("out_msgs"):
            intent.append("send intel to neighbours")
        for tgt in out_targets.get(n.get("id"), []):
            intent.append("request corroboration from %s" % tgt)
        if d is not None and d < 0.6:
            intent.append("investigate own detection deficiency")
        if not intent:
            intent.append("hold posture (purpose currently met)")
        sensors.append({
            "id": n.get("id"),
            # No predefined role/goal: formed identity is observed.
            "formed_identity": ident,
            # Objective = what the node is working toward (doc 72):
            # known for blank nodes too; identity is reported apart.
            "goal": ((n.get("operational") or {}).get("objective")
                     or "detect the %s campaign" % regime),
            "contribution": (n.get("operational") or {}).get(
                "contribution"),
            "intent": intent,
            "detection": d, "mse": n.get("mse"),
            "status": n.get("status"), "idle_cycles": n.get("idle_cycles"),
            "intel_in": n.get("in_msgs"), "intel_out": n.get("out_msgs"),
            "spend_share": n.get("flops_share")})
    diag = (snap.get("telemetry") or {}).get("diagnostics") or []
    tasks = snap.get("tasks") or {}
    t_stats = tasks.get("tasks") or {}
    t_attempts = sum((v.get("attempts") or 0) for v in t_stats.values())
    t_successes = sum((v.get("successes") or 0) for v in t_stats.values())
    t_recent = tasks.get("recent") or []
    t_blocked = sum(1 for r in t_recent if r.get("blocked"))
    estate = {
        "assets": [
            {"id": "idp-auth", "service": "identity provider",
             "signal": "x0 auth anomaly",
             "exposed_by": ("phishing", "insider"),
             "connector": "business"},
            {"id": "edge-gw", "service": "perimeter gateway",
             "signal": "x1 traffic spike",
             "exposed_by": ("ddos", "supply-chain"),
             "connector": "hardware"},
            {"id": "host-fs", "service": "endpoint storage",
             "signal": "x2 file entropy",
             "exposed_by": ("ransomware",),
             "connector": "hardware"},
            {"id": "east-west", "service": "internal fabric",
             "signal": "x3 lateral movement",
             "exposed_by": ("insider", "supply-chain"),
             "connector": "hardware"},
        ],
        "ground_truth_note": (
            "Simulator generates campaign severity (%d/5) and risk target "
            "internally; cells observe only 4D telemetry features and "
            "held-probe outcomes, never simulator labels during inference."
            % severity),
        "blind_spots": [
            c for c in snap.get("schedule", INTEL)
            if all(((competence.get(n.get("id")) or {}).get(c) is None)
                   for n in (snap.get("nets") or []))
        ],
    }
    if snap.get("procedural"):
        estate["assets"] = [
            {"id": "channel-%d" % i, "service": label,
             "signal": "x%d" % i, "exposed_by": (), "connector": "simulated"}
            for i, label in enumerate(SIGNAL_FAMILIES)]
        estate["ground_truth_note"] = (
            "Procedural nonlinear telemetry simulator; anonymous context handles "
            "are supplied task boundaries, not discovered threat concepts. "
            "Latent projections and mixtures are not learner inputs.")
    return {
        "purpose": "protect the simulated estate (organisational goal)",
        "terminology": "purpose = why the SOC exists; objective = "
                       "what a sensor is working toward; actions = "
                       "what it does now; contribution = measured "
                       "value (doc 72)",
        "scenario": (("procedural contexts; " if snap.get("procedural") else "")
                     + "simulated estate - demo translation of measured "
                     "probe error; not a real-world detection claim"),
        "regime": regime, "tactic": intel["tactic"],
        "playbook": intel["playbook"], "severity": severity,
        "threat_level": level,
        "detection_score": det,
        "detection_error_mse": metrics.get("avg_mse"),
        "best_sensor_mse": metrics.get("best_mse"),
        "est_incidents_per_cycle": est_incidents,
        "est_contained": contained,
        "est_compromised": compromised,
        "false_positive_pressure": (
            round(_clamp(1.0 - (det or 0.0)) * severity, 2)
            if det is not None else None),
        "intel_deliveries": metrics.get("deliveries"),
        "corroboration_links": metrics.get("active_edges"),
        "estate": estate,
        "task_economics": {
            "attempts": t_attempts,
            "successes": t_successes,
            "success_rate": (round(t_successes / t_attempts, 3)
                             if t_attempts else None),
            "recent_blocked": t_blocked,
            "capabilities_earned": list(tasks.get("capabilities_earned") or []),
        },
        "sensors": sensors,
        "soc_faults": [{"code": d.get("code"),
                        "severity": d.get("severity"),
                        "message": d.get("message")} for d in diag],
        "budget": {"reserves": (snap.get("resources") or {}).get("reserves"),
                   "audit_balanced": ((snap.get("resources") or {})
                                      .get("audit") or {}).get("balanced")},
        "response_actions": [
            intel["playbook"],
            "corroborate via %d active intel link(s)"
            % (metrics.get("active_edges") or 0),
            ("retrain stale sensors (starving/idle)"
             if any((s["idle_cycles"] or 0) >= 12 for s in sensors)
             else "sensors current; hold posture"),
        ],
    }
