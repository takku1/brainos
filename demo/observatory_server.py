"""BrainOS Live Developmental Observatory — demo server (stdlib only).

A continuously running window into the actual developmental ecology, not a
report on a finished run. A background thread steps a real Forest (the
slice-1b experimental engine) cycle by cycle; the browser receives a live
snapshot over SSE and sends operator interventions back over REST.

Everything displayed traces to real engine state: journaled store events,
measured edge deliveries, metered flops, held-probe MSE. Mechanisms the
engine does not implement yet (spawning, growth, retirement of nets, peer
teaching) are reported as absent, never simulated.

Demo seeds start at 1001. QUAL seeds (currently 903, 904 — read live
from seasons.QUAL_SEEDS) are refused everywhere; qual_set() is never
called, so no oracle diagnostic leaks into the view.

Usage (from repo root):
    py demo/observatory_server.py [--port 8077] [--nets 7]
    # then open http://localhost:8077 in a browser
"""
import argparse
import json
import queue
import sqlite3
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.authority import Authority  # noqa: E402
from brainos.complement import (complementarity_index, error_report,  # noqa: E402
                                pearson)
from brainos.forest import Forest  # noqa: E402
from brainos.resources import Budgets  # noqa: E402
from brainos.seasons import QUAL_SEEDS, REGIMES, SCHEDULE  # noqa: E402
from brainos.store import Store  # noqa: E402

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".observatory"
DB_PATH = WORK / "live.db"
CKPT_DIR = WORK / "checkpoints"
DEMO_SEED_START = 1001
HISTORY_CAP = 300


def _guard_seed(seed):
    if seed in QUAL_SEEDS:
        raise ValueError("QUAL seed sealed: refused in the observatory")


