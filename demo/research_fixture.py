"""Demand-driven epistemic development: cyber fixture (demo-only).

Scenario: a SOC of analyst cells rotates across attack techniques.
Each cell sees only a handful of CONFIRMED incidents per cycle (its
own sparse labels). Research = sandbox detonation of a technique:
real acquisition of labeled telemetry, priced per sample, which no
analyst can cheaply do itself. Mid-run, ransomware MUTATES (its
signal mix changes), so retained intel silently goes stale.

Core mechanism: brainos.cognition.epistemic (KnowledgeBase +
ResearchService). Everything cyber lives here.

Arms:
  N   no research (own labels only)
  R0  research every question, no retained knowledge, no gating
  K   knowledge substrate + change detection, no VOI gate, fixed
      full intensity
  E   full: substrate + VOI gate + learning-progress intensity +
      change detection
  E0  full minus change detection (stale knowledge persists)
All service arms share one research-population policy: add a
researcher on a sustained 'divide' diagnosis, retire on 'reduce'.

Pre-registered predictions (written before running):
  P1 every research arm beats N on detection error;
  P2 K and E match R0's error at far lower research spend
     (retrieval replaces repeated investigation);
  P3 E spends less than K at comparable error (VOI declines
     low-value questions; intensity falls as the substrate matures);
  P4 E's intensity declines through the stable phase and rises
     after the mutation, without any schedule;
  P5 after the mutation E recovers ransomware error and E0 does not.
"""
import json
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brainos.cognition.epistemic import (KnowledgeBase,  # noqa: E402
                                         ResearchService)
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.seasons import g1, g2, interact  # noqa: E402
from brainos.kernel.authority import Authority  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402
from cyber_env import REGIMES, _eff_seed  # noqa: E402

import random  # noqa: E402

SEEDS = (700, 701, 702)
TECHS = ("phishing", "ddos", "ransomware", "insider", "supply-chain")
MUTANT = {"ransomware": (1.0, 0.2, -1.0, 1.0)}  # v2: identity-led
MUTATE_AT = 24
CYCLES = 36
N_CELLS = 8
PHASE = 4               # cells rotate technique every PHASE cycles
OWN = 8                 # confirmed incidents per cell per cycle
INTEL = 120             # sandbox samples per investigation
COST_PER_SAMPLE = 10
HIDDEN = 8
EPOCHS = 3
STUDY = 12             # epochs a cell spends studying delivered intel
LR = 0.05
W = 2000                # flops per unit MSE per cycle (conversion)
HORIZON = 4             # cycles a cell expects to keep this technique
TARGET = 0.03
ARMS = ("N", "R0", "K", "E", "E0")
MAX_RESEARCHERS = 4


def _params(tech, cycle):
    if tech in MUTANT and cycle >= MUTATE_AT:
        return MUTANT[tech]
    return REGIMES[tech]


def _truth(tech, cycle, n, *key):
    a, b, lo, hi = _params(tech, cycle)
    rng = random.Random(_eff_seed("research", tech, *key))
    out = []
    for _ in range(n):
        x = [rng.uniform(lo, hi) for _ in range(4)]
        y = a * g1(x[0], x[1]) + b * g2(x[2], x[3]) + interact(*x)
        out.append((x, y + rng.gauss(0.0, 0.05)))
    return out


