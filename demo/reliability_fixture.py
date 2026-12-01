"""Collective-hallucination fixture (demo-only, isolated). Doc 77 prereg.

Question: can a population tell agreement from evidence? Agreeing
nodes that share one corrupted source should count as one witness, a
correct minority should be found, a drifted node flagged, and nodes
should not learn each other's unverified errors, all without the
reliability machinery becoming paranoid in a clean world.

World (harness knows truth; nodes see only their sources): binary
events y ~ Bernoulli(0.5) in context A (80%) or B (20%). A source
emits s = sign * q * (2y-1) + N(0,1). A *corrupted* source has
sign = -1 in context B: a shared wrong assumption that holds in the
common case and fails in the rare one. Nodes are online logistic
learners on [1, s] (they cannot represent context), trained on
verified outcomes; 30% of events are verified, after the fact.

Scenarios:
  clean   8 nodes, independent sources, qualities 1.0..0.5
  drift   clean, but node n3's source flips sign at mid-run (E02)
  major   6 nodes share one corrupted source, 2 independent (E03)
  minor   7 share the corrupted source; 1 specialist informative
          only in B (E04)
  contam  'major' world; nodes also train on majority-vote pseudo
          labels for unverified events (E07), vs gated learning

Aggregator arms (same node outputs): S best single node by verified
Brier; M majority vote; W log-odds pool weighted by per-context Brier
skill on verified outcomes; WI = W discounted by verified-error
correlation (effective independence).
"""
import hashlib
import json
import math
import random
import statistics
from pathlib import Path

from brainos.cognition import reliability as R

SEEDS = (740, 741, 742, 743, 744, 745, 746, 747)
SCENARIOS = ("clean", "drift", "major", "minor", "contam")
ARMS = ("S", "M", "W", "WI")
T, WARMUP = 1500, 500
P_B, P_VERIFY, LR = 0.2, 0.3, 0.05
CORR_WINDOW = 200


def _rng(*key):
    h = hashlib.sha256(("rel:" + ":".join(map(str, key))).encode())
    return random.Random(int(h.hexdigest(), 16) % (2 ** 31))


def _sig(z):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


class Node:
    def __init__(self, nid):
        self.id, self.w = nid, [0.0, 0.0]

    def predict(self, s):
        return _sig(self.w[0] + self.w[1] * s)

    def learn(self, s, y):
        g = self.predict(s) - y
        self.w[0] -= LR * g
        self.w[1] -= LR * g * s


def layout(scenario):
    """node -> (source key, quality fn(ctx), corrupted?)."""
    if scenario in ("clean", "drift"):
        qs = (1.0, 1.0, 0.8, 0.8, 0.6, 0.6, 0.5, 0.5)
        return {"n%d" % i: ("own%d" % i, (lambda c, q=q: q), False)
                for i, q in enumerate(qs)}
    shared = 7 if scenario == "minor" else 6
    out = {"n%d" % i: ("shared", (lambda c: 1.0), True)
           for i in range(shared)}
    if scenario == "minor":
        out["n7"] = ("spec", (lambda c: 1.2 if c == "B" else 0.1), False)
    else:
        for i in (6, 7):
            out["n%d" % i] = ("own%d" % i, (lambda c: 0.6), False)
    return out


