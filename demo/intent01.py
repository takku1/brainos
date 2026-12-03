"""Intent-0.1: developmental attribution (demo-only experiment code).

New experiment, frozen by doc 22. Intent-0 (demo/intent0.py) is not
modified. This adds: journal-based spend attribution, trigger
auditing, compute frontiers, ablations, fresh-seal held-out, and a
B/D-underperformance diagnosis.

Usage (from repo root):
    py demo/intent01.py --mode smoke
    py demo/intent01.py --mode frontier   # full matrix, slow
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _provenance  # noqa: E402
_provenance.assert_brainos_origin(
    Path(__file__).resolve().parent.parent / "src")

from brainos.authority import Authority, Scope  # noqa: E402
from brainos.contracts import Refused  # noqa: E402
from brainos.forest import Forest  # noqa: E402
from brainos.resources import Budgets  # noqa: E402
from brainos.store import Store  # noqa: E402

import intent0  # noqa: E402
import intent0_env as env  # noqa: E402

FRESH_SEALED = tuple(env.SEALED_SEEDS_01)
# Confirmatory seals are disjoint from every seed Intent-0 used or
# sealed: Intent-0's record is preserved, never re-tuned against.
assert not (set(FRESH_SEALED) & {9001, 9002, 7, 11})
ALL_SEALED = tuple(env.SEALED_SEEDS)

CEILINGS = [100_000, 500_000, 1_000_000, 2_000_000, 4_000_000,
            8_000_000]
SEEDS = (7, 11)

CONFIGS = {
    # name: (edge_mode, growth, teach)
    "D": ("none", False, False),
    "E-edges": ("dynamic", False, False),
    "E-growth": ("none", True, False),
    "E-teach": ("none", False, True),
    "E-full": ("dynamic", True, True),
}

SPENT_MAP = {"cell-train": "learn", "edge-infer": "learn",
             "edge-revalidate": "learn",
             "cell-teach": "devel", "cell-growth": "devel",
             "edge-candidate": "devel"}


# ---------------- arm ----------------

class Arm01:
    """Per-arm harness with a configurable compute cap and a per-tick
    availability series for intent linkage."""

    def __init__(self, name, path, ceiling, principal="operator"):
        self.name = name
        self.store = Store(str(Path(path) / ("%s.db" % name)))
        self.authority = Authority(self.store)
        self.budgets = Budgets(self.store)
        self.budget_id = self.budgets.create(
            principal, {"flops": int(ceiling)})
        self.principal = principal
        self.ceiling = int(ceiling)
        self.ledger = env.Ledger()
        self.served = 0.0
        self.demanded = 0.0
        self.attempted = 0.0
        self.latencies = []
        self.alloc_cost = 0.0
        self.blocked = 0
        self.ticks = 0
        self.abstains = 0
        self.avail_series = []  # (phase, block, regime, tick, availability)
        self.forest = None
        intent0.create_intent(self.store,
                              {"availability": 0.99,
                               "p95_latency_ms": 100.0},
                              {"resource_capacity": 100.0,
                               "computational_budget": int(ceiling)},
                              600, self.budget_id)

    def close(self):
        self.store.close()

    def spend(self, category, flops, what):
        flops = int(flops)
        if flops <= 0:
            return
        hold = self.budgets.hold(self.budget_id, self.principal,
                                 {"flops": flops}, started=True)
        self.budgets.charge(hold, {"flops": flops})
        self.ledger.add(category, flops)
        self.store.event("intent-spend", arm=self.name, what=what,
                         flops=flops, category=category)

    def budget_spent(self):
        return self.store.get("budget", self.budget_id)["spent"]["flops"]

    def allocate(self, amount, op_id):
        cap = intent0.load_intent(self.store)["constraints"][
            "resource_capacity"]
        amount = max(0.0, min(float(amount), cap))
        token = self.authority.issue(
            Scope("effect", "intent-service", self.principal, "allocate"))
        self.store.journal_effect(op_id, {"arm": self.name,
                                          "allocation": amount})
        try:
            self.authority.check(token, self.principal, "effect",
                                 "intent-service", "allocate")
            if not intent0._funded(self, "action", 100,
                                   "allocate-actuation"):
                raise Refused("actuation unfunded")
        except Refused:
            self.blocked += 1
            raise
        self.store.acknowledge_effect(op_id)
        return amount

    def observe_outcome(self, allocation, demand, phase, block, regime,
                        tick):
        out = env.outcome(allocation, demand)
        self.served += out["served"]
        self.demanded += demand
        self.latencies.append(out["p95_latency_ms"])
        self.alloc_cost += out["cost"]
        self.ticks += 1
        self.avail_series.append((phase, block, regime, tick,
                                  out["served"] / max(demand, 1e-9)))

    def summary(self):
        lat = sorted(self.latencies)
        p95 = lat[max(0, int(len(lat) * 0.95) - 1)] if lat else None
        rep = {"arm": self.name, "ceiling": self.ceiling,
               "availability": self.served / max(1e-9, self.demanded),
               "availability_full": self.served / max(
                   1e-9, self.attempted),
               "p95_latency_ms": p95,
               "alloc_cost": self.alloc_cost,
               "spend_demo": self.ledger.report(),
               "budget_spent_flops": self.budget_spent(),
               "blocked": self.blocked,
               "abstains": self.abstains,
               "ticks": self.ticks}
        if self.forest is not None:
            rep["measure_flops"] = self.forest.measure_flops
        return rep


# ---------------- predictor ----------------

class CellPredictor01(intent0.CellPredictor):
    """Teach-gated variant that instruments every developmental trial
    with its trigger evidence, cost, and verdict. Local probe deltas
    are joined post-hoc from journaled teach events."""

    def __init__(self, forest, teach, oplog):
        super().__init__(forest, teach)
        self.oplog = oplog
        self.ctx = {}

    def _develop(self, train, probe):
        f = self.forest
        ranked = sorted(f.probe, key=lambda i: f.probe[i])
        if (len(ranked) < 2 or ranked[0] == ranked[-1]
                or f.probe[ranked[0]] == float("inf")):
            return
        student, teacher = ranked[-1], ranked[0]
        gap = f.probe[student] - f.probe[teacher]
        b0 = self._spent()
        try:
            verdict = f.teach(student, train, probe, teacher_id=teacher)
        except Refused:
            verdict = "refused"
        self.oplog.append({"op": "teach", "cycle": f.cycle,
                           "ctx": dict(self.ctx),
                           "trigger": "schedule:post-first-visit",
                           "evidence": {"probe_gap": gap,
                                        "student": student,
                                        "teacher": teacher,
                                        "student_probe": f.probe[student]},
                           "cost_flops": self._spent() - b0,
                           "verdict": verdict})

    def _spent(self):
        return self.forest.budgets.store.get(
            "budget", self.forest.budget_id)["spent"]["flops"]


# ---------------- experiment ----------------

def build01(path, configs, ceiling):
    arms = {name: Arm01(name, path, ceiling) for name in configs
            if name == "C" or name in CONFIGS}
    for name, cfg in configs.items():
        if name == "C" or name not in arms:
            continue
        edge_mode, growth, teach = cfg
        a = arms[name]
        a.teach = teach
        a.forest = Forest(a.store, a.authority, a.budgets,
                          a.budget_id, a.principal,
                          edge_mode=edge_mode, growth=growth,
                          measure_bid=a.budget_id)
    return arms


def run01(arms, schedule, seed, phase, train=True):
    if train and seed in ALL_SEALED:
        raise ValueError("sealed seed refused for training")
    predictors = {}
    if "C" in arms:
        predictors["C"] = intent0.EWMAPredictor()
    oplogs = {}
    for name, arm in arms.items():
        if arm.forest is not None:
            oplogs[name] = []
            predictors[name] = CellPredictor01(
                arm.forest, arm.teach, oplogs[name])
    for block, regime in enumerate(schedule):
        stream = env.live_stream(regime, seed)
        if train:
            for name, p in predictors.items():
                if isinstance(p, CellPredictor01):
                    p.ctx = {"phase": phase, "block": block,
                             "regime": regime}
                    p.learn(regime, seed)
        for tick in range(env.TICKS_PER_REGIME):
            x, demand = next(stream)
            for arm in arms.values():
                arm.attempted += demand
            for name, arm in arms.items():
                # One tick = one commit. Every refusal inside is
                # caught below, so the scope always commits the same
                # content the per-op commits wrote; it only commits
                # once. No rollback path can fire here.
                with arm.store.transaction():
                    p = predictors[name]
                    pred = p.predict(x, regime) \
                        if isinstance(p, CellPredictor01) \
                        else p.predict(x)
                    if isinstance(p, intent0.EWMAPredictor):
                        if not intent0._funded(arm, "learn", 10,
                                               "ewma-update"):
                            continue
                    if isinstance(p, CellPredictor01):
                        if not intent0._funded(arm, "learn",
                                               intent0.PREDICT_FLOPS,
                                               "cell-predict"):
                            continue
                    if pred is None:
                        arm.abstains += 1
                        alloc = intent0.BASELINE_ALLOC
                    else:
                        alloc = pred * env.NORM * intent0.HEADROOM
                    try:
                        alloc = arm.allocate(
                            alloc, "%s:%s:%s:%d"
                            % (name, phase, regime, tick))
                    except Refused:
                        continue
                    arm.observe_outcome(
                        allocation=alloc, demand=demand,
                        phase=phase, block=block,
                        regime=regime, tick=tick)
                    p.observe(x, demand)
                    if train and tick % 10 == 0 \
                            and isinstance(p, CellPredictor01):
                        try:
                            before = arm.forest.measure_flops
                            probe = env.train_block(
                                regime, seed, salt=500)[1]
                            arm.forest.deploy_routed(probe, regime)
                            arm.ledger.add(
                                "measure",
                                arm.forest.measure_flops - before)
                            nid = arm.forest.deploy_choice(regime)
                            est = len(probe) * \
                                arm.forest.by_id[nid].n_params()
                            intent0._funded(arm, "measure", est,
                                            "probe-inference")
                        except Refused:
                            pass
    return oplogs


# ---------------- attribution (item 1) ----------------

def _events(store):
    import json
    return [json.loads(b) for (b,) in store.db.execute(
        "SELECT body FROM events ORDER BY seq")]


def attribute(store):
    """Reconcile per-category spend from journaled events against the
    authoritative budget totals. Unknown labels land in
    `unattributed`, which must be zero."""
    cats = {"action": 0, "learn": 0, "measure": 0, "devel": 0}
    unattributed = []
    for e in _events(store):
        kind = e.get("kind")
        if kind == "intent-spend":
            cats[e["category"]] += e["flops"]
        elif kind == "spent":
            if e["what"] in SPENT_MAP:
                cats[SPENT_MAP[e["what"]]] += e["flops"]
            else:
                unattributed.append(e)
        elif kind == "measured":
            cats["measure"] += e["flops"]
    spent_total = sum(
        b.get("spent", {}).get("flops", 0)
        for b in store.find("budget"))
    event_total = sum(cats.values())
    return {"categories": cats,
            "unattributed_events": len(unattributed),
            "event_total": event_total,
            "budget_total": spent_total,
            "reconciled": event_total == spent_total
            and not unattributed}


def growth_ops(store):
    """Post-hoc growth ledger: verdict events joined with their
    cycle's cell-growth spend. Trigger is the code path (local gain
    positive); evidence is the recorded probe comparison."""
    spend_by_cycle = {}
    verdicts = []
    for e in _events(store):
        if e.get("kind") == "spent" and e.get("what") == "cell-growth":
            spend_by_cycle[e.get("cycle")] = spend_by_cycle.get(
                e.get("cycle"), 0) + e["flops"]
        elif e.get("kind") in ("grown", "growth-control-kept",
                               "growth-held"):
            verdicts.append(e)
    # Block context is inferred, not recorded: Forest.cycle counts
    # completed train blocks, teach trials never advance it, and no
    # growth can fire outside a train block. Labeled as inferred.
    return [{"op": "growth", "cycle": v.get("cycle"),
             "ctx": {"phase": "train", "block": v.get("cycle"),
                     "inferred": True},
             "trigger": "code-path:local-gain-positive",
             "evidence": {"net": v.get("net"),
                          "before": v.get("before"),
                          "after": v.get("after", v.get("grown")),
                          "control": v.get("control")},
             "cost_flops": spend_by_cycle.get(v.get("cycle"), 0),
             "verdict": v["kind"]} for v in verdicts]


# ---------------- intent linkage (item 5) ----------------

def block_means(arm):
    by_block = {}
    for phase, block, regime, tick, avail in arm.avail_series:
        by_block.setdefault((phase, block), []).append(avail)
    return {k: sum(v) / len(v) for k, v in by_block.items()}


def link_ops(arm, ops):
    """Realized intent delta after each op: next-block mean minus
    current-block mean availability. Exploratory and confounded by
    regime shifts; labeled as such, never causal proof."""
    means = block_means(arm)
    out = []
    for op in ops:
        ctx = op.get("ctx") or {}
        phase, block = ctx.get("phase"), ctx.get("block")
        cur = means.get((phase, block)) if block is not None else None
        nxt = means.get((phase, block + 1)) \
            if block is not None else None
        out.append({**op,
                    "intent_before": cur,
                    "intent_after": nxt,
                    "intent_delta": (nxt - cur)
                    if cur is not None and nxt is not None else None})
    return out


# ---------------- diagnosis (item 7) ----------------

def diagnose(arms, seed):
    """Why do B-like baselines and fixed cells lose to no-action?
    Compares per-regime naive vs cellular prediction error, abstain
    volume, allocator headroom, and training volume. No new runs."""
    rep = {}
    for regime in env.TRAIN_SCHEDULE:
        stream = env.live_stream(regime, seed)
        naive_se, dsum, n = 0.0, 0.0, 0
        last = intent0.BASELINE_ALLOC
        for _, demand in stream:
            if n >= env.TICKS_PER_REGIME:
                break
            naive_se += (last - demand) ** 2
            dsum += demand
            last = demand
            n += 1
        rep[regime] = {"naive_last_demand_mse": naive_se / n,
                       "demand_mean": dsum / n}
    for name, arm in arms.items():
        if arm.forest is None:
            continue
        rep_arm = {"abstains": arm.abstains,
                   "slot_counts": dict(arm.forest.slot_counts),
                   "regime_probe": {
                       r: {k: (v if v != float("inf") else None)
                           for k, v in nets.items()}
                       for r, nets in arm.forest.regime_probe.items()}}
        rep[name] = rep_arm
    return rep


# ---------------- drivers ----------------

def _close(arms):
    for arm in arms.values():
        arm.close()


def run_point(outdir, arm_names, ceiling, seed, heldout_seed,
              train_schedule=env.TRAIN_SCHEDULE,
              heldout_schedule=env.HELDOUT_SCHEDULE):
    """One frontier/ablation point: train phase + fresh-seal held-out."""
    import shutil
    path = Path(outdir) / ("c%d_s%d" % (ceiling, seed))
    if path.exists():
        shutil.rmtree(path)
    configs = {n: CONFIGS[n] for n in arm_names if n in CONFIGS}
    if "C" in arm_names:
        configs["C"] = None
    arms = build01(str(path), configs, ceiling)
    try:
        oplogs = run01(arms, train_schedule, seed, "train", train=True)
        train_rep = {n: a.summary() for n, a in arms.items()}
        run01(arms, heldout_schedule, heldout_seed, "heldout",
              train=False)
        held_rep = {n: a.summary() for n, a in arms.items()}
        attrib = {n: attribute(a.store) for n, a in arms.items()}
        growth = {n: growth_ops(a.store)
                  for n, a in arms.items() if a.forest is not None}
        linked = {n: link_ops(arms[n], oplogs.get(n, [])
                              + growth.get(n, [])) for n in oplogs}
    finally:
        _close(arms)
    return {"ceiling": ceiling, "seed": seed,
            "heldout_seed": heldout_seed,
            "train": train_rep, "heldout": held_rep,
            "attribution": attrib, "growth_ops": growth,
            "linked_ops": linked}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="smoke",
                    choices=["smoke", "frontier", "ablation",
                             "diagnose"])
    ap.add_argument("--outdir", default="results/intent01")
    args = ap.parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    if args.mode == "smoke":
        res = run_point(str(outdir / "smoke"), ["C", "D", "E-full"],
                        500_000, 7, FRESH_SEALED[0],
                        train_schedule=env.TRAIN_SCHEDULE[:2])
        print(json.dumps({k: res[k] for k in ("ceiling", "seed")}))
        for phase in ("train", "heldout"):
            for n, r in res[phase].items():
                print(phase, n, round(r["availability"], 4),
                      r["budget_spent_flops"], flush=True)
        print("reconciled:",
              {n: a["reconciled"] for n, a in
               res["attribution"].items()}, flush=True)
        return

    if args.mode == "frontier":
        with open(outdir / "frontier.jsonl", "w") as fh:
            for ceiling in CEILINGS:
                for seed in SEEDS:
                    res = run_point(
                        str(outdir / "frontier"), ["C", "D", "E-full"],
                        ceiling, seed,
                        FRESH_SEALED[SEEDS.index(seed)])
                    fh.write(json.dumps(res) + "\n")
                    fh.flush()
                    print("frontier", ceiling, seed, "done", flush=True)
        return

    if args.mode == "ablation":
        with open(outdir / "ablation.jsonl", "w") as fh:
            for seed in SEEDS:
                res = run_point(str(outdir / "ablation"),
                                list(CONFIGS), 8_000_000, seed,
                                FRESH_SEALED[SEEDS.index(seed)])
                fh.write(json.dumps(res) + "\n")
                fh.flush()
                print("ablation", seed, "done", flush=True)
        return

    if args.mode == "diagnose":
        path = str(outdir / "diagnose")
        import shutil
        if Path(path).exists():
            shutil.rmtree(path)
        arms = build01(path, {"D": CONFIGS["D"],
                              "E-full": CONFIGS["E-full"]},
                       8_000_000)
        try:
            run01(arms, env.TRAIN_SCHEDULE, 7, "train", train=True)
            rep = diagnose(arms, 7)
        finally:
            _close(arms)
        print(json.dumps(rep, indent=1)[:4000], flush=True)
        with open(outdir / "diagnose.json", "w") as fh:
            json.dump(rep, fh)


if __name__ == "__main__":
    main()