def _tech(cell, cycle):
    return TECHS[(cell + cycle // PHASE) % len(TECHS)]


class _NoRetention(KnowledgeBase):
    """R0: results are delivered but never answer a later question."""

    def lookup(self, key):
        return None


def _mse(net, data):
    return net.evaluate(data)["mse"]


def run(arm, seed, workdir=None):
    tmp = Path(workdir or tempfile.mkdtemp(prefix="research-"))
    store = Store(tmp / "kernel.db")
    try:
        return _run(arm, seed, store)
    finally:
        store.close()


def _run(arm, seed, store):
    budgets = Budgets(store)
    auth = Authority(store)
    bid = budgets.create("soc", {"flops": 10 ** 9})
    clock = {"cycle": 0}

    def investigate(key, domain):
        # Real acquisition: detonate the technique as it exists NOW.
        data = _truth(domain, clock["cycle"], INTEL, seed, "intel",
                      clock["cycle"], key)
        return data, INTEL * COST_PER_SAMPLE

    svc = None
    if arm != "N":
        kb = (_NoRetention if arm == "R0" else KnowledgeBase)(store)
        svc = ResearchService(
            store, budgets, auth, "soc", bid, kb, investigate,
            capacity=1, cost_cap=INTEL * COST_PER_SAMPLE,
            retrieval_cost=5,
            voi_gate=arm in ("E", "E0"), regulate=arm in ("E", "E0"),
            detect_change=arm != "E0")
    cells = [TinyNet("a%d" % i, 4, HIDDEN, seed * 100 + i)
             for i in range(N_CELLS)]
    held = {}           # cell -> (tech, epoch) of knowledge in use
    pending = {}        # cell -> (key, expected_gain, err_before)
    log = []
    for cyc in range(CYCLES):
        clock["cycle"] = cyc
        own = {i: _truth(_tech(i, cyc), cyc, OWN, seed, "own", i, cyc)
               for i in range(N_CELLS)}
        errs = {i: _mse(cells[i], own[i]) for i in range(N_CELLS)}
        payloads = {}
        if svc is not None:
            for i in range(N_CELLS):
                t = _tech(i, cyc)
                if held.get(i, (t,))[0] != t:
                    held.pop(i)         # rotated: old intel not in use
                if i in pending:            # realized value of last intel
                    key, exp, before = pending.pop(i)
                    if key == t:
                        svc.feedback(t, key, exp,
                                     W * (before - errs[i]) * HORIZON)
                cur = held.get(i)
                if cur == (t, svc.kb.epoch(t)):
                    # Only knowledge users judge the knowledge.
                    svc.observe_outcome(t, errs[i], cyc)
                    cur = held.get(i)
                if cur == (t, svc.kb.epoch(t)) and errs[i] < 0.2:
                    continue
                gain = W * max(0.0, errs[i] - TARGET) * HORIZON
                tk = svc.request("a%d" % i, t, t, gain, cyc)
                if tk["status"] == "answered":
                    payloads[i] = tk["payload"]
                    held[i] = (t, tk["epoch"])
                    pending[i] = (t, gain, errs[i])
            out = svc.step(cyc)
            for who, key, payload in out["delivered"]:
                i = int(who[1:])
                if _tech(i, cyc) == key:
                    payloads[i] = payload
                    held[i] = (key, svc.kb.epoch(key))
                    pending[i] = (key, W * max(0.0, errs[i] - TARGET)
                                  * HORIZON, errs[i])
            rec = svc.pressure()["recommendation"]
            if rec == "divide" and len(svc.researchers) < MAX_RESEARCHERS:
                svc.add_researcher("r%d" % len(svc.researchers), 500, cyc)
            elif rec == "reduce":
                svc.remove_researcher(svc.researchers[-1], 100, cyc)
        for i in range(N_CELLS):
            if i in payloads:   # studying intel is real (charged) compute
                cells[i].train(own[i] + payloads[i], STUDY, LR)
            else:
                cells[i].train(own[i], EPOCHS, LR)
        probe = {i: _mse(cells[i], _truth(_tech(i, cyc), cyc, 60, seed,
                                          "probe", _tech(i, cyc), cyc))
                 for i in range(N_CELLS)}
        row = {"cycle": cyc, "mean_mse": statistics.mean(probe.values()),
               "ransomware_mse": [probe[i] for i in range(N_CELLS)
                                  if _tech(i, cyc) == "ransomware"]}
        if svc is not None:
            row.update(svc.history[-1])
        log.append(row)
    spent = store.get("budget", bid)["spent"]["flops"]
    phases = {
        "early": statistics.mean(r["mean_mse"] for r in log[:12]),
        "stable": statistics.mean(r["mean_mse"] for r in log[12:MUTATE_AT]),
        "post": statistics.mean(r["mean_mse"] for r in log[MUTATE_AT:]),
        "ransom_post": statistics.mean(
            m for r in log[MUTATE_AT + 4:] for m in r["ransomware_mse"])}
    res = {"arm": arm, "seed": seed, "phases": phases,
           "overall": statistics.mean(r["mean_mse"] for r in log),
           "research_flops": spent,
           "train_flops": sum(c.flops for c in cells), "log": log}
    if svc is not None:
        res.update({"hits": svc.hits, "misses": svc.misses,
                    "declined": svc.declined, "completed": svc.completed,
                    "invalidations": svc.invalidations,
                    "researchers_final": len(svc.researchers),
                    "max_researchers": max(r["researchers"] for r in log)})
    return res


def main(outdir="results/research-fixture", seeds=SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [run(arm, s) for s in seeds for arm in ARMS]
    (out / "report.json").write_text(json.dumps(
        {"question": "does demand-driven research with a knowledge "
                     "substrate serve the organism economically?",
         "rows": rows}, indent=1, default=str))
    print("%-3s %7s %7s %7s %7s %9s %9s %5s %5s" % (
        "arm", "early", "stable", "post", "R-post", "research", "hits",
        "decl", "maxR"))
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        m = lambda k: statistics.mean(r["phases"][k] for r in rs)  # noqa
        print("%-3s %7.3f %7.3f %7.3f %7.3f %8.0fk %9s %5s %5s" % (
            arm, m("early"), m("stable"), m("post"), m("ransom_post"),
            statistics.mean(r["research_flops"] for r in rs) / 1e3,
            "%d/%d" % (sum(r.get("hits", 0) for r in rs),
                       sum(r.get("hits", 0) + r.get("misses", 0)
                           for r in rs)),
            sum(r.get("declined", 0) for r in rs),
            max(r.get("max_researchers", 0) for r in rs)))
    for s in seeds:
        e = next(r for r in rows if r["arm"] == "E" and r["seed"] == s)
        print("E seed %d intensity: %s" % (s, " ".join(
            "%.2f" % r["intensity"] for r in e["log"])))
        print("E seed %d researchers: %s  invalidations: %s" % (
            s, "".join(str(r["researchers"]) for r in e["log"]),
            e["invalidations"]))
    return rows


if __name__ == "__main__":
    main()
