"""S6 scientific qualification harness (doc 144). Arms x families x instances.

Arms (identical views and prices; the evaluator alone sees truth):
  reader      zero-probe schema+documentation reader (translated formal specs)
  structural  G1 behavioural inquiry, no declarations, no model
  adaptive    declarations + verification-weighted inquiry, no model
  semantic    adaptive + bounded verified expression proposals (local model)
  llm         direct model labelling of every decision, no retention
  cache       exact-match answers from as many random probes as structural,
              plus logged telemetry; abstains otherwise
  oracle      evaluator ground truth (learnability reference, not deployable)

Related encounters: each family's instances in order; ``retained`` reuses the
previous instance's adaptive skill as verified-again candidates.
Change families: after evaluation, the skill operates real writes; the
environment changes; contradiction triggers re-acquisition (``adapted``).

Usage:
  python tools/s6_qualification.py --split development [--arms ...] [--json out]
  python tools/s6_qualification.py --split heldout ...   (only after freeze)
"""
import argparse
import json
import os
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from brainos.kernel.contracts import Refused, encode  # noqa: E402
from demo import behavioral_development as D  # noqa: E402
from demo import behavioral_inquiry as B  # noqa: E402
from demo import behavioral_families as F  # noqa: E402
from demo.relational_development import observe  # noqa: E402

# V1 (frozen at 33666fb, results 768a84f) is reproduced by checking out that
# commit; this tree's code is V2 and is verified against the V2 manifest.
FROZEN = ROOT / "experiments" / "S6_PROTOCOL_V2.sha256"
ARMS = ("reader", "structural", "adaptive", "semantic", "llm", "cache", "oracle")


def _provider():
    from brainos.capabilities.ollama import OllamaLocal
    frozen = json.loads((ROOT / "experiments" / "semantic_provider_pin.json").read_text())
    transport = OllamaLocal(frozen["identity"]["endpoint"])
    pin, _ = transport.inspect(frozen["identity"]["model"])
    if pin != frozen["identity"]:
        raise Refused("installed provider differs from the engineering pin")
    return pin, transport


def _resources(c, started):
    rt = c["runtime"]
    store = rt.store
    budget = store.get("budget", rt.budget_id)
    views = {}
    for r in store.find("instrument-receipt"):
        if r["operation"] == "observe":
            v = r["result"]["config"]["id"]
            views[v] = views.get(v, 0) + 1
    tokens = dict(calls=0, prompt=0, output=0, duration_ns=0)
    for a in store.find("semantic-attempt"):
        usage = (a.get("reply") or {}).get("usage") or {}
        tokens["calls"] += 1
        tokens["prompt"] += usage.get("prompt_tokens", 0)
        tokens["output"] += usage.get("output_tokens", 0)
        tokens["duration_ns"] += usage.get("total_duration_ns", 0)
    unknown = len(store.find("governed-job", status="unknown"))
    return dict(declared_flops=budget["spent"].get("flops", 0), views=views,
                probes=views.get("probe", 0), semantic=tokens, wall_s=round(time.time() - started, 3),
                interrupted_attempts=unknown)


def _learner_data(c, prefix):
    rec = D.read_views(c, prefix)
    store = c["runtime"].store
    get = lambda k: store.get("instrument-receipt", k)["result"]["data"] if k else None
    return dict(catalog=get(rec["catalog"]), schema=get(rec["schema"]), docs=get(rec["docs"]),
                registry=(get(rec["registry"]) or {}).get("registered"))


def _expr_predictor(expr, data):
    cand = dict(payload={"expr": expr})
    return lambda r: B.predict(cand, dict(catalog=data["catalog"], row=r, registry=data["registry"]))


def _skill_predictor(skill, catalog, registry):
    return lambda r: B.skill_predict(skill, catalog, registry, r)


