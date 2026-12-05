"""Crash drills for Observatory recovery from arbitrary interruption (doc 124).

A child process runs a fresh engine, committing a recovery cut every
``cut_every`` steps, and dies by ``os._exit`` at a chosen point:

- ``put``      before the N-th record write (inside a transaction, uncommitted)
- ``event``    before the N-th journal event (inside a transaction)
- ``commit``   right after the N-th outermost COMMIT
- ``cut``      inside the N-th cut transaction, before it commits
- ``postcut``  right after the N-th cut commits (empty tail)
- ``double``   first a ``put`` kill, then a second process that recovers and
               is itself killed at a random record write (during recovery,
               the restore, its startup cut or the re-executed steps)

The child follows ``observatory_server.main()``: recover if a cut exists,
commit a cut before the first step, then run the live loop's cadence.

The parent then checks the dead store and two copies recovered
independently. Invariants (each trial must pass all that apply):

  I1 conservation: every root budget's audit is balanced after recovery
     and after every continued step
  I2 consumed money never moves back: each budget keeps its capacity;
     spent rises by exactly the started reservations recovery settled, and
     available only by reservations whose work provably never began
     (ADR 0021: phase ``reserved``, released in full)
  I3 no reservation is left HELD
  I4 pool identity: the training, measurement and runtime pools the cut
     names are resumed, never reissued (no refill)
  I5 clock: resumes at max(cut clock, last recorded step clock + 1)
  I6 journal: full hash-chain verify passes and no event was removed
  I7 common cut: right after rewind, every non-money record equals the
     store at the cut, byte for byte (checksums)
  I8 income: no step is funded twice across the whole journal
  I9 determinism: both recovered copies continue identically

Usage (from the repo root):
    python tools/recovery_drill.py run --trials 30 --seed 7 [--json out.json]
"""
import argparse
import contextlib
import hashlib
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KILLED = 77
MONEY = ("budget", "holding")
CONFIGS = {
    "live": dict(nets=1, env_name="cyber", edge_mode="dynamic"),
    "concurrent": dict(nets=3, env_name="cyber", edge_mode="dynamic",
                       activity_profile="concurrent"),
    "legacy": dict(nets=3, env_name="cyber", development="legacy",
                   growth=True, divide=True),
    "intent": dict(nets=3, env_name="intent"),
}
MODES = ("put", "event", "commit", "cut", "postcut", "double")


def _paths():
    for p in (ROOT / "demo", ROOT / "src"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))


def _engine(work, config):
    _paths()
    import observatory_server as OS
    OS.WORK, OS.DB_PATH, OS.CKPT_DIR = work, work / "live.db", work / "ck"
    e = OS.Engine(**CONFIGS[config])
    e.running = True
    return e


# ---------------------------------------------------------------- child
def child(args):
    _paths()
    from brainos.kernel.recovery import RecoveryLog
    from brainos.kernel.store import Store
    work = Path(args.work)
    counts = {"put": 0, "event": 0, "commit": 0, "cut": 0, "postcut": 0}
    mode, kill_at = args.mode, args.kill_at

    def tick(kind):
        counts[kind] += 1
        if kind == mode and counts[kind] == kill_at:
            os._exit(KILLED)

    put, event_tx, transaction = Store.put, Store._event_tx, Store.transaction
    commit_cut = RecoveryLog.commit_cut

    def hooked_put(self, kind, key, record):
        tick("put")
        return put(self, kind, key, record)

    def hooked_event(self, kind, **fields):
        if kind == "recovery-cut":
            tick("cut")
        tick("event")
        return event_tx(self, kind, **fields)

    @contextlib.contextmanager
    def hooked_transaction(self):
        outer = not self.db.in_transaction
        with transaction(self) as s:
            yield s
        if outer:
            tick("commit")

    def hooked_commit_cut(self, payload, meta):
        seq = commit_cut(self, payload, meta)
        rows = self.store.db.execute(
            "SELECT kind, id, checksum FROM records WHERE kind NOT IN (?, ?)",
            MONEY).fetchall()
        side = work / "cut_records.json"
        tmp = side.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as out:
            json.dump({"seq": seq, "records": {"%s/%s" % (k, i): c
                                               for k, i, c in rows}}, out)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, side)
        tick("postcut")
        return seq

    Store.put, Store._event_tx = hooked_put, hooked_event
    Store.transaction = hooked_transaction
    RecoveryLog.commit_cut = hooked_commit_cut

    # The startup sequence of observatory_server.main(): recover when a cut
    # exists, then always commit one before the first step.
    e = _engine(work, args.config)
    if e.recovery.cut() is not None:
        e.recovery.recover()
    e.recovery.commit()
    for _ in range(args.steps):
        e.advance()
        if e.recovery.steps % args.cut_every == 0:
            e.recovery.commit()
    print(json.dumps(counts))
    sys.stdout.flush()
    os._exit(0)     # abandon, never a clean close


