"""Doc 99 gates D0 and D1 on the label-free Estate.

The evaluator is separate from the learner. It wraps the simulator's own
``query`` to log the hidden driver for scoring and builds supplied tasks from
simulator truth (the operator's role). Neither reaches the learner's interface
or the operation journal.

D0  one learner executes supplied tasks and unlabeled inquiries through the
    same competence interface; spend is governed and balanced.
D1  discovered distinctions predict held-out outcomes better than a coarse
    representation, agree with hidden structure (adjusted Rand index), and do
    not split uninformative sources.

Engineering seeds tune nothing here: complexity cost, schedule and horizon are
fixed below before any held-out run. Results are engineering evidence.
"""
import argparse
import json
import math
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "src", ROOT / "demo"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from brainos.app.runtime import Runtime  # noqa: E402
from brainos.cognition.concepts import _heldout_mse, _key  # noqa: E402
from discovery.development import DevelopmentalAgent  # noqa: E402
from discovery.environment import Estate, PrimitivePort  # noqa: E402

CONFIG = {"train_ticks": 400, "heldout_ticks": 200, "task_every": 4,
          "complexity_cost": 0.25, "refine_every": 25, "capacity": 20000}
ENGINEERING_SEEDS = tuple(range(7101, 7106))
# Set A was consumed by the v1 agent (revalue_on_change=False); see doc 100.
FROZEN_SEEDS = tuple(range(9901, 9921))
FROZEN_SEEDS_B = tuple(range(9921, 9941))
ARMS = {
    "tasks+inquiry": dict(tasks=True),
    "inquiry-only": dict(tasks=False),
    "inquiry-only-v1": dict(tasks=False, revalue_on_change=False),
    "inquiry-raw": dict(tasks=False, abstraction=False),
}


class Evaluator:
    """Simulator-side truth capture; never passed to the agent."""

    def __init__(self, world):
        self.world, self.log = world, []
        original = world.query

        def query(endpoint, source):
            out = original(endpoint, source)
            self.log.append({"tick": world.tick, "source": source,
                             "value": out["value"],
                             "driver": world._drivers[endpoint]})
            return out
        world.query = query

    def task(self, tick):
        w = self.world
        controls = {1: "allocate", 2: "refresh", 3: "restrict", 0: "wait"}
        endpoint = w.endpoints[tick % len(w.endpoints)]
        rule = {w._codes[d]: a for d, a in controls.items()}
        return {"id": f"t{tick}", "endpoint": endpoint, "source": w._useful,
                "rule": rule}


def ari(labels_a, labels_b):
    """Adjusted Rand index of two labelings of the same items."""
    n = len(labels_a)
    if n < 2:
        return float("nan")
    comb = lambda x: x * (x - 1) / 2  # noqa: E731
    pairs = Counter(zip(labels_a, labels_b))
    a, b = Counter(labels_a), Counter(labels_b)
    index = sum(comb(v) for v in pairs.values())
    sa, sb = sum(comb(v) for v in a.values()), sum(comb(v) for v in b.values())
    expected = sa * sb / comb(n)
    maximum = (sa + sb) / 2
    return 1.0 if maximum == expected else (index - expected) / (maximum - expected)


def _open(seed, path, tasks):
    import hashlib
    tag = hashlib.sha1(str(tasks).encode()).hexdigest()[:8]
    rt = Runtime(str(path / f"d-{seed}-{tag}.db"),
                 capacity={"units": CONFIG["capacity"]})
    world = Estate(seed)
    ev = Evaluator(world)
    return rt, world, ev, PrimitivePort(world, rt)