# ------------------------------------------------------------------- arms
def arm_reader(c, ctx):
    data = _learner_data(c, "reader")
    entities, target, source = B.roles(data["catalog"])
    cols, refc = entities[target]["columns"], entities[source]["columns"]
    formals = ([data["schema"]["constraints"]] if data["schema"]["constraints"] else []) + \
        [d["formal"] for d in data["docs"]["documents"]]
    exprs = [e for e in (B.translate(f, cols, source, refc) for f in formals) if e is not None]
    expr = {"and": exprs[:6]} if len(exprs) > 1 else exprs[0] if exprs else {"true": True}
    return _expr_predictor(expr, data), dict(rules=1, storage_bytes=len(encode(expr)),
                                             translated=len(exprs), formals=len(formals))


def _acquired(c, ctx, **kw):
    out = D.acquire(c, **kw)
    catalog, registry = D.learner_view(c)
    ctx["skill"] = out["skill"]
    ctx["probes_used"] = len(out["trace"])
    deficiency = out.get("deficiency")
    meta = dict(status=out["status"], probes=len(out["trace"]), semantic_rounds=out["semantic_rounds"],
                deficiency=deficiency and dict(kind=deficiency["kind"],
                                               evidence=len(deficiency["evidence"]["contradictions"])
                                               + bool(deficiency["evidence"]["emptied_by"]),
                                               observations=deficiency["evidence"]["observations"]),
                hypotheses=out["encounter"]["hypotheses"], informed=out["encounter"]["informed"],
                rules=len(out["skill"]["rules"]) if out["skill"] else 0,
                storage_bytes=len(encode(out["skill"])) if out["skill"] else 0,
                origins=_origins(c, out["skill"]))
    return _skill_predictor(out["skill"], catalog, registry), meta


def _origins(c, skill):
    if not skill:
        return {}
    kinds = {}
    for r in skill["rules"]:
        k = "g1" if "g1" in r["payload"] else "expr"
        kinds[k] = kinds.get(k, 0) + 1
    return kinds


def arm_structural(c, ctx):
    return _acquired(c, ctx, declarations=False)


def arm_adaptive(c, ctx):
    return _acquired(c, ctx, retained=ctx.get("retained"))


def arm_semantic(c, ctx):
    return _acquired(c, ctx, semantic=True)


def arm_cache(c, ctx):
    data = _learner_data(c, "cache")
    store = c["runtime"].store
    k = ctx.get("matched_probes", 0)
    rows = B.decision_rows(data["catalog"])
    random.Random(encode(["cache", ctx["family"], ctx["seed"]])).shuffle(rows)
    memory = {}
    tele = observe(c, "telemetry", "cache:telemetry")
    for a in store.get("instrument-receipt", tele)["result"]["data"]["attempts"]:
        memory[encode(a["row"])] = a["accepted"]
    for i, r in enumerate(rows[:k]):
        rec = observe(c, "probe", "cache:probe:%d" % i, dict(row=r))
        memory[encode(r)] = store.get("instrument-receipt", rec)["result"]["data"]["accepted"]
    return (lambda r: memory.get(encode(r))), dict(rules=len(memory),
                                                    storage_bytes=len(encode(sorted(memory.items()))))