def _spawn(work, config, steps, cut_every, mode, kill_at):
    cmd = [sys.executable, str(Path(__file__).resolve()), "child", str(work),
           config, str(steps), str(cut_every), mode, str(kill_at)]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if out.returncode not in (0, KILLED):
        raise RuntimeError("child failed (%d): %s" % (out.returncode,
                                                      out.stderr[-2000:]))
    return out.returncode, out.stdout


# --------------------------------------------------------------- parent
def _ledger(work):
    """Money and progress of a dead store, read without the engine."""
    db = sqlite3.connect(str(work / "live.db"))
    try:
        budgets = {i: json.loads(b) for i, b in db.execute(
            "SELECT id, body FROM records WHERE kind='budget'")}
        held = [json.loads(b) for (b,) in db.execute(
            "SELECT body FROM records WHERE kind='holding'"
            " AND json_extract(body,'$.state')='HELD'")]
        head = db.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0]
        try:
            prog = db.execute("SELECT body FROM recovery_progress").fetchone()
            cut = db.execute("SELECT seq, meta FROM recovery_cut").fetchone()
        except sqlite3.OperationalError:
            prog = cut = None
    finally:
        db.close()
    return {"budgets": budgets, "held": held, "head": head,
            "progress": json.loads(prog[0]) if prog else None,
            "cut": {"seq": cut[0], "meta": json.loads(cut[1])} if cut else None}