def run_seed(seed, path, *, tasks=True, **agent_kwargs):
    rt, world, ev, port = _open(seed, path, f"{int(tasks)}-{len(agent_kwargs)}-{sorted(agent_kwargs.items())!s:.40}")
    try:
        agent = DevelopmentalAgent(seed=seed, refine_every=CONFIG["refine_every"],
                                   complexity_cost=CONFIG["complexity_cost"], **agent_kwargs)
        train_steps = []
        for i in range(CONFIG["train_ticks"]):
            if tasks and i % CONFIG["task_every"] == 0:
                train_steps.append(agent.perform_task(port, ev.task(world.tick)))
            else:
                train_steps.append(agent.inquire(port))
        cut = len(ev.log)
        frozen = agent.concepts.snapshot()
        held = [agent.inquire(port) for _ in range(CONFIG["heldout_ticks"])]
        heldout_log = ev.log[cut:]
        # Held-out samples from the learner's records (keys, actions, outcomes)
        # aligned with evaluator truth by order of queries.
        useful = world._useful
        assign = frozen["assignment"].get(useful, {})
        refiner = agent.concepts
        rows = refiner.samples.get(useful, [])
        n_held = sum(1 for r in heldout_log if r["source"] == useful)
        held_rows = rows[len(rows) - n_held:] if n_held else []
        train_rows = rows[:len(rows) - n_held]
        truth = [r["driver"] for r in heldout_log if r["source"] == useful]
        predicted = [assign.get(_key(r["value"]), "unassigned")
                     for r in heldout_log if r["source"] == useful]
        coarse = {k: 0 for k, _, _ in rows}
        discovered = {k: assign.get(k, "unassigned") for k, _, _ in rows}
        oracle = {}
        for r in ev.log:
            if r["source"] == useful:
                oracle[_key(r["value"])] = r["driver"]
        mse = {name: (_heldout_mse(train_rows, held_rows, g) if held_rows and train_rows
                      else float("nan"))
               for name, g in (("coarse", coarse), ("discovered", discovered),
                               ("supplied", oracle))}
        distractor_concepts = {
            s: len({c for c in frozen["assignment"].get(s, {}).values()})
            for s in world.sources if s != useful and frozen["assignment"].get(s)}
        audit = rt.budgets.audit(rt.budget_id)
        journal = "\n".join(r[0] for r in rt.store.db.execute(
            "SELECT body FROM events ORDER BY seq"))
        provenance = Counter(c["provenance"] for c in frozen["concepts"].values()
                             if c["status"] == "active")
        return {
            "seed": seed, "tasks": tasks,
            "routes": dict(agent.routes),
            "useful_concepts": len(set(assign.values())),
            "distractor_concepts": distractor_concepts,
            "false_split_sources": sum(v > 1 for v in distractor_concepts.values()),
            "heldout_ari": ari(predicted, truth) if len(truth) >= 2 else float("nan"),
            "heldout_useful_samples": len(truth),
            "heldout_mse": mse,
            "train_net_mean": sum(s["net"] for s in train_steps) / len(train_steps),
            "heldout_net_mean": sum(s["net"] for s in held) / len(held),
            "provenance": dict(provenance),
            "changes": len(agent.changes),
            "budget_balanced": bool(audit["balanced"]),
            "labels_in_journal": any(t in journal for t in ('"driver"', '_useful', '"_codes"')),
        }
    finally:
        rt.store.close()


def _finite(value):
    """Strict JSON: non-finite numbers become null."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(v) for v in value]
    return value


def summarize(rows):
    def mean(xs):
        xs = [x for x in xs if isinstance(x, (int, float)) and math.isfinite(x)]
        return sum(xs) / len(xs) if xs else float("nan")
    return {
        "n": len(rows),
        "d0_both_routes": all(r["routes"]["task"] and r["routes"]["inquiry"]
                              for r in rows if r["tasks"]),
        "budget_balanced": all(r["budget_balanced"] for r in rows),
        "labels_in_journal": any(r["labels_in_journal"] for r in rows),
        "heldout_ari_mean": mean(r["heldout_ari"] for r in rows),
        "useful_concepts": Counter(r["useful_concepts"] for r in rows),
        "false_split_rate": mean(r["false_split_sources"] / max(1, len(r["distractor_concepts"]))
                                 for r in rows),
        "mse_coarse": mean(r["heldout_mse"]["coarse"] for r in rows),
        "mse_discovered": mean(r["heldout_mse"]["discovered"] for r in rows),
        "mse_supplied": mean(r["heldout_mse"]["supplied"] for r in rows),
        "discovered_beats_coarse": sum(r["heldout_mse"]["discovered"] < r["heldout_mse"]["coarse"]
                                       for r in rows),
        "heldout_net_mean": mean(r["heldout_net_mean"] for r in rows),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", choices=("engineering", "frozen", "frozen-b"), default="engineering")
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "doc99-gates")
    args = ap.parse_args(argv)
    seeds = {"engineering": ENGINEERING_SEEDS, "frozen": FROZEN_SEEDS,
             "frozen-b": FROZEN_SEEDS_B}[args.seeds]
    args.out.mkdir(parents=True, exist_ok=True)
    report = {"config": CONFIG, "seed_set": args.seeds, "seeds": list(seeds), "arms": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for arm in args.arms.split(","):
            rows = [run_seed(s, Path(tmp), **ARMS[arm]) for s in seeds]
            report["arms"][arm] = {"summary": summarize(rows), "runs": rows}
    target = args.out / f"{args.seeds}.json"
    target.write_text(json.dumps(_finite(report), indent=2, default=str))
    for arm, block in report["arms"].items():
        print(arm, json.dumps(block["summary"], default=str))
    print("wrote", target)


if __name__ == "__main__":
    main()