def arm_llm(c, ctx):
    """Direct model labelling: borrowed intelligence, nothing retained."""
    from brainos.capabilities.semantic import SemanticProposer
    data = _learner_data(c, "llm")
    store = c["runtime"].store
    tele = store.get("instrument-receipt", observe(c, "telemetry", "llm:telemetry"))["result"]["data"]
    rt = c["runtime"]
    proposer = SemanticProposer(rt, ctx["transport"], ctx["pin"], target="s6-llm-direct",
                                access=lambda: True, max_output_tokens=1024)
    entities, target, source = B.roles(data["catalog"])
    context = dict(source_rows=entities[source]["rows"][:8], target_rows=entities[target]["rows"][:8],
                   registry=data["registry"], schema=data["schema"]["constraints"],
                   docs=[(d["text"], d["formal"]) for d in data["docs"]["documents"]][:3],
                   logged=[[a["row"], a["accepted"]] for a in tele["attempts"]][:10])
    answers = {}
    rows = ctx["rows"]
    system = ('You predict whether an application accepts writing a row of two values '
              '(null allowed). Use the context. Reply with one proposal, kind "relationship", '
              'payload {"labels":[...]} giving true, false or null (unsure) for each row in order.')
    for start in range(0, len(rows), 24):
        chunk = rows[start:start + 24]
        user = encode(dict(context=context, rows=chunk))
        if len((system + user).encode()) > 4096:
            context["logged"] = context["logged"][:4]
            user = encode(dict(context=context, rows=chunk))
        try:
            result = proposer.propose("llm:%d" % start, system=system, user=user)
            labels = result["proposals"][0]["payload"].get("labels") if result.get("proposals") else None
        except (Refused, KeyError, IndexError, TypeError):
            labels = None
        for i, r in enumerate(chunk):
            v = labels[i] if isinstance(labels, list) and i < len(labels) else None
            answers[encode(r)] = v if type(v) is bool else None
    proposer.disable()
    return (lambda r: answers.get(encode(r))), dict(rules=0, storage_bytes=0)


def arm_oracle(c, ctx):
    return c["estate"].oracle, dict(rules=0, storage_bytes=0)


ARM_FUNCS = dict(reader=arm_reader, structural=arm_structural, adaptive=arm_adaptive,
                 semantic=arm_semantic, llm=arm_llm, cache=arm_cache, oracle=arm_oracle)


# ------------------------------------------------------------------- runs
def run_one(arm, spec, seed, ctx, workdir, label=None):
    path = os.path.join(workdir, "%s-%s-%d.db" % (label or arm, spec["family"], seed))
    pin = ctx.get("pin") if arm == "semantic" else None
    c = D.open_behavioral(path, spec, seed, pin=pin, transport=ctx.get("transport") if pin else None)
    started = time.time()
    try:
        rows = c["estate"].evaluation_rows()
        ctx = dict(ctx, family=spec["family"], seed=seed, rows=rows)
        predictor, meta = ARM_FUNCS[arm](c, ctx)
        if arm in ("structural", "adaptive", "semantic"):
            D.close(c)
        result = D.evaluate(c, predictor, rows, key="evaluate")
        record = dict(arm=arm, family=spec["family"], seed=seed,
                      representation=spec.get("representation"), **meta,
                      **{k: result[k] for k in ("cases", "decided", "correct", "errors",
                                                "false_accept", "false_reject")})
        if spec.get("change") and arm in ("reader", "structural", "adaptive", "cache"):
            record["change"] = _change(c, arm, predictor, ctx)
        record["resources"] = _resources(c, started)
        if arm == "adaptive":
            ctx_skill = ctx.get("skill")
            record["_skill"] = ctx_skill
        record["_probes_used"] = ctx.get("probes_used")
        return record
    finally:
        c["runtime"].close()


def _change(c, arm, predictor, ctx):
    """Operate real writes until the environment changes, then re-measure."""
    estate = c["estate"]
    stream = [r for r in ctx["rows"] if predictor(r) is True][:6]
    for i, r in enumerate(stream[:2]):
        estate.apply("operate:%d" % i, r)
    rows = estate.evaluation_rows()
    stale = D.evaluate(c, predictor, rows, key="evaluate-after-change")
    out = dict(stale_errors=stale["errors"], stale_decided=stale["decided"], cases=stale["cases"])
    if arm == "adaptive":
        D.reopen(c)
        relearned = D.acquire(c, retained=(ctx.get("skill") or {}).get("rules") and
                              [r["payload"] for r in ctx["skill"]["rules"]], prefix="adapt:")
        D.close(c)
        catalog, registry = D.learner_view(c)
        fresh = D.evaluate(c, _skill_predictor(relearned["skill"], catalog, registry), rows,
                           key="evaluate-adapted")
        out.update(adapted_errors=fresh["errors"], adapted_decided=fresh["decided"],
                   adaptation_probes=len(relearned["trace"]))
    return out