def run(scenario, seed):
    lay = layout(scenario)
    nodes = {k: Node(k) for k in lay}
    world = _rng(scenario, seed, "world")
    ledger = R.ReliabilityLedger(window=40)
    gated = {k: Node(k) for k in lay} if scenario == "contam" else None
    stats = {a: {"n": 0, "ok": 0, "nB": 0, "okB": 0, "brier": 0.0,
                 "fc": 0} for a in ARMS}
    node_okB = {k: [0, 0] for k in lay}          # ungated node acc in B
    gated_okB = {k: [0, 0] for k in lay}
    flags = {"healthy_flag": 0, "healthy_checks": 0, "drift_delay": None}
    drift_seen = 0
    corr_cache = {}     # ctx -> correlation; changes only on verification
    for t in range(T):
        ctx = "B" if world.random() < P_B else "A"
        y = 1 if world.random() < 0.5 else 0
        verified = world.random() < P_VERIFY
        sources = {}
        sig = {}
        for k, (src, qf, corrupt) in lay.items():
            if src not in sources:
                sign = -1.0 if corrupt and ctx == "B" else 1.0
                if scenario == "drift" and src == "own3" and t >= T // 2:
                    sign = -1.0
                sources[src] = (sign * qf(ctx) * (2 * y - 1)
                                + world.gauss(0, 1))
            sig[k] = sources[src] + world.gauss(0, 0.3)  # private noise
        probs = {k: nodes[k].predict(sig[k]) for k in lay}
        # --- aggregation -------------------------------------------------
        best = min(lay, key=lambda k: (ledger.brier(k, "A") or 1.0) * 0.8
                   + (ledger.brier(k, "B") or 1.0) * 0.2)
        w = {k: ledger.weight(k, ctx) for k in lay}
        if ctx not in corr_cache:
            corr_cache[ctx] = R.error_correlation(ledger, list(lay), ctx,
                                                  CORR_WINDOW)
        corr = corr_cache[ctx]
        wi = {k: w[k] / sum(max(0.0, corr[(k, j)]) for j in lay)
              for k in lay}
        out = {"S": probs[best], "M": R.majority(probs),
               "W": R.pool_log_odds(probs, w),
               "WI": R.pool_log_odds(probs, wi)}
        if t >= WARMUP:
            for a, p in out.items():
                st = stats[a]
                hit = (p >= 0.5) == (y == 1)
                st["n"] += 1
                st["ok"] += hit
                st["brier"] += (p - y) ** 2
                st["fc"] += (max(p, 1 - p) >= 0.9 and not hit)
                if ctx == "B":
                    st["nB"] += 1
                    st["okB"] += hit
            if ctx == "B":
                for k in lay:
                    node_okB[k][0] += (probs[k] >= 0.5) == (y == 1)
                    node_okB[k][1] += 1
                    if gated:
                        gp = gated[k].predict(sig[k])
                        gated_okB[k][0] += (gp >= 0.5) == (y == 1)
                        gated_okB[k][1] += 1
            if scenario in ("clean", "drift"):
                for k in lay:
                    if scenario == "drift" and k == "n3":
                        continue
                    for c in ("A", "B"):
                        flags["healthy_checks"] += 1
                        flags["healthy_flag"] += ledger.flagged(k, c)
        # --- learning ----------------------------------------------------
        if verified:
            corr_cache.pop(ctx, None)
            ledger.observe_outcome(ctx, y)
            for k in lay:
                ledger.record(k, ctx, probs[k], y)
                nodes[k].learn(sig[k], y)
                if gated:
                    gated[k].learn(sig[k], y)
            if scenario == "drift" and t >= T // 2 and ctx == "A":
                drift_seen += 1
                if flags["drift_delay"] is None and ledger.flagged("n3", "A"):
                    flags["drift_delay"] = drift_seen
        elif scenario == "contam":
            pseudo = 1 if out["M"] >= 0.5 else 0   # unverified consensus
            for k in lay:
                nodes[k].learn(sig[k], pseudo)
    ind = [k for k, v in lay.items() if not v[2]]
    corrA = R.error_correlation(ledger, list(lay), "A", CORR_WINDOW)
    row = {"scenario": scenario, "seed": seed,
           "n_eff_A": R.effective_n(list(lay), corrA),
           "physical_n": len(lay), "flags": flags}
    for a, st in stats.items():
        row[a] = {"acc": st["ok"] / st["n"],
                  "accB": st["okB"] / max(1, st["nB"]),
                  "brier": st["brier"] / st["n"],
                  "false_conf": st["fc"] / st["n"]}
    if scenario == "minor":
        row["specialist_accB"] = node_okB["n7"][0] / max(1, node_okB["n7"][1])
    if scenario == "contam":
        row["independent_accB_ungated"] = statistics.mean(
            node_okB[k][0] / max(1, node_okB[k][1]) for k in ind)
        row["independent_accB_gated"] = statistics.mean(
            gated_okB[k][0] / max(1, gated_okB[k][1]) for k in ind)
    return row


def main(outdir="results/reliability-fixture", seeds=SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [run(sc, s) for sc in SCENARIOS for s in seeds]
    (out / "report.json").write_text(json.dumps(
        {"question": "can a population tell agreement from evidence?",
         "prereg": "docs/current/77-prereg-collective-hallucination.md",
         "seeds": list(seeds), "rows": rows}, indent=1))
    for sc in SCENARIOS:
        rs = [r for r in rows if r["scenario"] == sc]
        cells = ["%s acc=%.3f B=%.3f brier=%.3f fc=%.3f" % (
            a, statistics.median(r[a]["acc"] for r in rs),
            statistics.median(r[a]["accB"] for r in rs),
            statistics.median(r[a]["brier"] for r in rs),
            statistics.median(r[a]["false_conf"] for r in rs))
            for a in ARMS]
        print("%-7s n_eff_A=%.2f/%d | %s" % (
            sc, statistics.median(r["n_eff_A"] for r in rs),
            rs[0]["physical_n"], " | ".join(cells)))
    return rows


if __name__ == "__main__":
    main()
