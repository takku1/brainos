"""Communication Rev2 gate G4: matched shared-evidence economics fixture.

Two cells, two overlapping activities: each must estimate a hidden rate
theta of a shared evidence source S. One sample of S costs QUERY flops;
each cell also has one private observation (PRIVATE flops). Three arms
on the same kernel ledger (Runtime budget, governed charges):

  independent   each cell queries S itself (no exchange)
  shared-cache  A queries S and writes an ordinary cache record; B reads
                it. The spec's required conventional comparator.
  exchange      B requests evidence from A over brainos.ecology.exchange;
                A answers with its samples, citing its observations.
  exchange+aoi  as exchange, but B rejects evidence whose age of
                information exceeds MAX_AGE and queries S itself.
  exchange+verify  as exchange, but stale evidence is checked with PROBE
                fresh samples; kept only if within TOL of the probe.

Two scenarios: "stable" (theta fixed) and "drift" (theta moves by DRIFT
between A's queries and B's need). Drift is the negative control: reuse
is stale there and fresh querying should win on quality.

Reported per arm: authoritative charged flops by category (from the
journal), source queries, absolute estimate error per cell, and the
distinct evidence behind B's estimate. Paired differences against
`independent` over engineering seeds with a normal-approximation 95%
interval. No forced positive result: the comparator may win.

Run:  py demo/communication_slice.py [--seeds 40] [--out results/...]
"""
import argparse
import json
import math
import random
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from brainos.app.runtime import Runtime  # noqa: E402
from brainos.ecology.exchange import Exchange  # noqa: E402
from brainos.kernel.contracts import encode  # noqa: E402
from brainos.kernel.governance import governed  # noqa: E402

QUERY = 200          # flops per source sample
PRIVATE = 50         # flops per private observation
SAMPLES = 20         # source samples each estimate needs
DRIFT = 0.25         # theta shift in the drift scenario
ARMS = ("independent", "shared-cache", "exchange", "exchange+aoi",
        "exchange+verify")
GAP = 100.0          # time between A's observations and B's need
MAX_AGE = 50.0       # evidence older than this is not trusted as-is
PROBE = 6            # fresh samples spent checking reused evidence
TOL = 0.2            # |probe mean - reused mean| above this rejects reuse
SCENARIOS = ("stable", "drift")
CAP = 10 ** 8


class Tick:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 0.001
        return self.t

    def advance(self, dt):
        self.t += dt


def _charge(rt, operation, cost, what):
    governed(rt.store, rt.budgets, rt.authority, rt.principal, rt.budget_id,
             kind="effect", target="fixture", operation=operation, cap=cost,
             do=lambda: None, journal=("fixture-spent", {"what": what}))


def _sample(rt, rng, theta):
    _charge(rt, "source-query", QUERY, "source")
    return 1 if rng.random() < theta else 0


def _private(rt, rng, theta):
    _charge(rt, "private-observe", PRIVATE, "private")
    return 1 if rng.random() < theta else 0


def _spent_by(rt):
    out = {}
    for _, b in rt.store.db.execute("SELECT seq, body FROM events"):
        d = json.loads(b)
        if d.get("kind") == "fixture-spent":
            out[d["what"]] = out.get(d["what"], 0) + d.get("flops", 0)
        elif d.get("kind") == "comm-sent":
            out["messages"] = out.get("messages", 0) + d.get("flops", 0)
    return out


def run_one(arm, scenario, seed, workdir):
    rng = random.Random(seed * 7919 + SCENARIOS.index(scenario))
    theta_a = rng.uniform(0.2, 0.8)
    theta_b = (min(0.95, max(0.05, theta_a + DRIFT * rng.choice((-1, 1))))
               if scenario == "drift" else theta_a)
    clock = Tick()
    rt = Runtime(workdir / ("%s-%s-%d.db" % (arm, scenario, seed)),
                 clock=clock, capacity={"flops": CAP})
    try:
        x = Exchange(rt, queue_limit=4)
        a, b = x.join("A"), x.join("B")
        # A always gathers its own evidence first (activity 1).
        a_obs = []
        for _ in range(SAMPLES):
            v = _sample(rt, rng, theta_a)
            a_obs.append((a.observe("S", v), v))
        a_priv = _private(rt, rng, theta_a)
        a_est = (sum(v for _, v in a_obs) + a_priv) / (SAMPLES + 1)
        # Activity 2 (B) overlaps: same question, GAP later in time.
        clock.advance(GAP)
        b_priv = _private(rt, rng, theta_b)
        support = None
        decision = None
        if arm == "independent":
            vals = [_sample(rt, rng, theta_b) for _ in range(SAMPLES)]
            b_est = (sum(vals) + b_priv) / (SAMPLES + 1)
            support = {"observations": SAMPLES + 1, "sources": 2}
        elif arm == "shared-cache":
            record = {"samples": [v for _, v in a_obs]}
            size = len(encode(record))
            _charge(rt, "cache-write", x.base_cost + x.byte_cost * size,
                    "cache")
            with rt.store.transaction():
                rt.store.put("fixture-cache", "S", record)
            _charge(rt, "cache-read", x.base_cost + x.byte_cost * size,
                    "cache")
            vals = rt.store.get("fixture-cache", "S")["samples"]
            b_est = (sum(vals) + b_priv) / (len(vals) + 1)
            support = None          # an ordinary cache carries no lineage
        else:
            rq = b.request("A", "intentional", {"need": "S-samples"})
            a.receive()
            rs = a.respond(rq, "epistemic", {"samples": [v for _, v in a_obs]},
                           sources=[o for o, _ in a_obs])
            got = [m for m in b.receive() if m["id"] == rs][0]
            vals = got["payload"]["samples"]
            age = x.evidence_age([rs])
            s = x.independent_support([rs])
            support = {"observations": s["observations"] + 1,
                       "sources": s["sources"] + 1}
            decision = "reuse"
            if arm == "exchange+aoi" and age > MAX_AGE:
                vals = [_sample(rt, rng, theta_b) for _ in range(SAMPLES)]
                decision = "requery"
                support = {"observations": SAMPLES + 1, "sources": 2}
            elif arm == "exchange+verify" and age > MAX_AGE:
                probe = [_sample(rt, rng, theta_b) for _ in range(PROBE)]
                gap = abs(sum(probe) / PROBE - sum(vals) / len(vals))
                if gap > TOL:
                    vals = probe + [_sample(rt, rng, theta_b)
                                    for _ in range(SAMPLES - PROBE)]
                    decision = "requery"
                    support = {"observations": SAMPLES + 1, "sources": 2}
                else:
                    vals = vals + probe
                    decision = "verified"
                    support = {"observations": support["observations"]
                               + PROBE, "sources": support["sources"]}
            b_est = (sum(vals) + b_priv) / (len(vals) + 1)
        audit = rt.budgets.audit(rt.budget_id)["balanced"]
        spent = rt.store.get("budget", rt.budget_id)["spent"]["flops"]
        by = _spent_by(rt)
        assert sum(by.values()) == spent, (by, spent)   # complete overhead
        return {"arm": arm, "scenario": scenario, "seed": seed,
                "theta_a": theta_a, "theta_b": theta_b,
                "err_a": abs(a_est - theta_a), "err_b": abs(b_est - theta_b),
                "spent": spent, "by": by,
                "queries": by.get("source", 0) // QUERY,
                "support_b": support, "decision": decision,
                "audit_balanced": audit}
    finally:
        rt.close()