class Engine:
    """Owns one Forest and steps it forever. All mutation under self.lock."""

    def __init__(self, nets=7, hidden=6, capacity=8_000_000,
                 seed_start=DEMO_SEED_START):
        WORK.mkdir(parents=True, exist_ok=True)
        CKPT_DIR.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.subs = []  # SSE queues
        self.nets_n = nets
        self.hidden = hidden
        self.capacity = capacity
        self.seed_start = seed_start
        self._open_run(nets, hidden, capacity, seed_start, fresh_store=False)
        self.running = True
        self.speed = 1.0       # cycles per tick multiplier
        self.tick = 1.0        # seconds per cycle at 1x
        self.pinned = None     # pinned regime name or None (follow schedule)
        self.history = []      # per-cycle aggregates, capped
        self.competence_history = []  # per-cycle per-net probe MSE, capped
        self.gov_counts = {}     # cumulative journaled outcomes
        self.last_visit = {}     # regime -> {net: mse} at previous visit
        self.science = {}        # last computed science block
        self.manifest = {"init": self._init_record(),
                         "cycles": [], "interventions": []}
        # Fixed label-blind probe inputs for the cell inspector (no labels
        # are ever sent to the browser for these; activations only).
        _guard_seed(4242)
        train, _ = self.forest.seasons.train_block("stationary", 4242)
        self.cell_samples = [x for x, _ in train[:6]]

    def _init_record(self):
        return {"nets": self.nets_n, "hidden": self.hidden,
                "capacity": self.capacity, "seed_start": self.seed_start}

    def _open_run(self, nets, hidden, capacity, seed_start, fresh_store,
                  measure_bid=None):
        if fresh_store and DB_PATH.exists():
            DB_PATH.unlink()
            lock = DB_PATH.with_suffix(".db.lock")
            if lock.exists():
                lock.unlink()
        _guard_seed(seed_start)
        self.store = Store(str(DB_PATH))
        self.auth = Authority(self.store)
        self.budgets = Budgets(self.store)
        self.budget_id = self.budgets.create("operator", {"flops": capacity})
        self.spent_base = 0
        self.forest = Forest(self.store, self.auth, self.budgets,
                             self.budget_id, "operator", seed=seed_start,
                             n_nets=nets, hidden=hidden, arm="F-E",
                             edge_mode="learned", measure_bid=measure_bid)
        row = self.store.db.execute("SELECT MAX(seq) FROM events").fetchone()
        self.last_seq = row[0] or 0

    # ---------------- main loop ----------------
    def step_one(self):
        """One developmental cycle on the real engine. Returns snapshot."""
        with self.lock:
            f = self.forest
            regime = self.pinned or f.seasons.schedule()[f.cycle % 6]
            seed = self.seed_start + f.cycle
            _guard_seed(seed)
            before_slots = dict(f.slot_counts)
            sends_before = {e.id: e.sends for e in f.edges.values()}
            f.run_cycle(regime, seed)
            trained = [nid for nid in f.by_id
                       if f.slot_counts[nid] > before_slots[nid]]
            # Competence of EVERY net on this cycle's probe (measurement
            # budget, journaled as "measured" — never silent, never
            # mixed into training spend).
            salt_used = f._regime_counts.get(regime, 1) - 1
            _, probe = f.seasons.train_block(regime, seed, salt=salt_used)
            for net in f.nets:
                f.probe[net.id] = f._eval_consult(net, probe)
                f.regime_probe.setdefault(regime, {})[net.id] = f.probe[net.id]
            self.science = self._science(regime, probe)
            self.science_cycle = f.cycle
            self.competence_history.append(
                {"cycle": f.cycle, "regime": regime,
                 "mse": {n.id: f.probe[n.id] for n in f.nets}})
            del self.competence_history[:-HISTORY_CAP]
            deliveries = {eid: e.sends - sends_before[eid]
                          for eid, e in f.edges.items()}
            self.manifest["cycles"].append(
                {"cycle": f.cycle, "regime": regime, "seed": seed})
            snap = self._snapshot(regime, trained, deliveries)
            self.history.append(snap["strip"])
            del self.history[:-HISTORY_CAP]
            self._broadcast({"type": "snapshot", "snapshot": snap})
            return snap

    # ---------------- scientific instruments ----------------
    # Every number traces to engine state on the current validation
    # probe: labels are used for SCORING only, never for selection.
    # deploy_choice() takes no targets (structural label-blindness).
    def _science(self, regime, probe):
        f = self.forest
        solo = {n.id: sum((n.predict(x) - t) ** 2 for x, t in probe)
                / max(1, len(probe)) for n in f.nets}
        best_solo = min(solo.values())
        deploy = f.deploy_routed(probe)
        deploy_ctx = f.deploy_routed(probe, regime)
        oracle = (sum(min((n.predict(x) - t) ** 2 for n in f.nets)
                      for x, t in probe) / max(1, len(probe)))
        signed = {n.id: [n.predict(x) - t for x, t in probe]
                  for n in f.nets}
        rep = error_report(signed)
        ids = list(signed)
        sq = {k: [v * v for v in vs] for k, vs in signed.items()}
        sq_pairs = [pearson(sq[a], sq[b])
                    for i, a in enumerate(ids) for b in ids[i + 1:]]
        removals = {}
        for e in f.edges.values():
            if e.state != "active":
                continue
            full = f._eval_consult(f.by_id[e.target], probe)
            cut = f._eval_consult(f.by_id[e.target], probe,
                                  stripped=frozenset([e.id]))
            removals[e.id] = {"delta": cut - full,
                              "sends": e.sends, "w": e.w}
        prev = self.last_visit.get(regime)
        cur = {n.id: solo[n.id] for n in f.nets}
        retention = ({nid: prev[nid] - cur[nid] for nid in cur}
                     if prev else {})
        self.last_visit[regime] = cur
        spent = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        cum_gain = sum(f.gains.total_gain.values())
        return {
            "competence": {n.id: {r: f.regime_probe.get(r, {}).get(n.id)
                                  for r in SCHEDULE} for n in f.nets},
            "collective": {"deploy": deploy, "deploy_ctx": deploy_ctx,
                            "best_solo": best_solo,
                            "oracle_bound_diagnostic": oracle,
                            "complementarity": complementarity_index(
                                best_solo, deploy, oracle)},
            "correlations": {
                "mean_signed": rep["mean_signed_corr"],
                "mean_sq": (sum(sq_pairs) / max(1, len(sq_pairs))),
                "pairs_signed": [
                    {"a": a, "b": b,
                     "r": rep["signed_corr"][(a, b)]}
                    for i, a in enumerate(ids) for b in ids[i + 1:]]},
            "edge_utility": removals,
            "retention": {"regime": regime, "delta_vs_last_visit": retention},
            "econ": {"gain_per_flop": {
                        n.id: f.gains.expected(n.id) for n in f.nets},
                     "cumulative_gain": cum_gain,
                     "cumulative_gain_per_flop": (
                         cum_gain / max(1, spent))},
            "governance": dict(self.gov_counts),
        }

    DEFS = {
        "competence": "held-probe MSE per net per season (lower = better). "
                      "Null = season not visited yet. Same probe split the "
                      "engine validates promotion on.",
        "deploy": "label-blind collective MSE: one validation-chosen net "
                  "scores the probe. Selection never sees probe labels.",
        "oracle_bound_diagnostic": "per-sample best net USING the answers. "
                                   "Achievability upper bound, not "
                                   "performance. Never a target.",
        "complementarity": "fraction of the oracle gap captured without "
                           "labels. 1 = routing matches oracle, 0 = no "
                           "routing gain, negative = routing hurts.",
        "mean_signed": "mean off-diagonal Pearson of SIGNED residuals. "
                       "Near 0 or negative = nets miss in different "
                       "directions (complementary). Near 1 = same mistakes.",
        "mean_sq": "mean off-diagonal Pearson of SQUARED errors. High = "
                   "nets miss on the same samples (shared difficulty).",
        "removal_delta": "cut - full MSE with this edge stripped, on the "
                         "probe. Positive = the edge currently helps. "
                         "Traffic (sends) without delta is noise, not value.",
        "retention": "previous-visit minus current probe MSE per net for "
                     "this season. Positive = retained/improved. Fresh "
                     "samples each visit: concept retention, not replay.",
        "gain_per_flop": "mean validation-loss reduction per training "
                         "flop from the GainPerCost ledger (diagnostic; "
                         "allocation still ranks rho).",
        "compute": "actual model flops (counters conserve rejected "
                   "candidates, so this can exceed budget spent). "
                   "budget_spent_train is the ledger, always within cap.",
        "rho": "exponential moving average of validation improvement per "
               "flop. Positive = helping. The 1B bug ranked its negation.",
    }

    # ---------------- journal tail ----------------
    def _tail_events(self, limit=60):
        rows = self.store.db.execute(
            "SELECT seq, body FROM events WHERE seq > ? ORDER BY seq DESC "
            "LIMIT ?", (self.last_seq, limit)).fetchall()
        if rows:
            self.last_seq = max(self.last_seq, max(r[0] for r in rows))
        out = []
        for seq, body in reversed(rows):
            try:
                rec = json.loads(body)
            except ValueError:
                continue
            rec["seq"] = seq
            out.append(rec)
            k = rec.get("kind")
            if k:
                self.gov_counts[k] = self.gov_counts.get(k, 0) + 1
        return out

    # ---------------- snapshot ----------------
    def _snapshot(self, regime, trained, deliveries):
        f = self.forest
        maxflops = max((n.flops for n in f.nets), default=1) or 1
        total = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        nets = []
        for n in f.nets:
            nets.append({
                "id": n.id, "params": n.n_params(), "flops": n.flops,
                "experience": n.experience, "gains": n.gains(),
                "mse": f.probe[n.id], "rho": f.rho[n.id],
                "slots": f.slot_counts[n.id],
                "trained": n.id in trained,
                "idle_cycles": f.cycle - 1 - f.last_trained[n.id],
                "flops_share": n.flops / max(1, total),
                "size_norm": (n.flops / maxflops) ** 0.5,
            })
        edges = []
        for e in f.edges.values():
            edges.append({
                "id": e.id, "source": e.source, "target": e.target,
                "state": e.state, "w": e.w, "a": e.a, "b": e.b,
                "sends": e.sends, "delta": deliveries.get(e.id, 0),
                "flops": e.flops, "evidence": e.evidence,
                "contrib": abs(e.w) if e.state == "active" else 0.0,
            })
        events = self._tail_events()
        promoted = sum(1 for r in events if r.get("kind") == "promoted")
        rejected = sum(1 for r in events if r.get("kind") == "held")
        mses = [n["mse"] for n in nets]
        gains_all = [g for n in nets for g in n["gains"]]
        mean_g = sum(gains_all) / max(1, len(gains_all))
        diversity = sum((g - mean_g) ** 2 for g in gains_all) / max(1, len(gains_all))
        shares = [n["flops_share"] for n in nets]
        concentration = sum(s * s for s in shares)
        spent = self.spent_base + total
        try:
            train_rec = self.budgets.store.get("budget", self.budget_id)
            budget_train = train_rec.get("spent", {}).get("flops", 0)
            meas_rec = self.budgets.store.get("budget", f.measure_bid)
            budget_measure = meas_rec.get("spent", {}).get("flops", 0)
        except Exception:
            budget_train, budget_measure = 0, 0
        metrics = {
            "avg_mse": sum(mses) / len(mses),
            "best_mse": min(mses),
            "active_edges": sum(1 for e in edges if e["state"] == "active"),
            "deliveries": sum(deliveries.values()),
            "promoted": promoted, "rejected": rejected,
            "spent": spent, "capacity": self.capacity,
            "budget_spent_train": budget_train,
            "budget_spent_measure": budget_measure,
            "compute_pct": 100.0 * spent / self.capacity,
            "diversity": diversity, "concentration": concentration,
            "total_params": sum(n["params"] for n in nets),
            "measured_flops": f.measure_flops,
        }
        strip = {"cycle": f.cycle, "regime": regime,
                 "avg_mse": metrics["avg_mse"],
                 "active": metrics["active_edges"],
                 "deliveries": metrics["deliveries"],
                 "mse": {n["id"]: n["mse"] for n in nets}}
        return {"cycle": f.cycle, "regime": regime, "running": self.running,
                "speed": self.speed, "pinned": self.pinned,
                "arm": f.arm, "seed_start": self.seed_start,
                "nets": nets, "edges": edges, "metrics": metrics,
                "events": events, "trained": trained, "strip": strip,
                "history": list(self.history),
                "science": self.science,
                "science_cycle": getattr(self, "science_cycle", None),
                "science_defs": self.DEFS,
                "competence_history": list(self.competence_history),
                "not_implemented": ["net spawning/growth/retirement",
                                    "peer teaching", "net dormancy/wake"]}

    # ---------------- operator controls ----------------
    def _op(self, kind, **fields):
        with self.store.transaction():
            self.store.event("operator-" + kind, cycle=self.forest.cycle,
                             **fields)
        self.manifest["interventions"].append(
            {"cycle": self.forest.cycle, "op": kind, "fields": fields,
             "t": time.time()})

    def control(self, op, args):
        with self.lock:
            if op == "pause":
                self.running = False
                self._op("pause")
            elif op == "resume":
                self.running = True
                self._op("resume")
            elif op == "step":
                self._op("step")
                return self.step_one()
            elif op == "speed":
                self.speed = max(0.1, min(20.0, float(args.get("v", 1))))
                self._op("speed", v=self.speed)
            elif op == "pin":
                name = args.get("regime")
                if name is not None and name not in REGIMES:
                    raise ValueError("unknown regime")
                self.pinned = name
                self._op("pin", regime=name)
            elif op == "topup":
                flops = int(args.get("flops", 1_000_000))
                if flops <= 0:
                    raise ValueError("topup must be positive")
                self.capacity += flops
                self.budget_id = self.budgets.create(
                    "operator", {"flops": flops})
                self._op("topup", flops=flops)
            elif op == "fresh":
                seed = int(args.get("seed_start", self.seed_start + 1000))
                _guard_seed(seed)
                self.seed_start = seed
                n, h, cap = self.nets_n, self.hidden, self.capacity
                self.store.close()
                self._open_run(n, h, cap, seed, fresh_store=False)
                self.history = []
                self.competence_history = []
                self.gov_counts = {}
                self.last_visit = {}
                self.science = {}
                self.manifest = {"init": self._init_record(),
                                 "cycles": [], "interventions": []}
                self._op("fresh", seed_start=seed)
            elif op == "save":
                name = str(args.get("name", "manual"))
                self._save_checkpoint(name)
                self._op("save", name=name)
            elif op == "restore":
                name = str(args.get("name", "manual"))
                self._restore_checkpoint(name)
                self._op("restore", name=name)
            elif op == "replay":
                depth = int(args.get("cycles", len(self.manifest["cycles"])))
                self._replay(depth)
                self._op("replay", cycles=depth)
            else:
                raise ValueError("unknown op")
            f = self.forest
            regime = self.pinned or f.seasons.schedule()[f.cycle % 6]
            snap = self._snapshot(regime, [], {})
            snap["history"] = list(self.history)
            snap["competence_history"] = list(self.competence_history)
            self._broadcast({"type": "snapshot", "snapshot": snap})
            return snap

    # ---------------- checkpoints (full weight snapshots) ----------------
    def _ckpt_path(self, name):
        safe = "".join(c for c in name if c.isalnum() or c in "-_") or "x"
        return CKPT_DIR / (safe + ".json")

    def _save_checkpoint(self, name):
        f = self.forest
        data = {"init": self._init_record(), "cycle": f.cycle,
                "capacity": self.capacity, "spent_base": self.spent_base,
                "measure_bid": f.measure_bid,
                "measure_flops": f.measure_flops,
                "regime_probe": f.regime_probe,
                "regime_counts": f._regime_counts,
                "stale": f._stale,
                "gains": {"total_gain": f.gains.total_gain,
                          "total_cost": f.gains.total_cost,
                          "samples": f.gains.samples},
                "rho": f.rho, "last_trained": f.last_trained,
                "slot_counts": f.slot_counts, "probe": f.probe,
                "pinned": self.pinned,
                "nets": {n.id: n.snapshot() for n in f.nets},
                "edges": {e.id: {"snap": e.snapshot(), "state": e.state,
                                 "a": e.a, "b": e.b, "w": e.w,
                                 "version": e.version, "sends": e.sends,
                                 "flops": e.flops, "evidence": e.evidence,
                                 "source": e.source, "target": e.target}
                          for e in f.edges.values()},
                "history": self.history[-HISTORY_CAP:],
                "manifest": self.manifest}
        self._ckpt_path(name).write_text(json.dumps(data), encoding="utf-8")

    def _restore_checkpoint(self, name):
        data = json.loads(self._ckpt_path(name).read_text(encoding="utf-8"))
        init = data["init"]
        self.nets_n, self.hidden = init["nets"], init["hidden"]
        self.capacity = data["capacity"]
        self.seed_start = init["seed_start"]
        self.store.close()
        self._open_run(self.nets_n, self.hidden, self.capacity,
                       self.seed_start, fresh_store=False,
                       measure_bid=data.get("measure_bid"))
        f = self.forest
        f.measure_flops = int(data.get("measure_flops", 0))
        f.regime_probe = {k: {nk: float(nv) for nk, nv in v.items()}
                          for k, v in data.get("regime_probe", {}).items()}
        f._regime_counts = {k: int(v)
                            for k, v in data.get("regime_counts", {}).items()}
        f._stale = data.get("stale", {})
        g = data.get("gains", {})
        f.gains.total_gain = {k: float(v)
                              for k, v in g.get("total_gain", {}).items()}
        f.gains.total_cost = {k: float(v)
                              for k, v in g.get("total_cost", {}).items()}
        f.gains.samples = {k: int(v)
                           for k, v in g.get("samples", {}).items()}
        for n in f.nets:
            n.restore(data["nets"][n.id])
        for eid, ed in data["edges"].items():
            e = f.edges[eid]
            e.restore(ed["snap"])
            e.state, e.a, e.b = ed["state"], ed["a"], ed["b"]
            e.w, e.version, e.sends = ed["w"], ed["version"], ed["sends"]
            e.flops, e.evidence = ed["flops"], ed["evidence"]
        f.rho = {k: float(v) for k, v in data["rho"].items()}
        f.last_trained = {k: int(v) for k, v in data["last_trained"].items()}
        f.slot_counts = {k: int(v) for k, v in data["slot_counts"].items()}
        f.probe = {k: float(v) for k, v in data["probe"].items()}
        f.cycle = int(data["cycle"])
        self.spent_base = int(data.get("spent_base", 0))
        self.pinned = data.get("pinned")
        self.history = data.get("history", [])
        self.manifest = data.get("manifest", {"init": init, "cycles": [],
                                              "interventions": []})
        row = self.store.db.execute("SELECT MAX(seq) FROM events").fetchone()
        self.last_seq = row[0] or 0

    def _replay(self, depth):
        """Rebuild from the manifest init and deterministically re-execute
        the recorded (regime, seed) sequence, fast, then resume live."""
        cycles = self.manifest["cycles"][:max(0, depth)]
        init = self.manifest["init"]
        self.store.close()
        self._open_run(init["nets"], init["hidden"], init["capacity"],
                       init["seed_start"], fresh_store=False)
        self.history = []
        self.competence_history = []
        self.gov_counts = {}
        self.last_visit = {}
        self.science = {}
        self.manifest = {"init": init, "cycles": [], "interventions": []}
        self.running = False
        for c in cycles:
            f = self.forest
            regime, seed = c["regime"], c["seed"]
            f.run_cycle(regime, seed)
            salt_used = f._regime_counts.get(regime, 1) - 1
            _, probe = f.seasons.train_block(regime, seed, salt=salt_used)
            for net in f.nets:
                f.probe[net.id] = f._eval_consult(net, probe)
                f.regime_probe.setdefault(regime, {})[net.id] = f.probe[net.id]
            self.manifest["cycles"].append(c)
            snap = self._snapshot(regime, [], {})
            self.history.append(snap["strip"])
            del self.history[:-HISTORY_CAP]

    # ---------------- cell inspector (label-blind) ----------------
    def net_detail(self, net_id):
        with self.lock:
            net = self.forest.by_id[net_id]
            samples = []
            for x in self.cell_samples:
                y, h, _ = net._forward(x)
                samples.append({"x": list(x), "h": list(h), "y": y})
            return {"id": net.id, "params": net.n_params(),
                    "flops": net.flops, "experience": net.experience,
                    "gains": net.gains(), "mask": list(net.mask),
                    "w1": [list(r) for r in net.w1], "b1": list(net.b1),
                    "w2": list(net.w2), "b2": net.b2, "mse": self.forest.probe[net.id],
                    "rho": self.forest.rho[net.id], "samples": samples}

    # ---------------- pub/sub ----------------
    def _broadcast(self, msg):
        raw = json.dumps(msg)
        for q in list(self.subs):
            try:
                q.put_nowait(raw)
            except queue.Full:
                pass