def _fingerprint(e):
    f = e.forest
    return hashlib.sha256(json.dumps({
        "cycle": f.cycle,
        "nets": {n.id: n.snapshot() for n in f.nets},
        "edges": sorted((k, v.state, v.version, round(v.w, 12))
                        for k, v in f.edges.items()),
        "probe": {k: (round(v, 12) if v == v else None)
                  for k, v in f.probe.items()},
        "reserves": e.treasury.reserves(),
        "clock": e._rt_clock,
        "intent": ({k: e.intent[k] for k in ("served", "demanded", "blocked")}
                   if e.intent else None),
    }, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _roots_balanced(e):
    ids = [r[0] for r in e.store.db.execute(
        "SELECT id FROM records WHERE kind='budget'"
        " AND json_extract(body,'$.parent') IS NULL")]
    return all(e.budgets.audit(i)["balanced"] for i in ids)


def _check_recovery(work, config, pre, horizon, inspect):
    """Recover ``work`` like main() does; returns (fails, facts, prints)."""
    fails, facts = [], {}
    e = _engine(work, config)
    try:
        if e.recovery.cut() is None:
            return None, {"no_cut": True}, []
        cut = e.recovery.cut()
        t0 = time.perf_counter()
        report = e.recovery.rewind()
        facts["rewind_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        if inspect:
            side = work / "cut_records.json"
            snap = json.loads(side.read_text()) if side.exists() else None
            if snap and snap["seq"] == cut["seq"]:
                now = {"%s/%s" % (k, i): c for k, i, c in e.store.db.execute(
                    "SELECT kind, id, checksum FROM records"
                    " WHERE kind NOT IN (?, ?)", MONEY)}
                if now != snap["records"]:
                    diff = set(now.items()) ^ set(snap["records"].items())
                    fails.append("I7 records differ from cut: %s"
                                 % sorted(diff)[:4])
                facts["I7"] = "checked"
            else:
                facts["I7"] = "sidecar-stale"
        t0 = time.perf_counter()
        report.update(e.recovery.restore_cut())
        facts["restore_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        facts.update(abandoned_events=report["abandoned_events"],
                     rewound=report["rewound"] + report["removed"],
                     settled=len(report["settled_holdings"]),
                     retired=len(report["retired_budgets"]),
                     conflicts=len(report["holding_conflicts"]))
        if report["holding_conflicts"]:
            fails.append("holding conflicts %s" % report["holding_conflicts"])
        if not _roots_balanced(e):
            fails.append("I1 audit unbalanced after recovery")
        settled, released = {}, {}
        for s in report["settled_holdings"]:
            for into, amount in ((settled, s["charged"]), (released, s["released"])):
                b = into.setdefault(s["budget"], {})
                for k, v in amount.items():
                    b[k] = b.get(k, 0) + v
        for bid, before in pre["budgets"].items():
            now = e.store.get("budget", bid)
            back = released.get(bid, {})
            if now["capacity"] != before["capacity"] or now["available"] != {
                    k: v + back.get(k, 0) for k, v in before["available"].items()}:
                fails.append("I2 budget %s capacity/available moved" % bid)
            want = {k: v + settled.get(bid, {}).get(k, 0)
                    for k, v in before["spent"].items()}
            if now["spent"] != want:
                fails.append("I2 budget %s spent %s want %s"
                             % (bid, now["spent"], want))
        if e.store.find("holding", state="HELD"):
            fails.append("I3 HELD holdings remain")
        meta = cut["meta"]
        if e.budget_id not in meta["budget_ids"] \
                or e.runtime.budget_id not in meta["budget_ids"] \
                or e.forest.measure_bid not in meta["budget_ids"]:
            fails.append("I4 a pool was reissued")
        prog = pre["progress"] or {}
        want_clock = max(meta["clock"], prog.get("clock", 0.0) + 1.0)
        if e._rt_clock != want_clock:
            fails.append("I5 clock %s want %s" % (e._rt_clock, want_clock))
        e.store.verify(full=True)
        if e.store.event_count() <= pre["head"]:
            fails.append("I6 journal shrank")
        prints = []
        for _ in range(horizon):
            e.advance()
            if not _roots_balanced(e):
                fails.append("I1 unbalanced at cycle %d" % e.forest.cycle)
                break
            prints.append(_fingerprint(e))
        steps = [json.loads(b).get("step") for (b,) in e.store.db.execute(
            "SELECT body FROM events WHERE body LIKE '%\"operator-sunlight\"%'")]
        steps = [s for s in steps if s is not None]
        if len(steps) != len(set(steps)):
            fails.append("I8 a step was funded twice")
        e.store.verify(full=True)
        return fails, facts, prints
    finally:
        e.store.close()


def trial(rng, config, steps, cut_every, horizon, calib, tmp):
    mode = rng.choice(MODES)
    run = tmp / "run"
    first = "put" if mode == "double" else mode
    kill_at = rng.randint(1, max(1, calib[first]))
    rc, _ = _spawn(run, config, steps, cut_every, first, kill_at)
    killed = rc == KILLED
    if mode == "double" and killed:
        rc, _ = _spawn(run, config, steps // 2, cut_every, "put",
                       rng.randint(1, max(1, calib["put"] // 2)))
    pre = _ledger(run)
    copy = tmp / "copy"
    shutil.copytree(run, copy)
    fails, facts, prints_a = _check_recovery(run, config, pre, horizon, True)
    if fails is None:
        return {"config": config, "mode": mode, "kill_at": kill_at,
                "killed": killed, "skipped": "no cut before the kill"}
    fails2, _, prints_b = _check_recovery(copy, config, pre, horizon, False)
    fails += ["(copy) " + f for f in fails2 or []]
    if prints_a != prints_b:
        fails.append("I9 recovered copies diverged")
    return {"config": config, "mode": mode, "kill_at": kill_at,
            "killed": killed, "cut_cycle": (pre["cut"] or {}).get("meta", {}).get("cycle"),
            "fails": fails, **facts}


def run(args):
    rng = random.Random(args.seed)
    configs = args.configs.split(",")
    results, calib = [], {}
    base = Path(tempfile.mkdtemp(prefix="bos-drill-"))
    try:
        for config in configs:
            rc, out = _spawn(base / ("calib-" + config), config, args.steps,
                             args.cut_every, "none", 0)
            calib[config] = json.loads(out.strip().splitlines()[-1])
            print("calibration", config, calib[config], flush=True)
        for i in range(args.trials):
            config = configs[i % len(configs)]
            tmp = base / ("t%03d" % i)
            res = trial(rng, config, args.steps, args.cut_every,
                        args.horizon, calib[config], tmp)
            shutil.rmtree(tmp, ignore_errors=True)
            results.append(res)
            print(json.dumps(res), flush=True)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    done = [r for r in results if "fails" in r]
    failed = [r for r in done if r["fails"]]
    summary = {"trials": len(results), "checked": len(done),
               "skipped": len(results) - len(done), "failed": len(failed),
               "by_mode": {m: sum(1 for r in done if r["mode"] == m)
                           for m in MODES},
               "calibration": calib}
    print(json.dumps(summary))
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary,
                                               "results": results}, indent=1))
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("child")
    c.add_argument("work")
    c.add_argument("config", choices=sorted(CONFIGS))
    c.add_argument("steps", type=int)
    c.add_argument("cut_every", type=int)
    c.add_argument("mode", choices=MODES[:-1] + ("none",))
    c.add_argument("kill_at", type=int)
    r = sub.add_parser("run")
    r.add_argument("--trials", type=int, default=30)
    r.add_argument("--seed", type=int, default=7)
    r.add_argument("--configs", default="live,legacy,intent")
    r.add_argument("--steps", type=int, default=40)
    r.add_argument("--cut-every", type=int, default=10)
    r.add_argument("--horizon", type=int, default=6)
    r.add_argument("--json")
    args = ap.parse_args()
    if args.cmd == "child":
        child(args)
    else:
        sys.exit(run(args))


if __name__ == "__main__":
    main()