def _ci(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in xs) / (n - 1)) if n > 1 else 0.0
    h = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
    return {"mean": m, "lo": m - h, "hi": m + h, "n": n}


def summarize(rows):
    out = {}
    for sc in SCENARIOS:
        base = {r["seed"]: r for r in rows
                if r["scenario"] == sc and r["arm"] == "independent"}
        out[sc] = {}
        for arm in ARMS:
            rs = [r for r in rows if r["scenario"] == sc and r["arm"] == arm]
            entry = {
                "spent": _ci([r["spent"] for r in rs]),
                "err_b": _ci([r["err_b"] for r in rs]),
                "queries": _ci([r["queries"] for r in rs]),
                "message_flops": _ci([r["by"].get("messages", 0)
                                      for r in rs]),
                "cache_flops": _ci([r["by"].get("cache", 0) for r in rs]),
                "audit_balanced": all(r["audit_balanced"] for r in rs),
            }
            if arm != "independent":
                entry["paired_vs_independent"] = {
                    "flops_saved": _ci([base[r["seed"]]["spent"] - r["spent"]
                                        for r in rs]),
                    "err_b_increase": _ci([r["err_b"] - base[r["seed"]]["err_b"]
                                           for r in rs]),
                }
            if arm == "exchange":
                entry["support_b"] = rs[0]["support_b"]
            if arm.startswith("exchange+"):
                entry["requery_rate"] = sum(
                    r["decision"] == "requery" for r in rs) / len(rs)
            out[sc][arm] = entry
        ex = {r["seed"]: r for r in rows
              if r["scenario"] == sc and r["arm"] == "exchange"}
        out[sc]["exchange_minus_cache_flops"] = _ci(
            [ex[r["seed"]]["spent"] - r["spent"] for r in rows
             if r["scenario"] == sc and r["arm"] == "shared-cache"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--first-seed", type=int, default=100)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    work = Path(tempfile.mkdtemp(prefix="comm-slice-"))
    try:
        rows = [run_one(arm, sc, s, work)
                for s in range(args.first_seed, args.first_seed + args.seeds)
                for sc in SCENARIOS for arm in ARMS]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    result = {"config": {"QUERY": QUERY, "PRIVATE": PRIVATE,
                         "SAMPLES": SAMPLES, "DRIFT": DRIFT, "GAP": GAP,
                         "MAX_AGE": MAX_AGE, "PROBE": PROBE, "TOL": TOL,
                         "seeds": [args.first_seed,
                                   args.first_seed + args.seeds - 1],
                         "seed_class": "engineering (not QUAL)"},
              "summary": summarize(rows), "rows": rows}
    text = json.dumps(result, indent=1, sort_keys=True)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    for sc in SCENARIOS:
        s = result["summary"][sc]
        print("== %s" % sc)
        for arm in ARMS:
            e = s[arm]
            line = "  %-15s spent %8.0f  queries %4.1f  err_b %.3f" % (
                arm, e["spent"]["mean"], e["queries"]["mean"],
                e["err_b"]["mean"])
            p = e.get("paired_vs_independent")
            if p:
                line += ("  saved %.0f [%.0f,%.0f]  d_err %+.3f [%+.3f,%+.3f]"
                         % (p["flops_saved"]["mean"], p["flops_saved"]["lo"],
                            p["flops_saved"]["hi"], p["err_b_increase"]["mean"],
                            p["err_b_increase"]["lo"],
                            p["err_b_increase"]["hi"]))
            if "requery_rate" in e:
                line += "  requery %.2f" % e["requery_rate"]
            print(line)
        d = s["exchange_minus_cache_flops"]
        print("  exchange - cache flops: %.0f [%.0f, %.0f]"
              % (d["mean"], d["lo"], d["hi"]))
    return result


if __name__ == "__main__":
    main()
