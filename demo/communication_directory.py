"""Communication Rev2 gate G5 (first arm): learned "whom to ask".

Six cells, three topics. On each topic exactly one cell is an expert
(answer noise EXPERT_SD); every other cell is poor (POOR_SD). Experts are
hidden and ROTATE at the midpoint, so a directory that cannot revise
fails the second half. Each round a requester needs a value on a topic,
asks over brainos.ecology.exchange (every message charged), and the
truth is revealed afterwards: only then may the directory learn.

Arms (same transport, same costs per message):
  random     ask one other cell at random
  fixed      each cell always asks the same partner
  broadcast  ask every other cell, average the answers (5x messages)
  directory  ask the one cell brainos.cognition.directory proposes
  oracle     ask the true current expert (upper bound, not a policy)

Metrics per phase: mean absolute error and charged flops. Engineering
seeds; paired intervals against `random`. No forced positive result.

Run:  py demo/communication_directory.py [--seeds 20] [--out ...]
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
from brainos.cognition.directory import Directory  # noqa: E402
from brainos.ecology.exchange import Exchange  # noqa: E402

CELLS = ["c%d" % i for i in range(6)]
TOPICS = ["t0", "t1", "t2"]
ROUNDS = 120
EXPERT_SD = 0.03
POOR_SD = 0.30
ARMS = ("random", "fixed", "broadcast", "directory", "oracle")
DIRECTORY = {"explore": 0.1, "gamma": 0.9}   # frozen on engineering seeds 500-501 (doc 103)


class Tick:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 0.01
        return self.t


def experts_for(rng):
    first = rng.sample(CELLS, len(TOPICS))
    rest = [c for c in CELLS if c not in first]
    second = rng.sample(rest, len(TOPICS))       # all-new experts
    return dict(zip(TOPICS, first)), dict(zip(TOPICS, second))


def run_one(arm, seed, workdir):
    rng = random.Random(seed)
    phase1, phase2 = experts_for(rng)
    plan = [(rng.choice(CELLS), rng.choice(TOPICS), rng.random())
            for _ in range(ROUNDS)]
    noise = random.Random(seed * 31 + 7)          # same draws across arms
    pick = random.Random(seed * 17 + 3)
    partner = {c: CELLS[(i + 1) % len(CELLS)] for i, c in enumerate(CELLS)}
    rt = Runtime(workdir / ("%s-%d.db" % (arm, seed)), clock=Tick(),
                 capacity={"flops": 10 ** 9})
    try:
        x = Exchange(rt, queue_limit=8)
        ep = {c: x.join(c) for c in CELLS}
        d = Directory(seed=seed, **DIRECTORY)
        out = {"err": [[], []], "flops": [0, 0], "hit": [[], []]}
        for r, (req, topic, truth) in enumerate(plan):
            ph = 0 if r < ROUNDS // 2 else 1
            expert = (phase1 if ph == 0 else phase2)[topic]
            others = [c for c in CELLS if c != req]
            if arm == "random":
                asked = [pick.choice(others)]
            elif arm == "fixed":
                asked = [partner[req]]
            elif arm == "broadcast":
                asked = others
            elif arm == "directory":
                asked = [d.choose(topic, others)]
            else:
                asked = [expert] if expert != req else [pick.choice(others)]
            before = rt.store.get("budget", rt.budget_id)["spent"].get(
                "flops", 0)
            answers = []
            for who in asked:
                rq = ep[req].request(who, "intentional",
                                     {"topic": topic, "round": r})
                ep[who].receive()
                sd = EXPERT_SD if who == expert else POOR_SD
                val = truth + noise.gauss(0, sd)
                rs = ep[who].respond(rq, "epistemic",
                                     {"value": round(val, 6)})
                got = [m for m in ep[req].receive() if m["id"] == rs][0]
                answers.append((who, got["payload"]["value"]))
            est = sum(v for _, v in answers) / len(answers)
            # Truth revealed afterwards: the only teaching signal.
            for who, v in answers:
                d.record(topic, who, abs(v - truth))
            after = rt.store.get("budget", rt.budget_id)["spent"]["flops"]
            out["err"][ph].append(abs(est - truth))
            out["flops"][ph] += after - before
            out["hit"][ph].append(expert in asked)
        audit = rt.budgets.audit(rt.budget_id)["balanced"]
        return {"arm": arm, "seed": seed, "audit_balanced": audit,
                "err": [sum(e) / len(e) for e in out["err"]],
                "flops": out["flops"],
                "expert_asked": [sum(h) / len(h) for h in out["hit"]],
                "directory_final": {t: d.expert(t, CELLS) for t in TOPICS}
                if arm == "directory" else None,
                "true_final": phase2}
    finally:
        rt.close()


def _ci(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in xs) / (n - 1)) if n > 1 else 0.0
    h = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
    return {"mean": m, "lo": m - h, "hi": m + h, "n": n}


def summarize(rows):
    base = {r["seed"]: r for r in rows if r["arm"] == "random"}
    out = {}
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        if not rs:
            continue
        e = {"audit_balanced": all(r["audit_balanced"] for r in rs)}
        for ph, name in ((0, "phase1"), (1, "phase2")):
            e[name] = {
                "err": _ci([r["err"][ph] for r in rs]),
                "flops": _ci([r["flops"][ph] for r in rs]),
                "expert_asked": _ci([r["expert_asked"][ph] for r in rs]),
                "err_minus_random": _ci([r["err"][ph]
                                         - base[r["seed"]]["err"][ph]
                                         for r in rs]),
            }
        if arm == "directory":
            e["final_expert_correct"] = _ci([
                sum(r["directory_final"][t] == r["true_final"][t]
                    for t in TOPICS) / len(TOPICS) for r in rs])
        out[arm] = e
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--first-seed", type=int, default=500)
    ap.add_argument("--out", default=None)
    ap.add_argument("--explore", type=float, default=None)
    ap.add_argument("--gamma", type=float, default=None)
    ap.add_argument("--arms", default=",".join(ARMS))
    args = ap.parse_args(argv)
    if args.explore is not None:
        DIRECTORY["explore"] = args.explore
    if args.gamma is not None:
        DIRECTORY["gamma"] = args.gamma
    arms = [a for a in args.arms.split(",") if a]
    if "random" not in arms:
        arms = ["random"] + arms          # the paired baseline
    work = Path(tempfile.mkdtemp(prefix="comm-dir-"))
    try:
        rows = [run_one(arm, s, work)
                for s in range(args.first_seed, args.first_seed + args.seeds)
                for arm in arms]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    result = {"config": {"CELLS": len(CELLS), "TOPICS": len(TOPICS),
                         "ROUNDS": ROUNDS, "EXPERT_SD": EXPERT_SD,
                         "POOR_SD": POOR_SD, "directory": dict(DIRECTORY),
                         "seeds": [args.first_seed,
                                   args.first_seed + args.seeds - 1],
                         "seed_class": "engineering (not QUAL)"},
              "summary": summarize(rows), "rows": rows}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=1,
                                             sort_keys=True), encoding="utf-8")
    for arm in [a for a in ARMS if a in result["summary"]]:
        e = result["summary"][arm]
        print("%-10s" % arm + "".join(
            "  %s err %.3f (vs random %+.3f [%+.3f,%+.3f]) flops %6.0f expert %.2f"
            % (ph[-1], e[ph]["err"]["mean"], e[ph]["err_minus_random"]["mean"],
               e[ph]["err_minus_random"]["lo"], e[ph]["err_minus_random"]["hi"],
               e[ph]["flops"]["mean"], e[ph]["expert_asked"]["mean"])
            for ph in ("phase1", "phase2")))
    if "final_expert_correct" in result["summary"].get("directory", {}):
        print("directory final expert correct: %.2f"
              % result["summary"]["directory"]["final_expert_correct"]["mean"])
    return result


if __name__ == "__main__":
    main()
