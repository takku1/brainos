"""Discovery-to-competence comparison on a signature cyber stream (doc 126).

Cyber wiring for ``brainos.ecology.competence_adapter``. Each telemetry
context carries an observable descriptor signature (sensor profile, site,
vendor) and an opaque handle. A hidden mechanism family decides how the four
telemetry channels map to incident risk. The learner never sees the family,
the mapping from signature to family, or the evaluator's streams.

World kinds:

- ``structured``: the sensor profile determines the family (two profiles per
  family, a hidden per-world permutation). Site and vendor are distractors.
- ``null``: the family is drawn per context, independent of the signature.
- ``conjunctive``: the family is (sensor class + vendor class) mod 3. Every
  sensor value and every vendor value then sees all three families equally
  often, so no single attribute's outcome profile separates them; marginal
  per-attribute discovery cannot find the distinction (a stated boundary).

Evaluation contexts are drawn with fresh handles from a private stream. The
``unseen`` split uses composite signatures that never occur in training; every
attribute value in them does. The ``seen`` split uses training signatures.

Arms (all start from the same warm Forest, except RAW-M, and all draw on one
finite continuation budget until the next cycle can no longer be afforded):

- ``adapt``: adapter, concept keying, curriculum stage.
- ``adapt-route``: adapter, concept keying, route stage (training native).
- ``raw-key``: adapter machinery keyed on the exact signature (tabular).
- ``raw-forest``: native Forest continuation; deploys by handle, so unseen
  handles fall back to the globally best cell.
- ``raw-model``: one shared TinyNet over telemetry plus one-hot signature
  features, trained on the same stream with the warm-up plus continuation
  budget (the conventional multi-task control of doc 99).

Run ``python demo/discovery_competence.py --help``. Reports refuse to
overwrite an existing file.
"""
import argparse
import hashlib
import json
import math
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

from brainos.app.continuation import LogicalClock
from brainos.app.runtime import Runtime
from brainos.cognition.concepts import ConceptRefiner
from brainos.ecology.competence_adapter import CompetenceAdapter
from brainos.ecology.forest import Forest
from brainos.ecology.nets import TinyNet
from brainos.ecology.seasons import g1, g2, interact
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed

__all__ = ["SignatureCyber", "CONFIG", "ENGINEERING_SEEDS", "EVALUATION_SEEDS",
           "run_world", "summarize"]

ATTRIBUTES = (("sensor", 6), ("site", 4), ("vendor", 3))
# family -> weights on (g1(x0,x1), g2(x2,x3), interaction): identity-led,
# host-led, and an inverted mixture, so one cell cannot serve all three.
FAMILIES = {"A": (1.0, 0.2, 0.1), "B": (0.2, 1.0, 0.1), "C": (-0.6, 0.6, -0.1)}
FAMILY_IDS = ("A", "B", "C")
KINDS = ("structured", "null", "conjunctive")
# Runnable arms. "raw-key" also yields the "raw-factored" deployment policy
# evaluated on the same trained Forest (identical training, different
# fallback for unseen signatures).
ARMS = ("adapt", "adapt-route", "raw-key", "raw-forest", "raw-model",
        "raw-model-sgd")
# New engineering arm is opt-in; frozen CONFIG/ARMS and doc126 runs keep
# their original meaning. No evaluation seed is relabeled as fresh.
OPTIONAL_ARMS = ("adapt-fallback",)
REPORTED = ("adapt", "adapt-route", "raw-key", "raw-factored", "raw-forest",
            "raw-model", "raw-model-sgd")
# Preregistered primary contrasts: the adapter must beat every one of these.
PRIMARY_RAW = ("raw-forest", "raw-key", "raw-factored", "raw-model-sgd")
RAW_MODELS = {"raw-model": "raw_model", "raw-model-sgd": "raw_sgd"}

# Calibrated on ENGINEERING_SEEDS only, then frozen in doc 126 before any
# evaluation seed ran. Changing any value invalidates the preregistration.
CONFIG = {
    "n_nets": 4, "hidden": 6, "epochs": 6, "lr": 0.05,
    "n_samples": 240, "noise": 0.05, "jitter": 0.1,
    "warmup_cycles": 40, "continuation_flops": 10_000_000,
    "eval_per_unseen_key": 2, "eval_seen_contexts": 36, "eval_samples": 100,
    "refine_every": 16, "complexity_cost": 0.01, "min_samples": 24,
    "max_samples": 1024, "memory": 256, "route_cost": 8,
    # Shared model, full-batch descent (the cells' optimizer).
    "raw_model_hidden": 6, "raw_model_epochs": 6, "raw_model_lr": 0.2,
    "raw_model_batch": 240,
    # Shared model, minibatch descent (a stronger optimizer than the cells').
    "raw_sgd_hidden": 6, "raw_sgd_epochs": 1, "raw_sgd_lr": 0.1,
    "raw_sgd_batch": 16,
}
ENGINEERING_SEEDS = (12690, 12691, 12692)
EVALUATION_SEEDS = tuple(range(12600, 12610))


