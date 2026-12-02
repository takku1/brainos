"""M4 engineering pilot: paid inquiry -> induced concepts -> actual competence.

    python demo/cognitive_slice.py --out results/brainos3-slice

Synthetic engineering worlds only. A raw tabular control receives identical
observations and costs; superiority is measured, never asserted by the runner.
This is not a live Observatory integration or a lifetime benchmark.
"""

import argparse
import hashlib
import json
import random
import shutil
import sys
import tempfile
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "demo")]

from brainos.app.continuation import Continuation, LogicalClock, register_execution
from brainos.app.runtime import Runtime
from brainos.cognition.concepts import ConceptRefiner
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused, digest
from brainos.kernel.proposals import Proposal

ARMS = ("concept", "raw", "coarse")
COSTS = {"inquire": 12, "refine": 12, "practice": 12, "work": 1}


def engineering_probes(order="balanced-v2"):
    # ConceptRefiner uses alternating train/validation rows. Replicate each
    # observable/action pair on both sides, without hidden category labels.
    if order == "aliased-v1":
        return [(code, action) for _ in range(4) for code in range(12) for action in range(3)]
    if order != "balanced-v2":
        raise Refused("unknown engineering probe order")
    return [(code, action) for code in range(12) for action in range(3) for _ in range(4)]


