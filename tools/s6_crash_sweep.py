"""S6 driver interruption sweep: a dynamic call tree of recovery (ADR 0021).

Runs the S6 engineering pipeline (open -> acquire -> close -> qualify) once
uninterrupted, then kills a child process immediately before its Nth journal
event (the enclosing transaction rolls back), resumes through plain
``open_slice(resume=...)`` and finishes. Each kill point is labelled with the
event and driver stage it interrupted; a point fails if the resumed run does
not reach the reference outcome with clean money:

  same retained skill and acquisition trace, qualified with zero errors,
  no HELD holding, no running governed attempt, balanced audit,
  spend >= reference (interrupted attempts are paid, never refunded).

Usage: python tools/s6_crash_sweep.py [--stride N] [--json out.json]
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import traceback
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

CASES = [list(v) for v in product((None, -5, 1, 2, 3, 10, 20, 30, 99), repeat=2)]


def pipeline(path, budget=None, *, effects=False):
    from brainos.kernel.contracts import Refused, digest
    from demo.relational_development import (PROFILE, acquire, close_acquisition,
                                             observe, open_slice, qualify, run_stage,
                                             safe_apply)
    c = open_slice(path, 5, resume=budget)
    rt = c["runtime"]
    try:
        result = acquire(c)
        if rt.store.get("s6-phase", PROFILE)["phase"] == "acquiring":
            close_acquisition(c)
        qualified = qualify(c, result["skill"], CASES, key="qualified")
        q = qualified["result"]
        extra = {}
        if effects:
            # Delivery, adoption and recipient inference, then one certified write.
            sender, recipient = c["endpoints"]["learner"], c["endpoints"]["recipient"]
            message = sender.send("recipient", "representational",
                                  dict(reference=qualified["reference"]), idempotency_key="skill")
            recipient.receive()
            receipt = observe(c, "catalog", "recipient-catalog")
            run_stage(c, "adopt", dict(message=message, receipt=receipt),
                      cell="recipient", key="adopt")
            extra["predictions"] = [
                run_stage(c, "infer", dict(row=v), cell="recipient", key="evaluate:%d" % i)["prediction"]
                for i, v in enumerate(([None, 99], [1, 10], [1, 20], [2, 20], [99, 10]))]
            try:
                extra["applied"] = safe_apply(c, qualified["reference"], [2, 20], key="valid")["applied"]
            except Refused as exc:
                # Uncertain write: never repeated; recorded as unresolved.
                extra["applied"] = "uncertain: %s" % exc
            extra["writes"] = _write_count(rt)
        record = rt.store.get("budget", rt.budget_id)
        running = [j["id"] for j in rt.store.find("governed-job", status="running")]
        return dict(skill=digest(result["skill"]),
                    trace=[t["row"] for t in result["trace"]],
                    qualified=q["qualified"], errors=q["errors"],
                    live=rt.budgets.holding_counts()["live"], running=running,
                    balanced=rt.budgets.audit(rt.budget_id)["balanced"],
                    spent=record["spent"].get("flops", 0), **extra)
    finally:
        rt.close()


def behavioral_pipeline(path, budget=None, *, effects=False):
    """Doc 144 path: acquire, evaluate, operate real writes through a change,
    re-acquire, evaluate. Every stage replays from its durable receipt."""
    from brainos.kernel.contracts import Refused, digest
    from demo import behavioral_development as D
    from demo import behavioral_inquiry as B
    from demo.behavioral_families import by_name
    c = D.open_behavioral(path, by_name("d-changing"), 1001, resume=budget)
    rt, store, estate = c["runtime"], c["runtime"].store, c["estate"]
    phase = lambda: store.get("bx-phase", D.PROFILE)
    from demo.relational_development import observe
    # Replays the completed observation under its stable key: no new read.
    seen = lambda key: store.get("instrument-receipt", observe(c, "catalog", key))["result"]["data"]

    def predictor(out, prefix):
        catalog = seen(prefix + "encounter:catalog")
        return lambda r: B.skill_predict(out["skill"], catalog, None, r)
    try:
        first = D.acquire(c)
        if phase().get("round", 0) == 0:
            D.close(c)
        old = predictor(first, "")
        e1 = D.evaluate(c, old, estate.evaluation_rows, key="evaluate")
        stream = [r for r in B.decision_rows(seen("encounter:catalog")) if old(r) is True][:2]
        out = dict(skill=digest(first["skill"]), trace=[t["row"] for t in first["trace"]],
                   e1=[e1["errors"], e1["decided"]])
        try:
            for i, r in enumerate(stream):
                estate.apply("operate:%d" % i, r)
        except Refused as exc:
            out.update(applied="uncertain: %s" % exc)
        else:
            out.update(applied=True)
            e2 = D.evaluate(c, old, estate.evaluation_rows, key="evaluate-after-change")
            D.reopen(c)
            second = D.acquire(c, retained=[r["payload"] for r in first["skill"]["rules"]],
                               prefix="adapt:")
            D.close(c)
            e3 = D.evaluate(c, predictor(second, "adapt:"), estate.evaluation_rows,
                            key="evaluate-adapted")
            out.update(adapted=digest(second["skill"]), e2=[e2["errors"], e2["decided"]],
                       e3=[e3["errors"], e3["decided"]])
        record = store.get("budget", rt.budget_id)
        out.update(writes=sum(1 for _ in store.find("governed-job", operation="bx.apply",
                                                    status="completed")),
                   live=rt.budgets.holding_counts()["live"],
                   running=[j["id"] for j in store.find("governed-job", status="running")],
                   balanced=rt.budgets.audit(rt.budget_id)["balanced"],
                   spent=record["spent"].get("flops", 0))
        return out
    finally:
        rt.close()


def _write_count(rt):
    """Committed estate writes: duplicate external effects show up here."""
    return sum(1 for _ in rt.store.find("governed-job", operation="estate.apply", status="completed"))


def child(db, kill_at, effects=False):
    """Run the pipeline, dying just before journal event ``kill_at``."""
    from brainos.kernel.store import Store
    real, seen = Store._event_tx, [0]

    def dying(store, kind, **fields):
        seen[0] += 1
        if seen[0] == kill_at:
            label = open(db + ".kill", "w")
            label.write(json.dumps(dict(event=kind, stack=_stage())))
            label.close()
            os._exit(9)
        return real(store, kind, **fields)
    Store._event_tx = dying
    budget = _budget(db)
    (behavioral_pipeline if effects == "behavioral" else pipeline)(db, budget, effects=effects)
    os._exit(0)


def _stage():
    """Innermost driver frames: where in the S6 call tree the kill landed."""
    frames = [f for f in traceback.extract_stack()
              if "relational_development" in f.filename or "behavioral_" in f.filename]
    return [f.name for f in frames][-3:]


def _budget(db):
    if not Path(db).exists():
        return None
    con = sqlite3.connect(db)
    try:
        rows = con.execute("SELECT id, body FROM records WHERE kind='budget'").fetchall()
    except sqlite3.Error:
        return None
    finally:
        con.close()
    for key, body in rows:
        if "semantic_calls" in json.loads(body).get("capacity", {}):
            return key
    return None


def events(db):
    con = sqlite3.connect(db)
    try:
        return [json.loads(b)["kind"] for (b,) in con.execute("SELECT body FROM events ORDER BY seq")]
    finally:
        con.close()


def check(ref, got):
    fails = []
    if "e1" in ref:
        return check_behavioral(ref, got)
    if "writes" in ref:
        if got["writes"] > ref["writes"]:
            fails.append("duplicate external effect")
        if got["predictions"] != ref["predictions"]:
            fails.append("recipient predictions differ")
        uncertain = isinstance(got["applied"], str)
        if not uncertain and got["applied"] != ref["applied"]:
            fails.append("application outcome differs")
        if uncertain and got["writes"]:
            fails.append("uncertain write reported but a write committed")
    for field in ("skill", "trace", "qualified", "errors"):
        if got[field] != ref[field]:
            fails.append("%s differs" % field)
    if got["live"]:
        fails.append("HELD holdings remain")
    if got["running"]:
        fails.append("running governed attempts remain")
    if not got["balanced"]:
        fails.append("audit unbalanced")
    if got["spent"] < ref["spent"]:
        fails.append("spend below reference (refunded work)")
    return fails


def check_behavioral(ref, got):
    fails = []
    for field in ("skill", "trace", "e1"):
        if got[field] != ref[field]:
            fails.append("%s differs" % field)
    if got["writes"] > ref["writes"]:
        fails.append("duplicate application write")
    if isinstance(got["applied"], str):
        if got["writes"] >= ref["writes"]:
            fails.append("uncertain write reported but all writes committed")
    else:
        for field in ("adapted", "e2", "e3"):
            if got.get(field) != ref.get(field):
                fails.append("%s differs" % field)
    if got["live"]:
        fails.append("HELD holdings remain")
    if got["running"]:
        fails.append("running governed attempts remain")
    if not got["balanced"]:
        fails.append("audit unbalanced")
    if got["spent"] < ref["spent"] and not isinstance(got["applied"], str):
        fails.append("spend below reference (refunded work)")
    return fails


def sweep(stride=1, limit=None, effects=False, start=1):
    tmp = Path(tempfile.mkdtemp(prefix="s6-sweep-"))
    ref_db = str(tmp / "reference.db")
    run = behavioral_pipeline if effects == "behavioral" else pipeline
    ref = run(ref_db, effects=effects)
    total = len(events(ref_db))
    points = list(range(start, total + 1, stride))
    if limit:
        points = points[:limit]
    results = []
    for k in points:
        db = str(tmp / ("k%d.db" % k))
        done = subprocess.run([sys.executable, __file__, "child", db, str(k)]
                              + ([effects if isinstance(effects, str) else "effects"] if effects else []),
                              capture_output=True, text=True)
        kill = json.loads(Path(db + ".kill").read_text()) if Path(db + ".kill").exists() else None
        row = dict(kill_at=k, killed=done.returncode == 9, at=kill)
        if done.returncode not in (0, 9):
            row.update(fails=["child error: " + done.stderr.strip().splitlines()[-1]])
        else:
            try:
                got = run(db, _budget(db), effects=effects)
                row.update(fails=check(ref, got), extra_spent=got["spent"] - ref["spent"])
                if isinstance(got.get("applied"), str):
                    row.update(unresolved=got["applied"])
            except Exception as exc:
                row.update(fails=["resume raised %s: %s" % (type(exc).__name__, exc)])
        results.append(row)
        print(json.dumps(row), flush=True)
    failed = [r for r in results if r["fails"]]
    nodes = {}
    for r in failed:
        at = r.get("at") or {}
        node = "%s @ %s" % (at.get("event"), "/".join(at.get("stack") or []))
        nodes.setdefault(node, set()).update(r["fails"])
    summary = dict(events=total, points=len(results), failed=len(failed),
                   failing_nodes={k: sorted(v) for k, v in nodes.items()},
                   unresolved=[r["kill_at"] for r in results if r.get("unresolved")],
                   reference=dict(trace=ref["trace"], spent=ref["spent"]))
    print(json.dumps(summary, indent=1))
    return summary


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        mode = "behavioral" if "behavioral" in sys.argv[4:] else "effects" in sys.argv[4:]
        child(sys.argv[2], int(sys.argv[3]), effects=mode)
    ap = argparse.ArgumentParser()
    ap.add_argument("--stride", type=int, default=1)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--json")
    ap.add_argument("--effects", action="store_true",
                    help="extend through delivery, adoption, inference and one estate write")
    ap.add_argument("--behavioral", action="store_true",
                    help="doc 144 path: acquisition, real writes through a change, re-acquisition")
    ap.add_argument("--start", type=int, default=1)
    a = ap.parse_args()
    out = sweep(a.stride, a.limit, "behavioral" if a.behavioral else a.effects, a.start)
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