def _eff(*parts):
    return int(hashlib.sha256(repr(parts).encode()).hexdigest(), 16) % (2 ** 31)


def config_digest(config=CONFIG):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]


class SignatureCyber:
    """Telemetry contexts with observable signatures and hidden families."""

    def __init__(self, world_seed, kind="structured", config=CONFIG):
        if kind not in KINDS:
            raise ValueError("unknown world kind")
        self.seed, self.kind, self.config = world_seed, kind, dict(config)
        rng = random.Random(_eff("dc126-world", world_seed, kind))
        sensors = list(range(ATTRIBUTES[0][1]))
        rng.shuffle(sensors)
        self._sensor_family = {v: FAMILY_IDS[i // 2] for i, v in enumerate(sensors)}
        vendors = list(range(ATTRIBUTES[2][1]))
        rng.shuffle(vendors)
        self._vendor_class = {v: i for i, v in enumerate(vendors)}
        names = [a for a, _ in ATTRIBUTES]
        combos = [dict(zip(names, (s, t, v)))
                  for s in range(ATTRIBUTES[0][1])
                  for t in range(ATTRIBUTES[1][1])
                  for v in range(ATTRIBUTES[2][1])]
        while True:
            rng.shuffle(combos)
            half = len(combos) // 2
            train, held = combos[:half], combos[half:]
            if all({c[a] for c in part} == set(range(n))
                   for part in (train, held) for a, n in ATTRIBUTES):
                break
        self.train_signatures = [dict(c) for c in train]
        self.unseen_signatures = [dict(c) for c in held]

    # -- hidden truth (evaluator side only) --------------------------------
    def family(self, signature, stream, index):
        if self.kind == "structured":
            return self._sensor_family[signature["sensor"]]
        if self.kind == "conjunctive":
            base = FAMILY_IDS.index(self._sensor_family[signature["sensor"]])
            return FAMILY_IDS[(base + self._vendor_class[signature["vendor"]]) % 3]
        return FAMILY_IDS[random.Random(
            _eff("dc126-null-family", self.seed, stream, index)).randrange(3)]

    def _context(self, signature, stream, index, n):
        fam = self.family(signature, stream, index)
        rng = random.Random(_eff("dc126-context", self.seed, self.kind, stream, index))
        j = self.config["jitter"]
        a, b, c = (w + rng.uniform(-j, j) for w in FAMILIES[fam])
        data = []
        for _ in range(n):
            x = [rng.uniform(-1.0, 1.0) for _ in range(4)]
            y = (a * g1(x[0], x[1]) + b * g2(x[2], x[3]) + c * interact(*x) * 10
                 + rng.gauss(0.0, self.config["noise"]))
            data.append((x, y))
        return fam, data

    # -- learner-visible streams -------------------------------------------
    def train_context(self, index):
        """Context ``index`` of the shared training stream."""
        rng = random.Random(_eff("dc126-train-pick", self.seed, self.kind, index))
        sig = dict(self.train_signatures[rng.randrange(len(self.train_signatures))])
        _, data = self._context(sig, "train", index, self.config["n_samples"])
        k = int(len(data) * 0.7)
        return "ctx-%d" % index, sig, data[:k], data[k:]

    # -- private evaluation streams ----------------------------------------
    def eval_contexts(self, split):
        if split == "unseen":
            sigs = [dict(s) for s in self.unseen_signatures
                    for _ in range(self.config["eval_per_unseen_key"])]
        elif split == "seen":
            rng = random.Random(_eff("dc126-eval-seen", self.seed, self.kind))
            sigs = [dict(rng.choice(self.train_signatures))
                    for _ in range(self.config["eval_seen_contexts"])]
        else:
            raise ValueError("unknown split")
        out = []
        for i, sig in enumerate(sigs):
            fam, data = self._context(sig, "eval-" + split, i,
                                      self.config["eval_samples"])
            out.append({"handle": "eval-%s-%d" % (split, i), "sig": sig,
                        "family": fam, "data": data})
        return out


# -- arms --------------------------------------------------------------------
def _open_forest(path, world_seed, config):
    rt = Runtime(path, clock=LogicalClock(),
                 capacity={"flops": config["continuation_flops"] * 4})
    warm = rt.budgets.create(rt.principal, {"flops": config["continuation_flops"]})
    measure = rt.budgets.create(rt.principal, {"flops": 10 ** 9})
    forest = Forest(rt.store, rt.authority, rt.budgets, warm, rt.principal,
                    seed=_eff("dc126-forest", world_seed) % 10_000,
                    n_nets=config["n_nets"], hidden=config["hidden"],
                    arm="F0", epochs_per_slot=config["epochs"], lr=config["lr"],
                    edge_mode="none", clock=rt.clock, measure_bid=measure)
    return rt, forest, warm, measure


def _spent(store, bid):
    return int(store.get("budget", bid)["spent"].get("flops", 0))


def _available(store, bid):
    return int(store.get("budget", bid)["available"].get("flops", 0))


def _slot_cost(forest, n_train):
    return forest.epochs * n_train * max(n.n_params() for n in forest.nets)


def _features(x, sig):
    out = list(x)
    for name, n in ATTRIBUTES:
        out += [1.0 if sig[name] == v else 0.0 for v in range(n)]
    return out


def _mse_net(net, data):
    return net.evaluate(data)["mse"]


def _ari(truth, found):
    n = len(truth)
    if n < 2:
        return None

    def c2(k):
        return k * (k - 1) / 2

    pairs, rows, cols = {}, {}, {}
    for t, f in zip(truth, found):
        pairs[(t, f)] = pairs.get((t, f), 0) + 1
        rows[t] = rows.get(t, 0) + 1
        cols[f] = cols.get(f, 0) + 1
    index = sum(c2(v) for v in pairs.values())
    a = sum(c2(v) for v in rows.values())
    b = sum(c2(v) for v in cols.values())
    expected = a * b / c2(n)
    top = (a + b) / 2
    return 1.0 if top == expected else (index - expected) / (top - expected)


def _run_forest_arm(arm, world, config, workdir):
    rt, forest, warm, measure = _open_forest(Path(workdir) / (arm + ".db"),
                                             world.seed, config)
    try:
        index = 0
        for _ in range(config["warmup_cycles"]):
            handle, _, train, probe = world.train_context(index)
            forest.run_custom_cycle(train, probe, regime=handle)
            index += 1
        warm_digest = hashlib.sha256(json.dumps(
            [n.snapshot() for n in forest.nets], sort_keys=True).encode()).hexdigest()[:16]
        warm_spent = _spent(rt.store, warm)
        cont = rt.budgets.create(rt.principal, {"flops": config["continuation_flops"]})
        forest.budget_id = cont
        adapter = None
        if arm != "raw-forest":
            stage = "route" if arm == "adapt-route" else "curriculum"
            keying = "raw" if arm == "raw-key" else "concepts"
            refiner = ConceptRefiner(
                complexity_cost=config["complexity_cost"],
                min_samples=config["min_samples"],
                max_samples=config["max_samples"]) if keying == "concepts" else None
            adapter = CompetenceAdapter(
                forest, stage=stage, keying=keying, refiner=refiner,
                refine_every=config["refine_every"], memory=config["memory"],
                route_cost=config["route_cost"], raw_fallback=arm == "adapt-fallback")
        cycles = 0
        slots = max(1, len(forest.nets) // 2)
        while True:
            handle, sig, train, probe = world.train_context(index)
            n_trainees = 1 if adapter is not None and adapter.at_least("curriculum") else slots
            bound = n_trainees * _slot_cost(forest, len(train))
            if adapter is not None:
                bound += adapter.cycle_bound(sig, len(probe))
            if _available(rt.store, cont) < bound:
                break
            trainees = None
            if adapter is not None:
                adapter.observe(sig, probe)
                trainees = adapter.trainees(sig)
            forest.run_custom_cycle(train, probe, regime=handle, trainees=trainees)
            index += 1
            cycles += 1
        result = {"arm": arm, "cycles": cycles, "contexts_seen": index,
                  "warm_digest": warm_digest, "warm_spent": warm_spent,
                  "continuation_spent": _spent(rt.store, cont),
                  "measure_spent": _spent(rt.store, measure),
                  "train_charged": dict(forest.charged),
                  "adapter_charged": dict(adapter.charged) if adapter else {},
                  "audit_balanced": rt.budgets.audit(cont)["balanced"],
                  "slot_counts": dict(forest.slot_counts)}
        # Deployment: label-blind choice from the signature (or handle).
        # Deployment routing charges are taken from a separate evaluation
        # budget so they never change the matched continuation budget.
        evaluation = rt.budgets.create(rt.principal, {"flops": 10 ** 9})
        if adapter is not None:
            adapter.budget_id = evaluation
        policies = {arm: "global"}
        if arm == "raw-key":
            policies["raw-factored"] = "factored"
        if adapter is not None:
            readout = adapter.readout()
            extra = {}
            if adapter.refiner is not None:
                truth = [world.family({"sensor": s, "site": 0, "vendor": 0}, "probe", 0)
                         for s in range(ATTRIBUTES[0][1])]
                found = [adapter.refiner.concept_of("sensor", s) or "none"
                         for s in range(ATTRIBUTES[0][1])]
                extra = {"sensor_ari": (_ari(truth, found)
                                        if world.kind == "structured" else None),
                         "sensor_concepts": len(set(found))}
        out = {}
        for name, fallback in policies.items():
            row = dict(result, arm=name, deploy_fallback=fallback)
            for split in ("unseen", "seen"):
                losses, oracle, choices = [], [], []
                for ctx in world.eval_contexts(split):
                    nid = (adapter.deploy_choice(ctx["sig"], fallback=fallback)
                           if adapter is not None
                           else forest.deploy_choice(ctx["handle"]))
                    choices.append(nid)
                    losses.append(_mse_net(forest.by_id[nid], ctx["data"]))
                    oracle.append(min(_mse_net(n, ctx["data"]) for n in forest.nets))
                row[split] = {"mse": sum(losses) / len(losses),
                              "oracle_mse": sum(oracle) / len(oracle),
                              "distinct_choices": len(set(choices)), "n": len(losses)}
            if adapter is not None:
                row["adapter"] = readout
                row.update(extra)
            out[name] = row
        out[arm]["evaluation_spent"] = _spent(rt.store, evaluation)
        return out
    finally:
        rt.close()


def _run_raw_model(arm, world, config, workdir, budget):
    prefix = RAW_MODELS[arm]
    rt = Runtime(Path(workdir) / (arm + ".db"), clock=LogicalClock(),
                 capacity={"flops": budget * 2})
    try:
        bid = rt.budgets.create(rt.principal, {"flops": budget})
        n_in = 4 + sum(n for _, n in ATTRIBUTES)
        net = TinyNet("shared", n_in, config[prefix + "_hidden"],
                      _eff("dc126-raw-model", world.seed) % 10_000)
        epochs, lr = config[prefix + "_epochs"], config[prefix + "_lr"]
        batch = config[prefix + "_batch"]
        index, cycles = 0, 0
        while True:
            _, sig, train, probe = world.train_context(index)
            # The shared model trains on the whole block (train and probe):
            # it needs no held probe, so it gets 43% more labelled data per
            # context than a Forest cell. Deliberately favours the control.
            data = [(_features(x, sig), y) for x, y in train + probe]
            cost = epochs * len(data) * net.n_params()
            if _available(rt.store, bid) < cost:
                break
            snap = net.snapshot()

            def fit(data=data, index=index):
                # batch < len(data) is minibatch descent: the same
                # per-sample flops as full batch with more updates per flop.
                order = random.Random(_eff("dc126-raw-order", world.seed, index))
                for _ in range(epochs):
                    rows = list(data)
                    order.shuffle(rows)
                    for start in range(0, len(rows), batch):
                        net.train(rows[start:start + batch], 1, lr)

            try:
                governed(rt.store, rt.budgets, rt.authority, rt.principal, bid,
                         kind="task", target=arm, operation="train",
                         cap={"flops": cost}, fail_cost={"flops": cost},
                         do=fit, journal=("raw-model-trained", {"context": index}))
            except Refused:
                net.restore(snap)
                break
            index += 1
            cycles += 1
        result = {"arm": arm, "cycles": cycles, "contexts_seen": index,
                  "continuation_spent": _spent(rt.store, bid), "budget": budget,
                  "audit_balanced": rt.budgets.audit(bid)["balanced"]}
        for split in ("unseen", "seen"):
            losses = []
            for ctx in world.eval_contexts(split):
                feats = [(_features(x, ctx["sig"]), y) for x, y in ctx["data"]]
                losses.append(_mse_net(net, feats))
            result[split] = {"mse": sum(losses) / len(losses), "n": len(losses)}
        return result
    finally:
        rt.close()


def run_world(world_seed, kind, config=CONFIG, arms=ARMS):
    """Run every requested arm on one world; return per-arm results."""
    world = SignatureCyber(world_seed, kind, config)
    workdir = Path(tempfile.mkdtemp(prefix="bos-dc126-"))
    started = time.perf_counter()
    try:
        out = {}
        for arm in arms:
            if arm not in RAW_MODELS:
                out.update(_run_forest_arm(arm, world, config, workdir))
        if any(arm in RAW_MODELS for arm in arms):
            warm = next((r["warm_spent"] for r in out.values()), None)
            if warm is None:
                warm = _run_forest_arm("raw-forest", world, config,
                                       workdir)["raw-forest"]["warm_spent"]
            for arm in arms:
                if arm in RAW_MODELS:
                    out[arm] = _run_raw_model(arm, world, config, workdir,
                                              warm + config["continuation_flops"])
        digests = {r["warm_digest"] for r in out.values() if "warm_digest" in r}
        if len(digests) > 1:
            raise RuntimeError("forest arms did not share one warm start")
        return {"seed": world_seed, "kind": kind, "arms": out,
                "elapsed_s": round(time.perf_counter() - started, 2)}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


# -- analysis ----------------------------------------------------------------
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
       8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 14: 2.145, 19: 2.093}


def _interval(diffs, resamples=10_000, seed=126):
    n = len(diffs)
    mean = sum(diffs) / n
    if n < 2:
        return {"n": n, "mean": mean, "t95": None, "boot95": None}
    sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1))
    half = T95.get(n - 1, 1.96) * sd / math.sqrt(n)
    rng = random.Random(seed)
    boots = sorted(sum(rng.choice(diffs) for _ in range(n)) / n
                   for _ in range(resamples))
    return {"n": n, "mean": mean, "sd": sd,
            "t95": [mean - half, mean + half],
            "boot95": [boots[int(0.025 * resamples)], boots[int(0.975 * resamples) - 1]]}