def thaw(value):
    if isinstance(value, Mapping):
        return {k: thaw(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [thaw(v) for v in value]
    return value


def context(params, code):
    if params["arm"] == "raw":
        return str(code)
    if params["arm"] == "coarse" or params["concepts"] is None:
        return "coarse"
    return ConceptRefiner.restore(params["concepts"]).concept_of("sensor", code)


def choose(params, code):
    # A refined representation cannot silently reuse a head fitted on old concepts.
    if params["head_version"] != digest(params["concepts"]):
        return 0
    values = params["head"].get(context(params, code), {})
    return max(range(3), key=lambda a: values.get(str(a), 0))


class World:
    """Evaluator/primitive implementation. Hidden categories never enter job inputs."""

    def __init__(self, seed, null=False):
        codes = list(range(12))
        random.Random(seed).shuffle(codes)
        self.truth = {str(code): i % 3 for i, code in enumerate(codes)}
        self.null = null

    def outcome(self, code, action):
        return 1 if self.null or self.truth[str(code)] == action else -1

    def evaluate(self, params, seed):
        # A separate stream, never passed to the learner. Same authorized code
        # vocabulary; this does not test generalization to unseen encodings.
        rng = random.Random(seed)
        return (
            sum(
                self.outcome(code, choose(params, code))
                for code in (rng.randrange(12) for _ in range(120))
            )
            / 120
        )


class Operation:
    def __init__(self, world, name):
        self.world, self.name = world, name

    def __call__(self, ctx):
        p = thaw(ctx["params"])
        args = ctx["args"]
        if self.name == "inquire":
            rows = [
                [code, action, self.world.outcome(code, action)] for code, action in args["probes"]
            ]
            p["rows"].extend(rows)
            return {"value": {"observations": rows}, "params": p}
        if self.name == "refine":
            refiner = ConceptRefiner(complexity_cost=0.05, min_samples=24)
            for code, action, outcome in p["rows"]:
                refiner.record("sensor", code, str(action), outcome)
            changes = refiner.refine()
            p["concepts"] = refiner.snapshot()
            # Explicit invalidation on a new representation version.
            p["head"], p["head_version"] = {}, None
            return {"value": {"changes": changes, "concepts": len(refiner.active())}, "params": p}
        if self.name == "practice":
            totals = defaultdict(lambda: [0, 0])
            for code, action, outcome in p["rows"]:
                k = (context(p, code), str(action))
                totals[k][0] += outcome
                totals[k][1] += 1
            p["head"] = {}
            for (key, action), (total, count) in totals.items():
                p["head"].setdefault(key, {})[action] = total / count
            p["head_version"] = digest(p["concepts"])
            return {
                "value": {"competence_version": digest(p)},
                "params": p,
                "artifact_digest": digest(p),
            }
        code = args["code"]
        action = choose(p, code)
        return {
            "value": {"code": code, "action": action, "return": self.world.outcome(code, action)},
            "working_state": {"worked": ctx["working_state"].get("worked", 0) + 1},
        }


def initial_params(arm):
    return {"arm": arm, "rows": [], "concepts": None, "head": {}, "head_version": None}


def open_pilot(path, seed, arm, null=False, resume=None, probe_order="balanced-v2"):
    clock = LogicalClock()
    rt = Runtime(
        path,
        clock=clock,
        **({"resume_budget_id": resume} if resume else {"capacity": {"flops": 240}}),
    )
    world = World(seed, null)
    handlers = {op: Operation(world, op) for op in COSTS}
    activities = rt.open_activities(handlers)
    profile = Continuation(rt, "m4-tabular-engineering-" + probe_order)
    register_execution(
        profile,
        clock,
        {"generic": lambda cid, snap: Cell(cid, snap["period"])},
        lambda entry: (_ for _ in ()).throw(Refused("pilot has no neural edges")),
        durable_competence=True,
    )
    profile.register("world", 1, lambda: vars(world), lambda s: vars(world).update(s))
    if resume is None:
        rt.scheduler.add_cell(Cell("learner", 1, params=initial_params(arm)))
        a = activities
        a.intention("purpose", purpose="produce correct useful actions", resolution="bounded pilot")
        for name in ("work", "inquiry"):
            a.activity(name, "purpose")
            a.bind(name, name, "learner", working_state={})
        probes = engineering_probes(probe_order)
        previous = None
        for i in range(12):
            key = f"query-{i}"
            submit(
                a,
                key,
                "inquiry",
                "inquire",
                {"probes": probes[i * 12 : (i + 1) * 12]},
                [previous] if previous else [],
            )
            previous = key
        submit(a, "refine", "inquiry", "refine", {}, [previous])
        submit(a, "practice", "inquiry", "practice", {}, ["refine"])
        rng = random.Random(seed + 1000)
        previous = None
        for i in range(30):
            deps = [previous] if previous else []
            if i == 15:
                deps.append("practice")
            key = f"work-{i}"
            submit(a, key, "work", "work", {"code": rng.randrange(12)}, deps)
            previous = key
    profile.bind_jobs()
    return rt, world, profile


def submit(activities, key, binding, operation, args, deps):
    # Every operation uses the same named, scoped and costed job route. Inquiry
    # is a bounded unknown-value trial, not credited with predicted discovery.
    p = Proposal(
        schema=2,
        id=key,
        objective="useful competence",
        candidate=operation,
        principal="operator",
        purpose="purpose",
        activity=binding,
        operation=operation,
        context_epoch=0,
        versions={},
        evidence=list(deps),
        reference={"id": "continue", "version": "pilot-v1"},
        resources={"flops": COSTS[operation]},
        future_resources={"flops": 0},
        valuation={
            "status": "unknown",
            "reason": "engineering bounded trial",
            "benefit": None,
            "uncertainty": None,
            "risk": 0,
            "horizon": 30,
            "unit": "return",
            "rates": {"flops": 0.01},
        },
        trial={
            "limit": 1,
            "stop": "cap",
            "evaluate": "private evaluation stream",
            "promote": "measured gain",
        },
        recovery_owner="runtime",
        conflict=binding,
    )
    with activities.store.transaction():
        activities.store.put("pilot-proposal", key, p)
    activities.submit(key, binding, operation, args=args, depends=deps, cost=p["resources"])


def finish(rt):
    dispatched = []
    while rt.scheduler.activities.ready_jobs():
        rows = rt.scheduler.step_jobs()
        if any(row["status"] != "completed" for row in rows):
            raise Refused("pilot job failed: " + repr(rows))
        dispatched.extend(row["id"] for row in rows)
    jobs = rt.scheduler.activities.snapshot()["job"]
    if len(jobs) != 44 or any(j["status"] != "completed" for j in jobs):
        raise Refused("pilot did not complete its dependency graph")
    return dispatched


def run(seed, arm, *, null=False, restart=False, probe_order="balanced-v2"):
    with tempfile.TemporaryDirectory(prefix="brainos-slice-") as temp:
        root = Path(temp)
        rt, world, profile = open_pilot(root / "run.db", seed, arm, null, probe_order=probe_order)
        try:
            before = world.evaluate(initial_params(arm), seed + 8000)
            for _ in range(12):
                rt.scheduler.step_jobs()
            if restart:
                profile.capture(root / "cut")
                frame = Continuation.inspect(root / "cut")
                shutil.copyfile(root / "cut" / "runtime.db", root / "restored.db")
                rt.close()
                rt, world, profile = open_pilot(
                    root / "restored.db",
                    seed,
                    arm,
                    null,
                    resume=frame["identity"]["budget"],
                    probe_order=probe_order,
                )
                profile.restore_capture(frame)
            finish(rt)
            params = rt.scheduler.cells["learner"].params
            jobs = rt.scheduler.activities.snapshot()["job"]
            returns = [j["result"]["value"]["return"] for j in jobs if j["operation"] == "work"]
            budget = rt.store.get("budget", rt.budget_id)
            if not rt.budgets.audit(rt.budget_id)["balanced"]:
                raise Refused("pilot budget audit failed")
            return {
                "seed": seed,
                "probe_order": probe_order,
                "arm": arm,
                "null": null,
                "before": before,
                "after": world.evaluate(params, seed + 8000),
                "concepts": len(ConceptRefiner.restore(params["concepts"]).active()),
                "work_return": sum(returns),
                "spent": budget["spent"]["flops"],
                "receipts": [
                    {
                        "id": j["id"],
                        "operation": j["operation"],
                        "status": j["status"],
                        "cost": j["cost"],
                        "result_digest": digest(j["result"]),
                    }
                    for j in jobs
                ],
                "competence_digest": digest(params),
                "work_binding": rt.scheduler.activities._get("binding", "work")["working_state"],
                "inquiry_binding": rt.scheduler.activities._get("binding", "inquiry")[
                    "working_state"
                ],
            }
        finally:
            rt.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--probe-order", choices=("balanced-v2", "aliased-v1"), default="balanced-v2"
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if (args.out / "summary.json").exists():
        raise Refused("pilot report already exists; use a new result directory")
    rows = [
        run(seed, arm, null=null, probe_order=args.probe_order)
        for seed in (17201, 17202, 17203)
        for null in (False, True)
        for arm in ARMS
    ]
    restart = run(17201, "concept", restart=True, probe_order=args.probe_order)
    original = next(
        r for r in rows if r["seed"] == 17201 and r["arm"] == "concept" and not r["null"]
    )
    if restart != original:
        raise Refused("restart changed pilot outcomes")
    report = {
        "status": "engineering pilot, not scientific qualification",
        "protocol": args.probe_order,
        "cost_basis": "declared proxy flops; not measured processor instructions",
        "source_hashes": {
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
            for p in (
                "demo/cognitive_slice.py",
                "src/brainos/app/continuation.py",
                "src/brainos/cognition/activities.py",
                "src/brainos/cognition/concepts.py",
                "src/brainos/kernel/governance.py",
                "src/brainos/kernel/proposals.py",
            )
        },
        "rows": rows,
        "restart_equal": True,
        "raw_superiority": all(
            next(
                r["after"]
                for r in rows
                if r["seed"] == seed and r["arm"] == "concept" and not r["null"]
            )
            > next(
                r["after"]
                for r in rows
                if r["seed"] == seed and r["arm"] == "raw" and not r["null"]
            )
            for seed in (17201, 17202, 17203)
        ),
    }
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "worlds": len(rows),
                "restart_equal": True,
                "raw_superiority": report["raw_superiority"],
            }
        )
    )


if __name__ == "__main__":
    main()