ENGINE = None


class Handler(BaseHTTPRequestHandler):
    server_version = "Observatory/0.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        raw = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path == "/":
                self._send(200, (ROOT / "observatory.html").read_bytes(),
                           "text/html")
            elif url.path == "/api/snapshot":
                with ENGINE.lock:
                    f = ENGINE.forest
                    regime = (ENGINE.pinned or
                              f.seasons.schedule()[f.cycle % 6])
                    snap = ENGINE._snapshot(regime, [], {})
                    snap["history"] = list(ENGINE.history)
                self._send(200, json.dumps(snap))
            elif url.path == "/api/events":
                with ENGINE.lock:
                    q = parse_qs(url.query)
                    since = int(q.get("since", [ENGINE.last_seq])[0])
                    rows = ENGINE.store.db.execute(
                        "SELECT seq, body FROM events WHERE seq > ? "
                        "ORDER BY seq LIMIT 200", (since,)).fetchall()
                    out = []
                    for seq, body in rows:
                        try:
                            rec = json.loads(body)
                        except ValueError:
                            continue
                        rec["seq"] = seq
                        out.append(rec)
                self._send(200, json.dumps(out))
            elif url.path == "/api/stream":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = queue.Queue()
                ENGINE.subs.append(q)
                try:
                    with ENGINE.lock:
                        f = ENGINE.forest
                        regime = (ENGINE.pinned or
                                  f.seasons.schedule()[f.cycle % 6])
                        first = ENGINE._snapshot(regime, [], {})
                        first["history"] = list(ENGINE.history)
                    self.wfile.write(
                        ("data: " + json.dumps(
                            {"type": "snapshot", "snapshot": first}) +
                         "\n\n").encode("utf-8"))
                    self.wfile.flush()
                    while True:
                        try:
                            raw = q.get(timeout=15)
                            self.wfile.write(
                                ("data: " + raw + "\n\n").encode("utf-8"))
                        except queue.Empty:
                            self.wfile.write(b": heartbeat\n\n")
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionError):
                    pass
                finally:
                    if q in ENGINE.subs:
                        ENGINE.subs.remove(q)
            elif url.path.startswith("/api/net/"):
                net_id = url.path.rsplit("/", 1)[-1]
                self._send(200, json.dumps(ENGINE.net_detail(net_id)))
            elif url.path == "/api/checkpoints":
                names = sorted(p.stem for p in CKPT_DIR.glob("*.json"))
                self._send(200, json.dumps(names))
            else:
                self._send(404, json.dumps({"error": "not found"}))
        except Exception as exc:  # noqa: BLE001 — demo surface, report it
            self._send(500, json.dumps({"error": str(exc)}))

    def do_POST(self):
        url = urlparse(self.path)
        try:
            if url.path == "/api/control":
                length = int(self.headers.get("Content-Length", 0))
                args = json.loads(self.rfile.read(length) or b"{}")
                snap = ENGINE.control(args.get("op", ""), args)
                self._send(200, json.dumps({"ok": True,
                                            "cycle": snap["cycle"]}))
            else:
                self._send(404, json.dumps({"error": "not found"}))
        except Exception as exc:  # noqa: BLE001 — demo surface, report it
            self._send(400, json.dumps({"error": str(exc)}))


def run_loop(engine):
    while True:
        if engine.running:
            try:
                engine.step_one()
            except Exception as exc:  # noqa: BLE001 — keep observing
                print("step failed:", exc, file=sys.stderr)
        time.sleep(max(0.05, engine.tick / max(0.1, engine.speed)))


def main():
    global ENGINE
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8077)
    ap.add_argument("--nets", type=int, default=7)
    args = ap.parse_args()
    ENGINE = Engine(nets=args.nets)
    latest = CKPT_DIR / "latest.json"
    if latest.exists():
        try:
            ENGINE._restore_checkpoint("latest")
            print("resumed from checkpoint latest @ cycle",
                  ENGINE.forest.cycle)
        except Exception as exc:  # noqa: BLE001 — start fresh instead
            print("checkpoint resume failed (%s); starting fresh" % exc)
    threading.Thread(target=run_loop, args=(ENGINE,), daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("observatory: http://localhost:%d  (Ctrl-C to stop; "
          "state persists in demo/.observatory/)" % args.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            ENGINE._save_checkpoint("latest")
            print("saved checkpoint latest @ cycle", ENGINE.forest.cycle)
        except Exception as exc:  # noqa: BLE001
            print("checkpoint save failed:", exc)


if __name__ == "__main__":
    main()