def summarize(runs, focus="adapt"):
    """Per kind and split: arm means, paired focus-minus-arm differences."""
    out = {}
    for kind in sorted({r["kind"] for r in runs}):
        rows = [r for r in runs if r["kind"] == kind]
        kind_out = {}
        for split in ("unseen", "seen"):
            means = {}
            for arm in rows[0]["arms"]:
                vals = [r["arms"][arm][split]["mse"] for r in rows]
                means[arm] = sum(vals) / len(vals)
            contrasts = {}
            for arm in rows[0]["arms"]:
                if arm == focus or focus not in rows[0]["arms"]:
                    continue
                diffs = [r["arms"][focus][split]["mse"] - r["arms"][arm][split]["mse"]
                         for r in rows]
                rel = [(r["arms"][focus][split]["mse"] - r["arms"][arm][split]["mse"])
                       / r["arms"][arm][split]["mse"] for r in rows]
                contrasts[arm] = {"diff": _interval(diffs),
                                  "relative": _interval(rel),
                                  "focus_better_seeds": sum(d < 0 for d in diffs)}
            kind_out[split] = {"mean_mse": means, "contrasts": contrasts}
        kind_out["seeds"] = [r["seed"] for r in rows]
        out[kind] = kind_out
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seeds", choices=("engineering", "evaluation"), required=True)
    p.add_argument("--kinds", default=",".join(KINDS))
    p.add_argument("--arms", default=",".join(ARMS))
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    out = Path(args.out)
    if out.exists():
        raise SystemExit("refusing to overwrite " + str(out))
    seeds = ENGINEERING_SEEDS if args.seeds == "engineering" else EVALUATION_SEEDS
    kinds = [k for k in args.kinds.split(",") if k]
    arms = tuple(a for a in args.arms.split(",") if a)
    if set(arms) - set(ARMS + OPTIONAL_ARMS):
        raise SystemExit("unknown arm")
    runs = []
    for kind in kinds:
        for seed in seeds:
            run = run_world(seed, kind, CONFIG, arms)
            runs.append(run)
            print(kind, seed, run["elapsed_s"], "s",
                  {a: round(v["unseen"]["mse"], 4) for a, v in run["arms"].items()},
                  flush=True)
    protocol = ("docs/current/131-competence-fallback.md" if "adapt-fallback" in arms
                else "docs/current/126-discovery-to-competence.md")
    report = {"protocol": protocol,
              "config": CONFIG, "config_digest": config_digest(),
              "source_hashes": {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in (Path(__file__), Path(__file__).resolve().parents[1]
                                             / "src/brainos/ecology/competence_adapter.py")},
              "seed_set": args.seeds, "seeds": list(seeds), "kinds": kinds,
              "arms": list(arms), "runs": runs, "summary": summarize(runs)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, sort_keys=True))
    print("wrote", out, "config", config_digest())
    return report


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