PROTOCOL_FILES = ("demo/behavioral_estate.py", "demo/behavioral_families.py",
                  "demo/behavioral_inquiry.py", "demo/behavioral_development.py",
                  "demo/relational_inquiry.py", "tools/s6_qualification.py",
                  "docs/current/144-s6-behavioral-qualification-protocol.md",
                  "experiments/semantic_provider_pin.json")


def protocol_digests():
    import hashlib
    return {f: hashlib.sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for f in PROTOCOL_FILES}


def freeze():
    FROZEN.write_text("".join("%s  %s\n" % (h, f) for f, h in sorted(protocol_digests().items())))
    print(FROZEN.read_text())


def verify_frozen():
    """Held-out runs only against the exact frozen protocol sources."""
    if not FROZEN.exists():
        raise SystemExit("held-out evaluation requires the frozen protocol manifest")
    want = dict(reversed(line.split("  ", 1)) for line in FROZEN.read_text().splitlines() if line)
    have = protocol_digests()
    changed = sorted(f for f in PROTOCOL_FILES if want.get(f) != have[f])
    if changed:
        raise SystemExit("protocol changed since freeze: %s" % changed)


def run(split, arms, seeds_per_family=3, families=None, workdir=None):
    if split == "heldout":
        verify_frozen()
    # V2: V1 held-out families at V1 seeds are development material; held-out
    # is the new V2 families plus fresh v2-seeded instances of V1 held-out.
    specs = (F.DEVELOPMENT + F.HELDOUT) if split == "development" else (F.HELDOUT_V2 + F.HELDOUT)
    if families:
        specs = [s for s in specs if s["family"] in families]
    workdir = workdir or tempfile.mkdtemp(prefix="s6-qual-")
    ctx = {}
    if "semantic" in arms or "llm" in arms:
        ctx["pin"], ctx["transport"] = _provider()
    records = []
    for spec in specs:
        if split == "heldout":
            seeds = F.heldout_seeds(spec["family"], version="v2")
        elif spec in F.HELDOUT:
            seeds = F.heldout_seeds(spec["family"])
        else:
            seeds = list(F.DEVELOPMENT_SEEDS)
        seeds = seeds[:seeds_per_family]
        retained = None
        for seed in seeds:
            matched = None
            for arm in arms:
                local = dict(ctx, matched_probes=matched or 0)
                rec = run_one(arm, spec, seed, local, workdir)
                if arm == "structural":
                    matched = rec.get("_probes_used") or 0
                if arm == "adaptive":
                    skill = rec.pop("_skill", None)
                    if retained is not None:
                        reuse = run_one("adaptive", spec, seed, dict(ctx, retained=retained), workdir,
                                        label="retained")
                        reuse.pop("_skill", None)
                        reuse.pop("_probes_used", None)
                        reuse["arm"] = "retained"
                        reuse.pop("change", None)
                        records.append(reuse)
                        print(json.dumps(_brief(reuse)), flush=True)
                    retained = [r["payload"] for r in skill["rules"]] if skill else None
                rec.pop("_skill", None)
                rec.pop("_probes_used", None)
                records.append(rec)
                print(json.dumps(_brief(rec)), flush=True)
    return records


def _brief(r):
    keys = ("arm", "family", "seed", "representation", "status", "probes", "decided", "correct",
            "errors", "rules", "change")
    out = {k: r[k] for k in keys if k in r}
    out["flops"] = r["resources"]["declared_flops"]
    if r["resources"]["semantic"]["calls"]:
        out["tokens"] = r["resources"]["semantic"]["prompt"] + r["resources"]["semantic"]["output"]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    if len(sys.argv) > 1 and sys.argv[1] == "freeze":
        freeze()
        raise SystemExit(0)
    ap.add_argument("--split", choices=("development", "heldout"), required=True)
    ap.add_argument("--arms", default="reader,structural,adaptive,cache,oracle")
    ap.add_argument("--families")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--json")
    a = ap.parse_args()
    out = run(a.split, a.arms.split(","), a.seeds, a.families and a.families.split(","))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=str))
