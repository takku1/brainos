"""Intent-0 closed loop (demo-only experiment code).

Persistent intent -> observe -> predict -> authorized bounded action
-> journaled effect -> observed outcome -> updated valuation, repeated
per tick. Five arms (A-E) share schedules, seeds, allocator shape, and
equal per-arm compute caps, so D-vs-E isolates developmental
organization. Each arm owns its store (cell records never collide);
caps are equal by construction.

src/ is untouched: this uses only Store, Authority, Scope, Budgets,
Forest, and the engine's effect-reconciliation primitive.

Usage (from repo root):
    py demo/intent0.py --db demo/.intent0 --seed 7
"""
import argparse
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

import intent0_env as env  # noqa: E402

ARM_BUDGET = 8_000_000
ABSTAIN_PROBE = 1.0  # normalized-MSE above this -> conservative baseline
BASELINE_ALLOC = 40.0
HEADROOM = 1.15
PREDICT_FLOPS = 200


# ---------------- intent record ----------------

def create_intent(store, targets, constraints, horizon, budget_id):
    intent = {"id": "intent-0",
              "objective": "maintain service availability",
              "targets": dict(targets),
              "constraints": dict(constraints),
              "horizon": horizon,
              "budget_id": budget_id,
              "status": "active"}
    with store.transaction():
        store.put("intent", intent["id"], intent)
        store.event("intent-declared", objective=intent["objective"])
    return intent


def load_intent(store, intent_id="intent-0"):
    return store.get("intent", intent_id)


# ---------------- arm harness ----------------

class Arm:
    """One experimental arm: own store, authority, capped budget, books."""

    def __init__(self, name, path, principal="operator"):
        self.name = name
        self.store = Store(str(Path(path) / ("%s.db" % name)))
        self.authority = Authority(self.store)
        self.budgets = Budgets(self.store)
        self.budget_id = self.budgets.create(
            principal, {"flops": ARM_BUDGET})
        self.principal = principal
        self.ledger = env.Ledger()
        self.served = 0.0
        self.demanded = 0.0
        self.latencies = []
        self.alloc_cost = 0.0
        self.blocked = 0
        self.ticks = 0
        self.forest = None
        create_intent(self.store,
                      {"availability": 0.99, "p95_latency_ms": 100.0},
                      {"resource_capacity": 100.0,
                       "computational_budget": ARM_BUDGET},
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
        """Authorized bounded action with exactly-once effect semantics."""
        cap = load_intent(self.store)["constraints"]["resource_capacity"]
        amount = max(0.0, min(float(amount), cap))
        token = self.authority.issue(
            Scope("effect", "intent-service", self.principal, "allocate"))
        self.store.journal_effect(op_id, {"arm": self.name,
                                          "allocation": amount})
        try:
            self.authority.check(token, self.principal, "effect",
                                 "intent-service", "allocate")
            self.spend("action", 100, "allocate-actuation")
        except Refused:
            self.blocked += 1
            raise
        self.store.acknowledge_effect(op_id)
        return amount

    def observe_outcome(self, allocation, demand):
        out = env.outcome(allocation, demand)
        self.served += out["served"]
        self.demanded += demand
        self.latencies.append(out["p95_latency_ms"])
        self.alloc_cost += out["cost"]
        self.ticks += 1

    def summary(self):
        lat = sorted(self.latencies)
        p95 = lat[max(0, int(len(lat) * 0.95) - 1)] if lat else None
        rep = {"arm": self.name,
               "availability": self.served / max(1e-9, self.demanded),
               "p95_latency_ms": p95,
               "alloc_cost": self.alloc_cost,
               "spend_demo": self.ledger.report(),
               "budget_spent_flops": self.budget_spent(),
               "blocked": self.blocked,
               "ticks": self.ticks}
        if self.forest is not None:
            rep["measure_flops"] = self.forest.measure_flops
        return rep


# ---------------- predictors ----------------

class FixedPredictor:
    def predict(self, x):
        return BASELINE_ALLOC / env.NORM

    def observe(self, x, demand):
        pass


class LastDemandPredictor:
    def __init__(self):
        self.last = BASELINE_ALLOC

    def predict(self, x):
        return self.last / env.NORM

    def observe(self, x, demand):
        self.last = demand


class EWMAPredictor:
    def __init__(self, alpha=0.2):
        self.alpha = alpha
        self.est = BASELINE_ALLOC

    def predict(self, x):
        return self.est / env.NORM

    def observe(self, x, demand):
        self.est += self.alpha * (demand - self.est)


class CellPredictor:
    """BrainOS cells as the predictor. learn() trains via the Forest;
    structural change (edges/growth/teaching) is the arm's choice."""

    def __init__(self, forest, developmental):
        self.forest = forest
        self.developmental = developmental
        self.visits = {}

    def learn(self, regime, seed):
        salt = self.visits.get(regime, 0)
        self.visits[regime] = salt + 1
        train, probe = env.train_block(regime, seed, salt=salt)
        self.forest.run_custom_cycle(train, probe, regime=regime)
        if self.developmental and sum(self.visits.values()) > 1:
            self._develop(train, probe)

    def _develop(self, train, probe):
        f = self.forest
        ranked = sorted(f.probe, key=lambda i: f.probe[i])
        if len(ranked) >= 2 and ranked[0] != ranked[-1] \
                and f.probe[ranked[0]] < float("inf"):
            try:
                f.teach(ranked[-1], train, probe, teacher_id=ranked[0])
            except Refused:
                pass

    def predict(self, x, regime=None):
        f = self.forest
        nid = f.deploy_choice(regime)
        if f.probe.get(nid, float("inf")) > ABSTAIN_PROBE:
            return None  # abstain: capability insufficient
        return f.by_id[nid].predict(x)

    def observe(self, x, demand):
        pass


# ---------------- experiment ----------------

def build_experiment(path, arms=("A", "B", "C", "D", "E")):
    arm_objs = {name: Arm(name, path) for name in arms}
    if "D" in arm_objs:
        a = arm_objs["D"]
        a.forest = Forest(a.store, a.authority, a.budgets, a.budget_id,
                          a.principal, edge_mode="none", growth=False,
                          measure_bid=a.budget_id)
    if "E" in arm_objs:
        a = arm_objs["E"]
        a.forest = Forest(a.store, a.authority, a.budgets, a.budget_id,
                          a.principal, edge_mode="dynamic", growth=True,
                          measure_bid=a.budget_id)
    return arm_objs


def _funded(arm, category, flops, what):
    """Charge spend, counting a refusal as a blocked tick, never a crash."""
    try:
        arm.spend(category, flops, what)
        return True
    except Refused:
        arm.blocked += 1
        return False


def run_phase(arm_objs, schedule, seed, phase, train=True):
    predictors = {"A": FixedPredictor(),
                  "B": LastDemandPredictor(),
                  "C": EWMAPredictor()}
    for name in ("D", "E"):
        if name in arm_objs:
            predictors[name] = CellPredictor(arm_objs[name].forest,
                                             name == "E")
    for regime in schedule:
        stream = env.live_stream(regime, seed)
        if train:
            for a in ("D", "E"):
                if a in predictors:
                    predictors[a].learn(regime, seed)
        for tick in range(env.TICKS_PER_REGIME):
            x, demand = next(stream)
            for name, arm in arm_objs.items():
                p = predictors[name]
                pred = p.predict(x, regime) \
                    if isinstance(p, CellPredictor) else p.predict(x)
                if isinstance(p, EWMAPredictor):
                    if not _funded(arm, "learn", 10, "ewma-update"):
                        continue
                if isinstance(p, CellPredictor):
                    if not _funded(arm, "learn", PREDICT_FLOPS,
                                   "cell-predict"):
                        continue
                alloc = BASELINE_ALLOC if pred is None \
                    else pred * env.NORM * HEADROOM
                try:
                    alloc = arm.allocate(
                        alloc, "%s:%s:%s:%d" % (name, phase, regime, tick))
                except Refused:
                    continue
                arm.observe_outcome(alloc, demand)
                p.observe(x, demand)
                if train and tick % 10 == 0 \
                        and isinstance(p, CellPredictor):
                    try:
                        before = arm.forest.measure_flops
                        probe = env.train_block(
                            regime, seed, salt=500)[1]
                        arm.forest.deploy_routed(probe, regime)
                        arm.ledger.add(
                            "measure",
                            arm.forest.measure_flops - before)
                        # Probe inference itself is unmetered inside the
                        # engine, so the experiment meters it explicitly:
                        # no arm gets free evaluation.
                        nid = arm.forest.deploy_choice(regime)
                        est = len(probe) * \
                            arm.forest.by_id[nid].n_params()
                        _funded(arm, "measure", est, "probe-inference")
                    except Refused:
                        pass


def summarize(arm_objs):
    return {name: arm.summary() for name, arm in arm_objs.items()}


def close_all(arm_objs):
    for arm in arm_objs.values():
        arm.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="demo/.intent0")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--regimes", type=int, default=2)
    args = ap.parse_args()
    arm_objs = build_experiment(args.db)
    try:
        run_phase(arm_objs, env.TRAIN_SCHEDULE[:args.regimes],
                  args.seed, "train", train=True)
        for name, rep in summarize(arm_objs).items():
            print(name, rep, flush=True)
    finally:
        close_all(arm_objs)


if __name__ == "__main__":
    main()
