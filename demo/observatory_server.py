"""BrainOS Live Developmental Observatory — demo server (stdlib only).

A continuously running window into the actual developmental ecology, not a
report on a finished run. A background thread steps a real Forest (the
slice-1b experimental engine) cycle by cycle; the browser receives a live
snapshot over SSE and sends operator interventions back over REST.

Everything displayed traces to real engine state: journaled store events,
measured edge deliveries, metered flops, held-probe MSE. Net spawning
has no engine mechanism. Lifecycle dormancy/wake/retirement
(Lifecycle) and peer teaching (Forest.teach) exist in the engine but
are NOT wired into this live population: nothing here calls them, so
the inspector says so instead of simulating them. Structural growth
and dynamic discovery exist behind flags: enable them on a fresh
population.

Demo seeds start at 1001. QUAL seeds (currently 903, 904 — read live
from seasons.QUAL_SEEDS) are refused everywhere; qual_set() is never
called, so no oracle diagnostic leaks into the view.

Telemetry (demo/telemetry.py): per-cycle records in a bounded ring
buffer, deterministic what's-wrong diagnostics, src-module coverage,
and an on-demand governed Goal-0 sequential probe (temp store,
synthetic seeds only). Endpoints: /api/telemetry,
/api/telemetry/history, /api/telemetry/export?format=jsonl|csv|json,
/api/diagnostics, /api/coverage, /api/goal0 (?run=1, ?rows=1).

Usage (from repo root):
    py demo/observatory_server.py [--port 8077] [--nets 7]
    # then open http://localhost:8077 in a browser
"""
import argparse
import json
import math
import queue
import sqlite3
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _provenance  # noqa: E402
_provenance.assert_brainos_origin(
    Path(__file__).resolve().parent.parent / "src")

from brainos.authority import Authority, Scope  # noqa: E402
from brainos.complement import (complementarity_index,  # noqa: E402
                                differentiation_index, error_report,
                                pearson)
from brainos.controls import ENVS  # noqa: E402
from brainos.edges import EdgeAdapter  # noqa: E402
from brainos.nets import TinyNet  # noqa: E402
from brainos.forest import Forest, edge_seed  # noqa: E402
from brainos.resources import Budgets  # noqa: E402
from brainos.seasons import QUAL_SEEDS, Seasons  # noqa: E402
from brainos.store import Store  # noqa: E402

import intent0_env as ienv  # noqa: E402  (demo-local, side-effect free)
import telemetry as T  # noqa: E402  (demo-local telemetry overhaul)
import cyber as CY  # noqa: E402  (demo-only SOC translation)
from cyber_env import CyberSeasons  # noqa: E402  (demo-only scenario)
from division import DivisionController  # noqa: E402  (demo-only)
import tasks as TSK  # noqa: E402  (demo-only task learning)
from creation import CreationController  # noqa: E402  (demo-only)
from devops import OPERATIONS as DEVOP_CATALOGUE, DevOps  # noqa: E402
from population_cap import AdaptiveCap  # noqa: E402  (demo-only)


class IntentService:
    """Intent-0 service demand as a Forest seasons duck-type.

    Regimes rotate which demand drivers matter, so a predictor that
    was useful can go stale mid-run. Training blocks come from the
    same deterministic streams as the live demand ticks.
    """
    name = "intent"

    def schedule(self):
        return list(ienv.TRAIN_SCHEDULE)

    def train_block(self, regime, seed, salt=0):
        return ienv.train_block(regime, seed, salt=salt)


ENVIRONMENTS = {"seasons": Seasons}
ENVIRONMENTS.update(ENVS)
ENVIRONMENTS["intent"] = IntentService
ENVIRONMENTS["cyber"] = CyberSeasons  # demo-only SOC scenario
EDGE_MODES = ("none", "fixed", "learned", "dynamic")

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".observatory"
DB_PATH = WORK / "live.db"
CKPT_DIR = WORK / "checkpoints"
DEMO_SEED_START = 1001
HISTORY_CAP = 1200


def _guard_seed(seed):
    if seed in QUAL_SEEDS:
        raise ValueError("QUAL seed sealed: refused in the observatory")


def _clean(o):
    """Replace non-finite floats with None, recursively.

    Checkpoints must never carry Infinity/NaN: Python's json writes
    them as bare Infinity tokens (invalid JSON, read back as inf),
    which then poisons every future snapshot serialization. The
    frontend already renders null as 'not visited' / skips it.
    """
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def _finite_or_none(v):
    """Boundary mapping: the engine's inf sentinel for 'unevaluated'
    must never reach JSON or the browser. Finite stays, everything
    else becomes explicit unknown (None)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and math.isfinite(v):
        return v
    return None


def _num(v, default=0.0):
    """Restore helper: coerce to finite float, falling back to default.
    Keeps engine-internal sentinels (e.g. inf probe) out of restored
    state confusion -- the boundary mapper turns them into None."""
    if isinstance(v, bool):
        return default
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return f if math.isfinite(f) else default


def _int(v, default=0):
    if isinstance(v, bool):
        return default
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


class Engine:
    """Owns one Forest and steps it forever. All mutation under self.lock."""

    def __init__(self, nets=7, hidden=6, capacity=8_000_000,
                 seed_start=DEMO_SEED_START, edge_mode="learned",
                 growth=False, env_name="seasons", divide=False):
        if env_name not in ENVIRONMENTS:
            raise ValueError("unknown environment")
        if edge_mode not in EDGE_MODES:
            raise ValueError("unknown edge mode")
        WORK.mkdir(parents=True, exist_ok=True)
        CKPT_DIR.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.subs = []  # SSE queues
        self.nets_n = nets
        self.hidden = hidden
        self.capacity = capacity
        self.seed_start = seed_start
        # Experimental topology/growth modes ride the same engine:
        # defaults preserve the running F-E/learned demonstration.
        self.edge_mode = edge_mode
        self.growth = growth
        self.divide_flag = divide
        self.env_name = env_name
        self._open_run(nets, hidden, capacity, seed_start, fresh_store=False,
                       edge_mode=edge_mode, growth=growth,
                       env_name=env_name)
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
        # Demo-side sunlight: recurring income into a bounded reserve,
        # implemented ONLY with the existing Budgets API (fund a fresh
        # budget carrying the leftover forward). No src/ semantics are
        # touched, so the fixed-budget experiments are unchanged.
        self.sun_on = True
        self.income = 350000
        self.reserve_cap = capacity
        self.life = {"cell_train": 0, "edge_total": 0, "measured": 0}
        self.skip_tally = {}   # net_id -> lifetime slot-skips
        self.prev_snaps = {}   # net_id -> previous weight snapshot
        self.net_status = {}   # net_id -> latest execution state
        self.lift = {}         # net_id -> consultation lift, last cycle
        self.div_tally = {}    # edge/net id -> lifetime divergence count
        self.div_by_regime = {}  # regime -> divergence count
        self.div_waste = 0     # flops charged on divergent attempts
        self.verdicts = {}     # edge id -> latest gate verdict detail
        self._current_regime = None  # regime of the cycle being stepped
        self.fault = None      # engine fault that tripped the breaker
        self.fail_streak = 0   # consecutive step_one failures
        self.telemetry = T.TelemetryCollector()
        self.goal0_cache = None  # last /api/goal0 probe (on-demand only)
        self.goal0_status = "idle"  # idle|running|done|error:<msg>
        # Fixed label-blind probe inputs for the cell inspector (no labels
        # are ever sent to the browser for these; activations only).
        _guard_seed(4242)
        sched_head = self.forest.seasons.schedule()[0]
        train, _ = self.forest.seasons.train_block(sched_head, 4242)
        self.cell_samples = [x for x, _ in train[:6]]

    def _init_record(self):
        return {"nets": self.nets_n, "hidden": self.hidden,
                "capacity": self.capacity, "seed_start": self.seed_start,
                "edge_mode": self.edge_mode, "growth": self.growth,
                "env": self.env_name}

    def _regime(self, f=None):
        """Current demand regime, following the environment's own
        schedule at any length (Seasons has six seasons, control
        environments run a single main regime)."""
        f = f or self.forest
        sched = f.seasons.schedule()
        return self.pinned or sched[f.cycle % len(sched)]

    def _edge_contrib(self, e):
        """Display weight for one relationship. Scalar edges show |w|
        when active. Joint edges have no scalar weight in the path, so
        they show measured utility instead: the removal delta computed
        in the science block (cut-minus-full, floored at zero)."""
        if getattr(e, "joint", False):
            if e.state != "active":
                return 0.0
            rem = ((self.science or {}).get("edge_utility", {}) or {}
                   ).get(e.id, {})
            d = rem.get("delta")
            if isinstance(d, (int, float)) and math.isfinite(d):
                return max(0.0, d)
            return 0.0
        return abs(e.w) if e.state == "active" else 0.0

    def _audit(self):
        """Conservation check on the live training budget via the
        engine's audit: available + spent + held must equal capacity.
        A monitor, not a gate -- reports imbalance, never raises."""
        try:
            return self.budgets.audit(self.budget_id)
        except Exception:
            return {"balanced": None, "detail": {}, "budgets": 0}

    def _store_counts(self):
        """Record counts by kind so store growth is visible. A monitor,
        not a gate -- reports zeros on any failure, never raises."""
        try:
            rows = self.store.db.execute(
                "SELECT kind, COUNT(*) FROM records GROUP BY kind").fetchall()
            return {k: n for k, n in rows}
        except Exception:
            return {}

    def _reclaim(self):
        """Operator-triggered reclamation of terminal records: spent /
        released holdings and revoked / expired permits. Budgets,
        cells, edges, archives, and journaled events are never
        touched. Returns counts removed."""
        holdings = self.budgets.reclaim()
        permits = self.auth.reclaim()
        return {"holdings": holdings, "permits": permits}

    # ---------------- telemetry ----------------
    def _kernel_extra(self):
        """Store-level telemetry the snapshot does not carry: effect
        reconciliation backlog, journal length, DB size. Monitor only."""
        try:
            pend = self.store.db.execute(
                "SELECT COUNT(*) FROM effects WHERE state='PENDING'"
            ).fetchone()[0]
            total = self.store.db.execute(
                "SELECT COUNT(*) FROM effects").fetchone()[0]
            events = self.store.db.execute(
                "SELECT COUNT(*) FROM events").fetchone()[0]
        except Exception:
            pend, total, events = None, None, None
        try:
            db_bytes = DB_PATH.stat().st_size if DB_PATH.exists() else None
        except Exception:
            db_bytes = None
        return {"effects_pending": pend, "effects_total": total,
                "journal_events": events, "db_bytes": db_bytes,
                "store_records": self._store_counts()}

    def _charged_vs_metered(self, store):
        """Charged (budget-ledger truth, always <= issued) vs metered
        (work counters: training inference + measure-path + reserve
        estimates). Metered can legitimately exceed charged — reserve
        estimates count capacity assumed before refusal gates."""
        try:
            train = store.get("budget", self.budget_id)
            charged = train.get("spent", {}).get("flops", 0)
            cap = train.get("capacity", {}).get("flops", 0)
        except Exception:
            charged, cap = None, None
        f = self.forest
        metered_train = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        return {"charged_flops_train": charged,
                "capacity_issued": cap,
                "metered_train_work": metered_train,
                "metered_measured_flops": f.measure_flops,
                "spent_base": self.spent_base,
                "note": "charged = ledger (authoritative, <= issued); "
                        "metered = model work counters (may exceed)"}

    def _review_pop_cap(self, snap):
        """Adaptive-cap review from measured health (telemetry
        record + audit): slow earned increases only, never an
        unblocking. Insufficient data holds the cap."""
        if self.pop_cap is None:
            return
        rec = self.telemetry.latest() or {}
        kernel = rec.get("kernel") or {}
        resources = snap.get("resources") or {}
        nets = snap.get("nets") or []
        created = len(self.division.lineage) if self.division else 0
        pruned = len(self.devops.archive) if self.devops else 0
        health = {
            "has_data": bool(rec),
            "audit_balanced": kernel.get("audit_balanced"),
            "fault": snap.get("fault"),
            "reserves_frac": ((resources.get("reserves") or 0)
                              / max(1, resources.get("reserve_cap")
                                    or 1)),
            "utilisation": (sum(1 for n in nets
                                if (n.get("slots") or 0) > 0)
                            / max(1, len(nets))),
            # Alive fraction of everything ever created — not
            # created/(created+pruned), which passed at 0.55 while
            # 4 of 5 children had already been pruned (live run).
            "child_survival": ((created - pruned)
                               / max(1, created)),
        }
        self.pop_cap.review((snap.get("cycle") or 0), health)

    def _record_telemetry(self, snap):
        """Reduce + store one cycle record; attach compact summary so
        SSE clients get diagnostics without a second poll."""
        try:
            self.telemetry.record_snapshot(snap, self._kernel_extra())
            snap["telemetry"] = _clean(self.telemetry.summary())
            self._review_pop_cap(snap)
            snap["population_cap"] = _clean(
                self.pop_cap.block() if self.pop_cap else None)
        except Exception:
            pass  # telemetry must never break the live cycle
        return snap

    def _start_goal0_probe(self):
        """Run the governed Goal-0 probe on a daemon thread: it uses
        its own temp store, takes ~1 min (kernel journal per tick),
        and must never freeze the live cycle or hold ENGINE.lock."""
        if self.goal0_status == "running":
            return False
        self.goal0_status = "running"

        def work():
            try:
                probe = T.run_goal0_probe(force=True)
                with self.lock:
                    self.goal0_cache = probe
                    self.goal0_status = "done"
            except Exception as exc:  # noqa: BLE001 — surface, don't die
                with self.lock:
                    self.goal0_status = "error:%s" % str(exc)[:160]

        threading.Thread(target=work, daemon=True).start()
        return True

    def _structure_governor(self, operation, net_id, cost):
        """Gate A governance for structural mutations: operation-
        bound lifecycle permit, budget hold -> charge, journaled by
        Forest.add/remove_net (cell-added/cell-removed). Refused
        propagates and the mutation never happens."""
        tok = self.auth.issue(
            Scope("lifecycle", net_id, "operator", operation), ttl=600)
        self.auth.check(tok, "operator", "lifecycle", net_id, operation)
        if cost and cost > 0:
            hold = self.budgets.hold(self.budget_id, "operator",
                                     {"flops": int(cost)})
            self.budgets.charge(hold, {"flops": int(cost)})

    def _prune_node(self, net_id, competence, dest="archive"):
        """Remove a node (prune/merge/suspend). Weights go to
        devops.archive, or devops.suspended when dest='suspend'
        (parked, reactivatable). Incident edges removed so no
        remaining node consults a ghost. Journaled upstream."""
        f = self.forest
        net = f.by_id.get(net_id)
        if net is None or len(f.nets) <= 1 or net_id == "n0":
            return False
        per = {c: v for c, v in ((competence or {}).get(net_id) or {})
               .items() if v is not None}
        best_campaign = min(per, key=per.get) if per else None
        # Governed removal through the CORE population API: permit
        # + charge FIRST. Refused (e.g. budget exhausted) leaves the
        # node alive and every demo record untouched; the refusal is
        # journaled and the step continues (governance working, not
        # an engine fault).
        from brainos.contracts import Refused
        try:
            self._structure_governor("remove-cell", net_id, 250)
        except Refused as exc:
            with self.store.transaction():
                self.store.event("structure-refused", cycle=f.cycle,
                                 operation="remove-cell", cell=net_id,
                                 reason=str(exc))
            return False
        rec = {"id": net_id, "snap": net.snapshot(),
               "best_campaign": best_campaign, "cycle": f.cycle}
        if dest == "suspend":
            self.devops.suspended.append(rec)
        else:
            self.devops.archive.append(rec)
            self.devops.last_pruned_campaign = best_campaign
        # remove_net maintains every registry (population, routing,
        # discovery, edges) and journals cell-removed.
        f.remove_net(net_id)
        return True

    def _purge_ghosts(self):
        """Defence in depth (demo-side; src stays pure): drop any
        discovery entry or edge whose endpoint is not a live node.
        Runs before every forest cycle so a restored or pruned
        population can never hand phase1 a ghost endpoint."""
        f = self.forest
        live = set(f.by_id)
        f._discovery[:] = [eid for eid in f._discovery
                           if all(p in live
                                  for p in eid[1:].split("->"))]
        for eid in [e.id for e in f.edges.values()
                    if e.source not in live or e.target not in live]:
            del f.edges[eid]

    def _reactivate_node(self, net_id):
        """Restore a suspended node with its archived weights."""
        f = self.forest
        rec = next((r for r in self.devops.suspended
                    if r["id"] == net_id), None)
        if rec is None or net_id in f.by_id:
            return False
        from brainos.nets import TinyNet
        child = TinyNet(net_id, 4, self.hidden, 7000 + f.cycle)
        self.division.register_child(f, child, None, f.cycle,
                                     "reactivated", {})
        child.restore(rec["snap"])
        self.devops.suspended.remove(rec)
        return True

    def _consolidation_trial(self, op, comp):
        """Consolidation through functional equivalence (doc 59).
        Candidate built while BOTH originals are preserved; held-
        out evidence decides: absorption (keeper already covers
        the other), fusion (union-trained candidate covers both),
        factorization (shared structure covers shared territory,
        residue keeps its unique competence — both retained, the
        shared capability is now named), or rejection (default).
        Never weight averaging."""
        from brainos.nets import TinyNet
        f = self.forest
        keep = f.by_id.get(op.get("keep"))
        drop = f.by_id.get(op.get("node"))
        if keep is None or drop is None or keep.id == drop.id:
            return "rejection"
        campaigns = f.seasons.schedule()

        def ev(net, camp):
            _, probe = f.seasons.train_block(
                camp, self.seed_start + f.cycle, salt=13)
            return f._eval_consult(net, probe)

        km = {c: ev(keep, c) for c in campaigns}
        dm = {c: ev(drop, c) for c in campaigns}
        shared = [c for c in campaigns
                  if km[c] <= 1.25 * dm[c] and dm[c] <= 1.25 * km[c]]
        drop_unique = [c for c in campaigns if dm[c] < 0.8 * km[c]]
        outcome = None
        if not drop_unique:
            outcome = "absorption"      # keeper already covers all
        else:
            cand = TinyNet(keep.id, keep.n_in, keep.n_hidden,
                           4000 + f.cycle)
            cand.restore(keep.snapshot())
            for c in campaigns:
                train, _ = f.seasons.train_block(
                    c, self.seed_start + f.cycle, salt=3)
                cand.train(train, 2, f.lr)
            cm = {c: ev(cand, c) for c in campaigns}
            separate = {c: min(km[c], dm[c]) for c in campaigns}
            if all(cm[c] <= 1.10 * separate[c] for c in campaigns):
                keep.restore(cand.snapshot())   # promote candidate
                outcome = "fusion"
            elif shared and all(cm[c] <= 1.10 * separate[c]
                                for c in shared):
                # Shared structure demonstrably covers the shared
                # territory; the residue (drop) keeps its unique
                # competence. Both retained; shared capability is
                # recorded and a cooperation link names it.
                from brainos.edges import EdgeAdapter
                from brainos.topology import edge_seed
                eid = "e%s->%s" % (drop.id, keep.id)
                if eid not in f.edges:
                    f.edges[eid] = EdgeAdapter(
                        eid, drop.id, keep.id,
                        seed=edge_seed(f.cycle, eid),
                        born_cycle=f.cycle)
                outcome = "factorization"
        if outcome in ("absorption", "fusion"):
            if not self._prune_node(drop.id, comp):
                # Removal refused or impossible: never journal an
                # absorption that did not happen.
                outcome = "deferred"
        if outcome is None:
            outcome = "rejection"
            self.devops.merge_rejected.add(
                frozenset((keep.id, drop.id)))
        with self.store.transaction():
            self.store.event("consolidation-" + outcome,
                             cycle=f.cycle, keep=keep.id,
                             drop=drop.id, shared=str(shared))
        op["outcome"] = outcome
        op["evidence"] = dict(op.get("evidence") or {},
                              outcome=outcome, shared=shared,
                              keep_mse={c: round(km[c], 4)
                                        for c in campaigns},
                              drop_mse={c: round(dm[c], 4)
                                        for c in campaigns})
        return outcome

    def _apply_devop(self, op, comp):
        """Execute one decided developmental operation (demo-side
        effects only; all governed/journaled by callers + helpers)."""
        kind = op["op"]
        if kind == "consolidate":
            self._consolidation_trial(op, comp)
        elif kind in ("prune", "merge"):
            self._prune_node(op["node"], comp)
        elif kind == "suspend":
            self._prune_node(op["node"], comp, dest="suspend")
        elif kind == "reactivate":
            self._reactivate_node(op["node"])
        elif kind == "retire":
            rec = next((r for r in self.devops.suspended
                        if r["id"] == op["node"]), None)
            if rec:
                self.devops.suspended.remove(rec)
                self.devops.retired.append(op["node"])
                self.devops.archive.append(rec)
        elif kind in ("teach", "specialize"):
            self._train_created_child(op["node"], op["campaign"])
        elif kind == "cooperate":
            from brainos.edges import EdgeAdapter
            from brainos.topology import edge_seed
            f = self.forest
            eid = "e%s->%s" % (op["node"], op["target"])
            if eid not in f.edges:
                f.edges[eid] = EdgeAdapter(
                    eid, op["node"], op["target"],
                    seed=edge_seed(f.cycle, eid), born_cycle=f.cycle)
        elif kind == "acquire-information":
            f = self.forest
            try:
                _, probe = f.seasons.train_block(
                    op["campaign"], self.seed_start + f.cycle, salt=7)
                for net in f.nets:
                    mse = f._eval_consult(net, probe)
                    f.probe[net.id] = mse
                    f.regime_probe.setdefault(
                        op["campaign"], {})[net.id] = mse
            except Exception:
                pass  # measurement is metered by the forest; a failed
                # probe simply leaves value unknown (not negative)
        elif kind == "expand":
            f = self.forest
            net = f.by_id.get(op["node"])
            if net is not None:
                net.grow(2, seed=f.cycle * 31 + 7)
        elif kind == "reorganize":
            f = self.forest
            for e in f.edges.values():
                if e.state == "dormant":
                    e.state = "retired"
                    f._retired.add(e.id)
        # create/replace/divide/compete-start/defer: handled by the
        # caller (spawn+train) or intentionally no physical effect.

    def _train_created_child(self, child_id, campaign):
        """Train a freshly spawned blank child on its curriculum
        (the deficiency campaign's training split), governed:
        permit + hold/charge. Refusal leaves the child untrained
        and journaled, never silently taught for free."""
        from brainos.contracts import Refused
        f = self.forest
        child = f.by_id.get(child_id)
        if child is None:
            return
        try:
            train, _ = f.seasons.train_block(
                campaign, self.seed_start + f.cycle,
                salt=f._regime_counts.get(campaign, 0))
            cost = int(3 * len(train) * child.n_params())
            tok = self.auth.issue(
                Scope("effect", "cyber-task", "operator",
                      "train-created-child"), ttl=600)
            self.auth.check(tok, "operator", "effect", "cyber-task",
                            "train-created-child")
            hold = self.budgets.hold(self.budget_id, "operator",
                                     {"flops": cost})
            try:
                loss = child.train(train, epochs=3, lr=f.lr)
            except BaseException:
                self.budgets.release(hold)
                raise
            self.budgets.charge(hold, {"flops": cost})
            with self.store.transaction():
                self.store.event("creation-training", cycle=f.cycle,
                                 child=child_id, campaign=campaign,
                                 flops=cost, loss=loss)
        except (Refused, ValueError) as exc:
            with self.store.transaction():
                self.store.event("creation-training-blocked",
                                 cycle=f.cycle, child=child_id,
                                 campaign=campaign, reason=str(exc)[:120])

    def _run_task(self, regime):
        """One governed task execution (demo, cyber only). Permit +
        budget hold/charge via the kernel; simulated connector only.
        Success/failure feeds TaskLearner skill; Refused = blocked."""
        if self.task_learner is None:
            return
        from brainos.contracts import Refused
        f = self.forest
        finite = [f.probe[n.id] for n in f.nets
                  if f.probe.get(n.id) not in (None, float("inf"))]
        det = CY.detection_score(
            sum(finite) / len(finite) if finite else None)
        task_id = self.task_learner.choose(regime, det)
        spec = TSK.TASKS[task_id]
        rec = {"cycle": f.cycle, "regime": regime, "task": task_id,
               "connector": self.task_connector.name, "blocked": False}
        try:
            tok = self.auth.issue(
                Scope("effect", "cyber-task", "operator", task_id),
                ttl=600)
            self.auth.check(tok, "operator", "effect", "cyber-task",
                            task_id)
            hold = self.budgets.hold(self.budget_id, "operator",
                                     {"flops": int(spec["flops"])})
            try:
                result = self.task_connector.execute(
                    task_id, regime, det, salt=f.cycle)
            except BaseException:
                self.budgets.release(hold)
                raise
            self.budgets.charge(hold, {"flops": int(spec["flops"])})
            reward = self.task_learner.observe(
                task_id, result, spec["flops"])
            rec.update({"ok": result["ok"],
                        "latency_ms": result["latency_ms"],
                        "reward": round(reward, 3), "detail": result["detail"]})
            with self.store.transaction():
                self.store.event("task-executed", cycle=f.cycle,
                                 task=task_id, ok=result["ok"],
                                 regime=regime, flops=int(spec["flops"]))
        except (Refused, TSK.ConnectorRefused) as exc:
            self.task_learner.record_blocked()
            rec.update({"blocked": True, "ok": False, "detail": str(exc)})
            with self.store.transaction():
                self.store.event("task-blocked", cycle=f.cycle,
                                 task=task_id, regime=regime,
                                 reason=str(exc)[:120])
        self.task_learner.history.append(rec)
        del self.task_learner.history[:-200]

    def entity_history(self, entity_id, limit=60):
        """Evolutionary-archive readout for one cell or edge: every
        journaled event mentioning it, most recent last, capped."""
        with self.lock:
            hist = self.forest.history_for(entity_id)
        return _clean(hist[-limit:])

    def _open_run(self, nets, hidden, capacity, seed_start, fresh_store,
                  measure_bid=None, edge_mode="learned", growth=False,
                  env_name="seasons"):
        if env_name not in ENVIRONMENTS:
            raise ValueError("unknown environment")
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
        self.env_name = env_name
        self.forest = Forest(self.store, self.auth, self.budgets,
                             self.budget_id, "operator", seed=seed_start,
                             n_nets=nets, hidden=hidden, arm="F-E",
                             edge_mode=edge_mode, growth=growth,
                             seasons=ENVIRONMENTS[env_name](),
                             measure_bid=measure_bid)
        row = self.store.db.execute("SELECT MAX(seq) FROM events").fetchone()
        self.last_seq = row[0] or 0
        # Demo-only self-division: cyber populations start from one
        # sensor and divide on measured evidence (division.py).
        # Population ceiling is adaptive: earns slow increases
        # (population_cap.py), never unblocked outright.
        self.pop_cap = AdaptiveCap() if (
            getattr(self, "divide_flag", False)
            or env_name == "cyber") else None
        self.division = DivisionController(
            max_pop=self.pop_cap) if self.pop_cap is not None else None
        # Demo task layer (cyber only): learn to DO tasks against a
        # simulated estate. Real connectors refuse until configured.
        self.task_learner = TSK.TaskLearner() if (
            env_name == "cyber") else None
        self.task_connector = TSK.SimulatedConnector()
        # Self-directed creation (cyber): need -> research -> n-node
        # agreement -> spawn blank -> train. Supersedes plain
        # division as the population-growth path when present.
        self.creation = CreationController(
            self.division, max_pop=self.pop_cap) if (
            self.division is not None) else None
        # Full developmental repertoire: create / divide / prune /
        # replace / compete, evidence-chosen (devops.py).
        self.devops = DevOps(self.creation, self.division) if (
            self.creation is not None) else None
        if self.division is not None:
            # Gate A closure: structural mutations are governed —
            # lifecycle permit + budget hold/charge + journal —
            # or they do not happen (Refused propagates).
            self.division.governor = self._structure_governor
        if env_name == "intent":
            self._init_intent()
        else:
            self.intent = None

    def _init_intent(self):
        """Books for the live intent loop. The Forest learns demand;
        each tick predicts, allocates under permit + budget, observes
        the outcome, and tracks a monolithic reference that never
        acts (no permits, no spend) for comparison."""
        self.intent = {
            "objective": "maintain service availability",
            "targets": {"availability": 0.99, "p95_latency_ms": 100.0},
            "capacity": 100.0,
            "served": 0.0, "demanded": 0.0,
            "blocked": 0, "ticks": 0,
            "block": 0, "tick": 0,
            "streams": {},
            "consumed": {},
            "selects": {},
            "latencies": [],
            "ref_est": 40.0, "ref_served": 0.0, "ref_demanded": 0.0,
            "spend": {"action": 0, "learn": 0, "measure": 0},
        }
        with self.store.transaction():
            self.store.put("intent", "live",
                           {"id": "live",
                            "objective": self.intent["objective"],
                            "targets": dict(self.intent["targets"]),
                            "constraints": {"resource_capacity": 100.0},
                            "status": "active"})

    # ---------------- sunlight ----------------
    def _reserves(self):
        """Available flops on the live training budget (authoritative)."""
        try:
            rec = self.store.get("budget", self.budget_id)
            return int(rec.get("available", {}).get("flops", 0))
        except Exception:
            return 0

    def _fund(self, amount, carry=True):
        """Fund a fresh training budget, optionally carrying the current
        leftover forward so reserves are preserved under the cap. The
        Forest charges whatever budget id it holds, so the engine's copy
        must be switched too (a past demo bug switched only the
        Engine's copy, silently stranding top-ups)."""
        avail = self._reserves() if carry else 0
        bid = self.budgets.create("operator", {"flops": avail + amount})
        self.budget_id = bid
        self.forest.budget_id = bid
        return avail, amount

    def _sunlight(self):
        """Recurring income into a bounded reserve, journaled every cycle
        (traceable) but filtered from the live feed (too chatty)."""
        if not self.sun_on or self.income <= 0:
            return
        avail = self._reserves()
        add = min(self.income, max(0, self.reserve_cap - avail))
        if add <= 0:
            return
        before = avail
        self._fund(add, carry=True)
        with self.store.transaction():
            self.store.event("operator-sunlight", cycle=self.forest.cycle,
                             income=self.income, added=add,
                             reserve_before=before, cap=self.reserve_cap)

    # ---------------- main loop ----------------
    def _probe_lift_record(self, f, regime, seed, salt, trained):
        """Refresh every net's held-probe readout, consultation lift,
        science block, and competence history. Shared by the cycle and
        intent loops; identical content either way."""
        _, probe = f.seasons.train_block(regime, seed, salt=salt)
        for net in f.nets:
            f.probe[net.id] = f._eval_consult(net, probe)
            f.regime_probe.setdefault(regime, {})[net.id] = f.probe[net.id]
        lift = {}
        for nid in trained:
            net = f.by_id[nid]
            in_ids = frozenset(e.id for e in f._active_in(net.id))
            if in_ids:
                stripped = f._eval_consult(net, probe, stripped=in_ids)
                lift[nid] = stripped - f.probe[net.id]
            else:
                lift[nid] = 0.0
        self.lift = lift
        self.science = self._science(regime, probe)
        self.science_cycle = f.cycle
        self.competence_history.append(
            {"cycle": f.cycle, "regime": regime,
             "mse": {n.id: f.probe[n.id] for n in f.nets}})
        del self.competence_history[:-HISTORY_CAP]
        return probe, lift

    def step_one(self):
        """One developmental cycle on the real engine. Returns snapshot."""
        if self.env_name == "intent":
            return self.step_intent()
        with self.lock:
            f = self.forest
            self._sunlight()
            regime = self._regime(f)
            self._current_regime = regime
            seed = self.seed_start + f.cycle
            _guard_seed(seed)
            before_slots = dict(f.slot_counts)
            sends_before = {e.id: e.sends for e in f.edges.values()}
            nflops_before = {n.id: n.flops for n in f.nets}
            eflops_before = {e.id: e.flops for e in f.edges.values()}
            meas_before = f.measure_flops
            self._purge_ghosts()
            f.run_cycle(regime, seed)
            trained = [nid for nid in f.by_id
                       if f.slot_counts[nid] > before_slots[nid]]
            # Competence of EVERY net on this cycle's probe (measurement
            # budget, journaled as "measured" — never silent, never
            # mixed into training spend). Consultation lift: how much of
            # this net's trained performance is owed to its connections.
            # Runs on the declared measurement budget, never training.
            salt_used = f._regime_counts.get(regime, 1) - 1
            probe, lift = self._probe_lift_record(
                f, regime, seed, salt_used, trained)
            # Developmental operations (demo-only, cyber): create /
            # divide / prune / replace / compete, evidence-chosen.
            if self.devops is not None:
                comp = (self.science or {}).get("competence")
                op = self.devops.evaluate(f, comp)
                if op:
                    self._op("devop-" + op["op"],
                             evidence=str(op.get("evidence"))[:200],
                             node=op.get("node", ""),
                             campaign=(op.get("proposal") or {}).get(
                                 "curriculum", "") if op.get("proposal")
                             else op.get("campaign", ""))
                    prop = op.get("proposal")
                    if prop and prop.get("spawned"):
                        self._train_created_child(
                            prop["spawned"], prop["curriculum"])
                    self._apply_devop(op, comp)
            self._run_task(regime)  # learn to do, not just detect
            deliveries = {eid: e.sends - sends_before.get(eid, 0)
                          for eid, e in f.edges.items()}
            burn = {
                "cell_train": sum(n.flops - nflops_before.get(n.id, 0)
                                  for n in f.nets),
                "edge_total": sum(e.flops - eflops_before.get(e.id, 0)
                                  for e in f.edges.values()),
                "measured": f.measure_flops - meas_before,
            }
            for k in self.life:
                self.life[k] += burn[k]
            self.manifest["cycles"].append(
                {"cycle": f.cycle, "regime": regime, "seed": seed})
            snap = self._snapshot(regime, trained, deliveries, burn)
            for n in f.nets:
                self.prev_snaps[n.id] = n.snapshot()
            self.fail_streak = 0
            self.fault = None
            self.history.append(snap["strip"])
            del self.history[:-HISTORY_CAP]
            self._record_telemetry(snap)
            self._broadcast({"type": "snapshot", "snapshot": snap})
            return snap

    def _intent_spend(self, category, flops, what):
        """Charge flops to the training budget with a journaled event,
        mirroring the experiment ledger. Raises Refused when unfunded:
        the tick is then blocked, never half-executed."""
        flops = int(flops)
        if flops <= 0:
            return
        hold = self.budgets.hold(self.budget_id, "operator",
                                 {"flops": flops})
        self.budgets.charge(hold, {"flops": flops})
        self.intent["spend"][category] += flops
        self.store.event("intent-spend", what=what, flops=flops,
                         category=category)

    def _intent_stream(self, regime):
        streams = self.intent["streams"]
        gen = streams.get(regime)
        if gen is None:
            gen = ienv.live_stream(regime, self.seed_start)
            for _ in range(self.intent["consumed"].get(regime, 0)):
                next(gen)
            streams[regime] = gen
        return gen

    def step_intent(self):
        """One demand tick on the live intent loop. The Forest predicts
        demand, allocates under an operation-bound permit against the
        training budget, observes the outcome, and updates an
        unexecuted monolithic reference (no permits, no spend) for
        comparison. Training runs at block boundaries through the
        same governed Forest path as every other environment."""
        from brainos.authority import Scope
        from brainos.contracts import Refused
        with self.lock:
            f = self.forest
            I = self.intent
            sched = f.seasons.schedule()
            regime = self.pinned or sched[I["block"] % len(sched)]
            self._current_regime = regime
            self._sunlight()
            sends_before = {e.id: e.sends for e in f.edges.values()}
            nflops_before = {n.id: n.flops for n in f.nets}
            eflops_before = {e.id: e.flops for e in f.edges.values()}
            meas_before = f.measure_flops
            trained = []
            if I["tick"] == 0:
                seed = self.seed_start + I["block"]
                _guard_seed(seed)
                before_slots = dict(f.slot_counts)
                self._purge_ghosts()
                f.run_cycle(regime, seed)
                trained = [nid for nid in f.by_id
                           if f.slot_counts[nid] > before_slots[nid]]
                salt_used = f._regime_counts.get(regime, 1) - 1
                self._probe_lift_record(f, regime, seed, salt_used,
                                        trained)
            x, demand = next(self._intent_stream(regime))
            I["consumed"][regime] = I["consumed"].get(regime, 0) + 1
            try:
                nid = f.deploy_choice(regime)
                I["selects"][nid] = I["selects"].get(nid, 0) + 1
                pred = (None if f.probe.get(nid, float("inf")) > 1.0
                        else f.by_id[nid].predict(x))
                self._intent_spend("learn", 200, "cell-predict")
                alloc = (40.0 if pred is None
                         else max(0.0, min(100.0,
                                           pred * ienv.NORM * 1.15)))
                token = self.auth.issue(
                    Scope("effect", "intent-service", "operator",
                          "allocate"))
                op_id = "live:%d:%s:%d" % (I["block"], regime,
                                           I["tick"])
                self.store.journal_effect(op_id, {"allocation": alloc})
                self.auth.check(token, "operator", "effect",
                                "intent-service", "allocate")
                self._intent_spend("action", 100, "allocate-actuation")
                self.store.acknowledge_effect(op_id)
            except Refused:
                I["blocked"] += 1
            else:
                out = ienv.outcome(alloc, demand)
                I["served"] += out["served"]
                I["demanded"] += demand
                I["latencies"].append(out["p95_latency_ms"])
                del I["latencies"][:-HISTORY_CAP]
            # Monolithic reference: same allocator shape, EWMA tracking,
            # computed from the same observations but never executed.
            I["ref_est"] += 0.2 * (demand - I["ref_est"])
            ref_alloc = max(0.0, min(100.0, I["ref_est"] * 1.15))
            ref_out = ienv.outcome(ref_alloc, demand)
            I["ref_served"] += ref_out["served"]
            I["ref_demanded"] += demand
            if I["tick"] % 10 == 0:
                try:
                    before = f.measure_flops
                    probe = ienv.train_block(
                        regime, self.seed_start, salt=500)[1]
                    f.deploy_routed(probe, regime)
                    I["spend"]["measure"] += f.measure_flops - before
                except Refused:
                    pass
            I["ticks"] += 1
            I["tick"] += 1
            if I["tick"] >= ienv.TICKS_PER_REGIME:
                I["tick"] = 0
                I["block"] += 1
            deliveries = {eid: e.sends - sends_before.get(eid, 0)
                          for eid, e in f.edges.items()}
            burn = {
                "cell_train": sum(n.flops - nflops_before.get(n.id, 0)
                                  for n in f.nets),
                "edge_total": sum(e.flops - eflops_before.get(e.id, 0)
                                  for e in f.edges.values()),
                "measured": f.measure_flops - meas_before,
            }
            for k in self.life:
                self.life[k] += burn[k]
            self.manifest["cycles"].append(
                {"cycle": f.cycle, "tick": I["ticks"], "regime": regime,
                 "seed": self.seed_start + I["block"]})
            snap = self._snapshot(regime, trained, deliveries, burn)
            self._record_telemetry(snap)
            for n in f.nets:
                self.prev_snaps[n.id] = n.snapshot()
            self.fail_streak = 0
            self.fault = None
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
        retention = ({nid: _finite_or_none(prev[nid] - cur[nid])
                      for nid in cur if prev.get(nid) is not None}
                     if prev else {})
        self.last_visit[regime] = cur
        spent = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        cum_gain = sum(f.gains.total_gain.values())
        return {
            "competence": {n.id: {
                r: _finite_or_none(f.regime_probe.get(r, {}).get(n.id))
                for r in f.seasons.schedule()} for n in f.nets},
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
            "differentiation": differentiation_index(
                {n.id: {r: f.regime_probe.get(r, {}).get(n.id)
                        for r in f.seasons.schedule()}
                 for n in f.nets}),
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
            if k == "slot-skipped-budget" and rec.get("net"):
                net = rec["net"]
                self.skip_tally[net] = self.skip_tally.get(net, 0) + 1
            if k in ("edge-divergent", "slot-divergent"):
                ent = rec.get("edge") or rec.get("net")
                if ent:
                    self.div_tally[ent] = self.div_tally.get(ent, 0) + 1
                    self.div_waste += _int(rec.get("flops", 0))
            if k in ("edge-promoted", "edge-dormant", "edge-divergent",
                     "edge-retired", "edge-demoted"):
                ent = rec.get("edge")
                if ent:
                    self.verdicts[ent] = {
                        "verdict": rec.get("verdict") or rec.get("reason")
                                   or k,
                        "age": rec.get("age"), "flops": rec.get("flops"),
                        "cycle": rec.get("cycle"), "kind": k}
                    # Attributed to the regime being stepped when the
                    # event was journaled (manifest cycles are numbered
                    # post-increment, so a lookup by event cycle would
                    # miss by one).
                    reg = self._current_regime
                    if reg:
                        self.div_by_regime[reg] = \
                            self.div_by_regime.get(reg, 0) + 1
        return out

    # ---------------- snapshot ----------------
    def _intent_block(self, regime):
        """Live intent status, or None outside the intent environment.
        Everything here traces to the loop's own books; the reference
        is computed, never executed (no permits, no spend)."""
        I = self.intent
        if I is None:
            return None
        avail = I["served"] / max(1e-9, I["demanded"]) \
            if I["demanded"] else None
        ref_avail = I["ref_served"] / max(1e-9, I["ref_demanded"]) \
            if I["ref_demanded"] else None
        lat = sorted(I["latencies"])
        p95 = lat[max(0, int(len(lat) * 0.95) - 1)] if lat else None
        return {"objective": I["objective"], "targets": I["targets"],
                "regime": regime,
                "availability": avail, "target": 0.99,
                "deficit_pp": ((0.99 - avail) * 100
                               if avail is not None else None),
                "p95_latency_ms": p95,
                "ticks": I["ticks"], "blocked": I["blocked"],
                "spend": dict(I["spend"]),
                "budget_spent": self._intent_budget_spent(),
                "reference": {
                    "rule": "ewma-1.15x (unexecuted: no permits, "
                            "no spend, same observations)",
                    "availability": ref_avail},
                "per_cell_selects": dict(I["selects"])}

    def _intent_budget_spent(self):
        try:
            return self.budgets.store.get(
                "budget", self.budget_id)["spent"]["flops"]
        except Exception:
            return 0

    def _snapshot(self, regime, trained, deliveries, burn=None):
        f = self.forest
        maxflops = max((n.flops for n in f.nets), default=1) or 1
        total = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        events = self._tail_events()
        skipped_now = {r.get("net") for r in events
                       if r.get("kind") == "slot-skipped-budget"}
        in_delta, out_delta = {}, {}
        for e in f.edges.values():
            d = deliveries.get(e.id, 0)
            out_delta[e.source] = out_delta.get(e.source, 0) + d
            in_delta[e.target] = in_delta.get(e.target, 0) + d
        disc = {"queue": len(getattr(f, "_discovery", [])),
                "retired": len(getattr(f, "_retired", set()))}
        intent = self.intent
        ticks = intent["ticks"] if intent else 0
        nets = []
        for n in f.nets:
            idle = f.cycle - 1 - f.last_trained[n.id]
            if n.id in trained:
                st = "learning"
            elif n.id in skipped_now:
                st = "skipped-budget"
            elif idle >= 12:
                st = "starving"
            elif in_delta.get(n.id, 0) or out_delta.get(n.id, 0):
                st = "consulting"
            else:
                st = "idle"
            self.net_status[n.id] = st
            nets.append({
                "id": n.id, "params": n.n_params(), "flops": n.flops,
                "hidden": n.n_hidden,
                "experience": n.experience, "gains": n.gains(),
                "mse": _finite_or_none(f.probe[n.id]),
                "rho": _finite_or_none(f.rho[n.id]),
                "slots": f.slot_counts[n.id],
                "trained": n.id in trained,
                "idle_cycles": idle,
                "flops_share": n.flops / max(1, total),
                "size_norm": (n.flops / maxflops) ** 0.5,
                "status": st,
                "skips": self.skip_tally.get(n.id, 0),
                "in_msgs": in_delta.get(n.id, 0),
                "out_msgs": out_delta.get(n.id, 0),
                "lift": self.lift.get(n.id, 0.0),
                "parent": getattr(n, "parent", None),
                "born": getattr(n, "born_cycle", None),
                "selects": (intent["selects"].get(n.id, 0)
                            if intent else 0),
                "intent_contrib": (
                    intent["selects"].get(n.id, 0) / ticks
                    if intent and ticks else None),
                "slot_basis": ("floor-eligible (idle>=4cyc)"
                               if f.cycle - f.last_trained[n.id] >= 4
                               else "rank-only"),
            })
        edges = []
        for e in f.edges.values():
            edges.append({
                "id": e.id, "source": e.source, "target": e.target,
                "state": e.state, "w": e.w, "a": e.a, "b": e.b,
                "sends": e.sends, "delta": deliveries.get(e.id, 0),
                "flops": e.flops, "evidence": e.evidence,
                "contrib": self._edge_contrib(e),
                "divs": self.div_tally.get(e.id, 0),
                "streak": getattr(e, "dormant_streak", 0),
                "born": getattr(e, "born_cycle", 0),
                "verdict": self.verdicts.get(e.id),
                "joint": bool(getattr(e, "joint", False)),
                "jv_len": len(getattr(e, "jv", None) or []),
            })
        promoted = sum(1 for r in events if r.get("kind") == "promoted")
        rejected = sum(1 for r in events if r.get("kind") == "held")
        held_n = sum(1 for r in events if r.get("kind") == "budget-held")
        mses = [n["mse"] for n in nets if n["mse"] is not None]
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
            "avg_mse": (sum(mses) / len(mses)) if mses else None,
            "best_mse": min(mses) if mses else None,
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
        burn = burn or {"cell_train": 0, "edge_total": 0, "measured": 0}
        try:
            all_budgets = self.store.find("budget")
            charged_train = sum(
                b.get("spent", {}).get("flops", 0) for b in all_budgets
                if b.get("id") != f.measure_bid)
            train_caps = sum(
                b.get("capacity", {}).get("flops", 0) for b in all_budgets
                if b.get("id") != f.measure_bid)
        except Exception:
            charged_train, train_caps = budget_train, self.capacity
        resources = {
            "spend_truth": self._charged_vs_metered(self.store),
            "income": self.income if self.sun_on else 0,
            "sun_on": self.sun_on,
            "reserve_cap": self.reserve_cap,
            "reserves": self._reserves(),
            "burn": burn,
            "lifetime_metered": dict(self.life),
            "lifetime_charged_train": charged_train,
            "lifetime_capacity_issued": train_caps,
            "reservations": held_n,
            "audit": self._audit(),
            "store_records": self._store_counts(),
        }
        intent_block = self._intent_block(regime)
        strip = {"cycle": f.cycle, "regime": regime,
                 "avg_mse": metrics["avg_mse"],
                 "active": metrics["active_edges"],
                 "deliveries": metrics["deliveries"],
                 "trained_n": len(trained), "promoted_n": promoted,
                 "skipped_n": len(skipped_now),
                 "div_n": sum(1 for r in events if r.get("kind") in (
                     "edge-divergent", "slot-divergent")),
                 "mse": {n["id"]: n["mse"] for n in nets},
                 "intent_avail": (intent_block["availability"]
                                  if intent_block else None),
                 "blocked": (intent_block["blocked"]
                             if intent_block else 0)}
        window = ([s for s in self.history[-10:]] + [strip])
        learned = [s.get("trained_n", 0) for s in window]
        talked = [s.get("deliveries", 0) for s in window]
        since_learning = 0
        for s in reversed(window):
            if s.get("trained_n", 0):
                break
            since_learning += 1
        freeze = {"frozen": (sum(learned) == 0 and sum(talked) > 0
                             and len(window) >= 5),
                  "cycles_since_learning": since_learning,
                  "window": len(window)}
        return {"net_status_basis": (
                    "stepped cycle: status from this cycle's training"
                    if trained else
                    "poll snapshot: no cycle was stepped for this "
                    "render, so per-net status (learning/starving) is "
                    "provisional — idle_cycles is factual, status is "
                    "carried from the last stepped cycle"),
                "cycle": f.cycle, "regime": regime, "running": self.running,
                "speed": self.speed, "pinned": self.pinned,
                "fault": self.fault, "fail_streak": self.fail_streak,
                "arm": f.arm, "seed_start": self.seed_start,
                "env": self.env_name, "schedule": f.seasons.schedule(),
                "config": {"env": self.env_name,
                           "edge_mode": self.edge_mode,
                           "growth": self.growth,
                           "nets": self.nets_n, "hidden": self.hidden},
                "discovery": disc,
                "nets": nets, "edges": edges, "metrics": metrics,
                "resources": resources, "freeze": freeze,
                "intent": intent_block,
                "sun": {"on": self.sun_on, "income": self.income,
                        "cap": self.reserve_cap},
                "stability": {
                    "div_by_edge": dict(self.div_tally),
                    "div_by_regime": dict(self.div_by_regime),
                    "div_waste_flops": self.div_waste,
                    "quarantines": self.gov_counts.get(
                        "operator-restore-quarantine", 0),
                },
                "events": events, "trained": trained, "strip": strip,
                "history": list(self.history),
                "science": _clean(self.science),
                "science_cycle": getattr(self, "science_cycle", None),
                "science_defs": self.DEFS,
                "competence_history": list(self.competence_history),
                "lineage": _clean(list(self.division.lineage)
                                  if self.division else []),
                "creations": _clean(
                    {"proposals": list(self.creation.proposals[-12:]),
                     "creations": list(self.creation.creations)}
                    if self.creation else None),
                "population_cap": _clean(
                    self.pop_cap.block() if self.pop_cap else None),
                "devops": _clean(
                    {"catalogue": DEVOP_CATALOGUE,
                     "ops": list(self.devops.ops[-16:]),
                     "trial": ({"a": self.devops.trial["a"],
                                "b": self.devops.trial["b"],
                                "campaign": self.devops.trial["campaign"]}
                               if self.devops.trial else None),
                     "archived_pruned": [a["id"] for a in
                                         self.devops.archive],
                     "suspended": [r["id"] for r in
                                   self.devops.suspended],
                     "retired": list(self.devops.retired)}
                    if self.devops else None),
                "tasks": _clean(self.task_learner.block()
                                if self.task_learner else None),
                "telemetry": _clean(self.telemetry.summary()),
                "cyber": CY.soc_block({
                    "env": self.env_name, "regime": regime,
                    "metrics": metrics, "nets": nets, "edges": edges,
                    "resources": resources, "science": _clean(self.science),
                    "telemetry": _clean(self.telemetry.summary())}),
                "coverage": T.coverage(),
                "not_implemented": [
                    "net spawning/division: demo-side DivisionController "
                    "(division.py); src Forest has no spawn mechanism — "
                    "its growth flag only widens hidden units",
                    "lifecycle dorm/wake/retire + peer teaching "
                    "(engine implements them; this live population "
                    "never invokes them)",
                    "scheduler/medium/runtime/cell: in src, not wired "
                    "into this demo loop (see /api/coverage)"]}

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
                sched = self.forest.seasons.schedule()
                if name is not None and name not in sched:
                    raise ValueError("unknown regime for current environment")
                self.pinned = name
                self._op("pin", regime=name)
            elif op == "topup":
                flops = int(args.get("flops", 1_000_000))
                if flops <= 0:
                    raise ValueError("topup must be positive")
                self.capacity += flops
                self.reserve_cap += flops
                avail, _ = self._fund(flops, carry=True)
                self._op("topup", flops=flops, reserve_before=avail)
            elif op == "sunlight":
                if "on" in args:
                    self.sun_on = bool(args["on"])
                if "income" in args:
                    self.income = max(0, int(args["income"]))
                if "cap" in args:
                    self.reserve_cap = max(0, int(args["cap"]))
                self._op("sunlight", on=self.sun_on, income=self.income,
                         cap=self.reserve_cap)
            elif op == "fresh":
                seed = int(args.get("seed_start", self.seed_start + 1000))
                _guard_seed(seed)
                self.seed_start = seed
                edge_mode = str(args.get("edge_mode", self.edge_mode))
                if edge_mode not in EDGE_MODES:
                    raise ValueError("unknown edge mode")
                growth = bool(args.get("growth", self.growth))
                env_name = str(args.get("env", self.env_name))
                if env_name not in ENVIRONMENTS:
                    raise ValueError("unknown environment")
                self.edge_mode, self.growth = edge_mode, growth
                n, h, cap = self.nets_n, self.hidden, self.capacity
                self.store.close()
                self._open_run(n, h, cap, seed, fresh_store=False,
                               edge_mode=edge_mode, growth=growth,
                               env_name=env_name)
                if self.pinned not in self.forest.seasons.schedule():
                    self.pinned = None
                self.history = []
                self.competence_history = []
                self.gov_counts = {}
                self.last_visit = {}
                self.science = {}
                self.life = {"cell_train": 0, "edge_total": 0,
                             "measured": 0}
                self.skip_tally = {}
                self.prev_snaps = {}
                self.net_status = {}
                self.lift = {}
                self.fault = None
                self.fail_streak = 0
                self.div_tally = {}
                self.div_by_regime = {}
                self.div_waste = 0
                self.verdicts = {}
                self.manifest = {"init": self._init_record(),
                                 "cycles": [], "interventions": []}
                self._op("fresh", seed_start=seed, edge_mode=edge_mode,
                         growth=growth, env=env_name)
            elif op == "save":
                name = str(args.get("name", "manual"))
                self._save_checkpoint(name)
                self._op("save", name=name)
            elif op == "restore":
                name = str(args.get("name", "manual"))
                self._restore_checkpoint(name)
                self._op("restore", name=name)
            elif op == "reclaim":
                counts = self._reclaim()
                self._op("reclaim", **counts)
            elif op == "replay":
                depth = int(args.get("cycles", len(self.manifest["cycles"])))
                self._replay(depth)
                self._op("replay", cycles=depth)
            elif op == "telemetry_clear":
                self.telemetry.clear()
                self._op("telemetry-clear")
            elif op == "goal0_run":
                # Governed Goal-0 sequential probe in a temp store;
                # never touches the live DB or spent/sealed seeds.
                # Async: results land in goal0_cache (~1 min).
                started = self._start_goal0_probe()
                self._op("goal0-run", started=started)
            else:
                raise ValueError("unknown op")
            self.fail_streak = 0  # a human is driving; fault clears only
            f = self.forest       # on a successful cycle, never by fiat
            regime = self._regime(f)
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
                "edge_mode": f.edge_mode,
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
                "sun": {"on": self.sun_on, "income": self.income,
                        "cap": self.reserve_cap},
                "life": self.life, "skip_tally": self.skip_tally,
                "div_tally": self.div_tally,
                "div_by_regime": self.div_by_regime,
                "div_waste": self.div_waste,
                "verdicts": self.verdicts,
                "prev_snaps": self.prev_snaps,
                "competence_history": self.competence_history[-HISTORY_CAP:],
                "gov_counts": self.gov_counts,
                "last_visit": self.last_visit,
                "science": self.science,
                "science_cycle": getattr(self, "science_cycle", None),
                "lineage": list(self.division.lineage)
                           if self.division else [],
                "pruned": [a["id"] for a in self.devops.archive]
                          if self.devops else [],
                "nets": {n.id: n.snapshot() for n in f.nets},
                "edges": {e.id: {"snap": e.snapshot(), "state": e.state,
                                 "a": e.a, "b": e.b, "w": e.w,
                                 "version": e.version, "sends": e.sends,
                                 "flops": e.flops, "evidence": e.evidence,
                                 "source": e.source, "target": e.target}
                          for e in f.edges.values()},
                "history": self.history[-HISTORY_CAP:],
                "manifest": self.manifest,
                "intent": ({k: v for k, v in self.intent.items()
                            if k != "streams"}
                           if self.intent is not None else None)}
        CKPT_DIR.mkdir(parents=True, exist_ok=True)
        self._ckpt_path(name).write_text(json.dumps(_clean(data)),
                                         encoding="utf-8")

    def _restore_checkpoint(self, name):
        data = _clean(json.loads(self._ckpt_path(name).read_text(
            encoding="utf-8")))
        init = data["init"]
        self.nets_n, self.hidden = init["nets"], init["hidden"]
        self.capacity = data["capacity"]
        self.seed_start = init["seed_start"]
        self.edge_mode = init.get("edge_mode", "learned")
        self.growth = init.get("growth", False)
        env_name = init.get("env", "seasons")
        if env_name not in ENVIRONMENTS:
            env_name = "seasons"
        self.store.close()
        self._open_run(self.nets_n, self.hidden, self.capacity,
                       self.seed_start, fresh_store=False,
                       measure_bid=data.get("measure_bid"),
                       edge_mode=self.edge_mode, growth=self.growth,
                       env_name=env_name)
        f = self.forest
        f.measure_flops = _int(data.get("measure_flops", 0))
        f.regime_probe = {
            k: {nk: _num(nv, float("inf")) for nk, nv in v.items()}
            for k, v in data.get("regime_probe", {}).items()}
        f._regime_counts = {k: _int(v)
                            for k, v in data.get("regime_counts", {}).items()}
        f._stale = data.get("stale", {}) or {}
        g = data.get("gains", {}) or {}
        f.gains.total_gain = {k: _num(v)
                              for k, v in g.get("total_gain", {}).items()}
        f.gains.total_cost = {k: _num(v)
                              for k, v in g.get("total_cost", {}).items()}
        f.gains.samples = {k: _int(v)
                           for k, v in g.get("samples", {}).items()}
        nets_data = data.get("nets", {}) or {}
        # Recreate divided children first (demo-side division): the
        # base population was rebuilt at init size, children return
        # via lineage, then every net restores its saved weights.
        if self.division is not None:
            from brainos.nets import TinyNet
            for rec in data.get("lineage", []) or []:
                cid = rec.get("child")
                if cid in (data.get("pruned") or []):
                    continue  # pruned nodes stay pruned after restore
                if cid and cid not in f.by_id and cid in nets_data:
                    child = TinyNet(cid, 4, self.hidden,
                                    1000 + len(f.nets))
                    self.division.register_child(
                        f, child, rec.get("parent"),
                        _int(rec.get("born", 0)), rec.get("reason", ""),
                        rec.get("evidence") or {}, governed=False)
            # register_child appends; restore checkpoint lineage once
            self.division.lineage = list(data.get("lineage", []) or [])
        for n in f.nets:
            if n.id in nets_data:
                n.restore(nets_data[n.id])
        edges_data = data.get("edges", {}) or {}
        for eid, ed in edges_data.items():
            if eid not in f.edges:
                continue
            e = f.edges[eid]
            e.restore(ed.get("snap", {}) or {})
            e.state = ed.get("state", "dormant")
            e.a, e.b = ed.get("a"), ed.get("b")
            e.w, e.version, e.sends = (_num(ed.get("w")),
                                       _int(ed.get("version")),
                                       _int(ed.get("sends")))
            e.flops = _int(ed.get("flops"))
            e.evidence = ed.get("evidence", {}) or {}
        f.rho = {k: _num(v) for k, v in data["rho"].items()}
        f.last_trained = {k: _int(v, -10)
                          for k, v in data["last_trained"].items()}
        f.slot_counts = {k: _int(v)
                         for k, v in data["slot_counts"].items()}
        f.probe = {k: _num(v, float("inf"))
                   for k, v in data["probe"].items()}
        f.cycle = _int(data.get("cycle", 0))
        self.spent_base = int(data.get("spent_base", 0))
        self.pinned = data.get("pinned")
        sun = data.get("sun", {})
        self.sun_on = bool(sun.get("on", True))
        self.income = int(sun.get("income", 350000))
        self.reserve_cap = int(sun.get("cap", data.get("capacity",
                                                       self.capacity)))
        self.life = {k: int(v) for k, v in
                     data.get("life", {"cell_train": 0, "edge_total": 0,
                                       "measured": 0}).items()}
        self.skip_tally = {k: int(v)
                           for k, v in data.get("skip_tally", {}).items()}
        self.div_tally = {k: int(v)
                          for k, v in data.get("div_tally", {}).items()}
        self.div_by_regime = {k: int(v)
                              for k, v in data.get("div_by_regime", {}).items()}
        self.div_waste = _int(data.get("div_waste", 0))
        self.verdicts = data.get("verdicts", {}) or {}
        self.prev_snaps = data.get("prev_snaps", {})
        self.competence_history = data.get("competence_history", [])
        self.gov_counts = {k: int(v)
                           for k, v in data.get("gov_counts", {}).items()}
        self.last_visit = data.get("last_visit", {})
        self.science = data.get("science", {})
        if data.get("science_cycle") is not None:
            self.science_cycle = data["science_cycle"]
        self.history = data.get("history", [])
        self.manifest = data.get("manifest", {"init": init, "cycles": [],
                                              "interventions": []})
        saved_intent = data.get("intent")
        if saved_intent and self.intent is not None:
            for k in ("served", "demanded", "blocked", "ticks",
                      "block", "tick", "selects", "ref_est",
                      "ref_served", "ref_demanded", "spend",
                      "consumed", "latencies"):
                if k in saved_intent:
                    self.intent[k] = saved_intent[k]
            self.intent["streams"] = {}
        # Quarantine runs last: it bumps gov_counts, which the rebuild
        # above would otherwise overwrite.
        self._quarantine(f, data)
        row = self.store.db.execute("SELECT MAX(seq) FROM events").fetchone()
        self.last_seq = row[0] or 0

    def _quarantine(self, f, data):
        """Repair entities whose restored weights are non-finite.

        A diverged candidate can poison a checkpoint before the engine
        guard existed (or before it could run): NaN/inf/None weights
        would crash every future journal write. Destroyed params carry
        no information, so quarantine replaces exactly those entities,
        preferring their last-known-good state over day-zero init:
        per-edge pre-training snapshots ride in the checkpoint itself,
        and previous-cycle net snapshots persist as prev_snaps. Day-zero
        deterministic re-init is the last resort. Everything recoverable
        is kept; nothing is silently fabricated.
        """
        def _all_finite(vals):
            return all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) for v in vals)

        def _finite_net_snap(s):
            try:
                flat = ([v for row in s["w1"] for v in row]
                        + list(s["b1"]) + list(s["w2"])
                        + [s["b2"]] + list(s["mask"]))
            except (KeyError, TypeError):
                return False
            return _all_finite(flat)

        quarantined = []
        sources = {}
        init = data.get("init", {}) or {}
        seed = init.get("seed_start", self.seed_start)
        hidden = init.get("hidden", self.hidden)
        edge_mode = data.get("edge_mode", f.edge_mode)
        edges_data = data.get("edges", {}) or {}

        def _edge_finite(ee):
            if not _all_finite([ee.a, ee.b, ee.w]):
                return False
            if getattr(ee, "joint", False):
                flat = list(getattr(ee, "jv", None) or [])
                flat.append(getattr(ee, "jb0", None))
                if not _all_finite(flat):
                    return False
            return True
        for i, n in enumerate(f.nets):
            s = n.snapshot()
            flat = ([v for row in s["w1"] for v in row] + list(s["b1"])
                    + list(s["w2"]) + [s["b2"]] + list(s["mask"]))
            if _all_finite(flat):
                continue
            prev = (self.prev_snaps or {}).get(n.id)
            if prev and _finite_net_snap(prev):
                n.restore(prev)
                sources[n.id] = "last-good-prev-cycle"
            else:
                n.restore(TinyNet(n.id, 4, hidden, seed * 100 + i)
                          .snapshot())
                sources[n.id] = "day-zero-init"
            quarantined.append(n.id)
        for eid, e in f.edges.items():
            if _edge_finite(e):
                continue
            good = (edges_data.get(eid, {}) or {}).get("snap")
            restored = False
            if good:
                try:
                    e.restore(good)
                    restored = _edge_finite(e)
                except (KeyError, TypeError):
                    restored = False
            if restored:
                e.state = "dormant"
                sources[eid] = "last-good-pre-training-snap"
            else:
                fresh = EdgeAdapter(eid, e.source, e.target,
                                    seed=edge_seed(seed, eid),
                                    fixed=(edge_mode == "fixed"),
                                    joint=bool(getattr(e, "joint", False)),
                                    n_in=getattr(e, "n_in", 4) or 4)
                snap = fresh.snapshot()
                e.restore(snap)
                e.a, e.b, e.w = snap["a"], snap["b"], snap["w"]
                e.state = "dormant"
                sources[eid] = "day-zero-init"
            quarantined.append(eid)
        if quarantined:
            with self.store.transaction():
                self.store.event("operator-restore-quarantine",
                                 cycle=f.cycle, entities=quarantined,
                                 sources=sources,
                                 reason="non-finite-weights-in-checkpoint")
            # Counted here, not via the journal tail: restore resets
            # last_seq past this event, so the incremental tail reader
            # would never see it (and must not double-count it later).
            self.gov_counts["operator-restore-quarantine"] = \
                self.gov_counts.get("operator-restore-quarantine", 0) + 1
        return quarantined

    def _replay(self, depth):
        """Rebuild from the manifest init and deterministically re-execute
        the recorded (regime, seed) sequence, fast, then resume live."""
        cycles = self.manifest["cycles"][:max(0, depth)]
        init = self.manifest["init"]
        self.store.close()
        self._open_run(init["nets"], init["hidden"], init["capacity"],
                       init["seed_start"], fresh_store=False,
                       edge_mode=init.get("edge_mode", "learned"),
                       growth=init.get("growth", False),
                       env_name=init.get("env", "seasons"))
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
            self._purge_ghosts()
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
            f = self.forest
            net = f.by_id[net_id]
            samples = []
            for x in self.cell_samples:
                y, h, _ = net._forward(x)
                samples.append({"x": list(x), "h": list(h), "y": y})
            # Incoming learned messages, evaluated on the same label-blind
            # samples with the CURRENT adapter weights. c = w*(a*z+b) is
            # the edge's actual contribution to this net's output.
            in_messages = []
            for e in f.edges.values():
                if e.target != net_id:
                    continue
                src = f.by_id[e.source]
                per = []
                for s in samples:
                    z = src.predict(s["x"])
                    m = e.a * z + e.b
                    per.append({"z": z, "m": m,
                                "c": e.contribute(s["x"], m)
                                if e.state == "active" else 0.0})
                in_messages.append({"edge": e.id, "source": e.source,
                                    "state": e.state, "w": e.w, "a": e.a,
                                    "b": e.b, "sends": e.sends,
                                    "joint": bool(getattr(e, "joint", False)),
                                    "jv_len": len(getattr(e, "jv", None) or []),
                                    "per_sample": per})
            # Recent parameter change vs the previous cycle's snapshot.
            delta = None
            prev = self.prev_snaps.get(net_id)
            cur = net.snapshot()
            if prev:
                def _l2(a, b):
                    if isinstance(a, list):
                        return sum((_l2(x, y) ** 2 for x, y in zip(a, b))) ** 0.5
                    return abs(a - b)
                delta = {"w": _l2(cur["w1"], prev["w1"])
                         + _l2(cur["w2"], prev["w2"])
                         + _l2(cur["b1"], prev["b1"])
                         + abs(cur["b2"] - prev["b2"]),
                         "mask_l1": sum(abs(a - b) for a, b in
                                        zip(cur["mask"], prev["mask"])),
                         "flops": cur["flops"] - prev["flops"],
                         "experience": (cur["experience"]
                                        - prev["experience"])}
            mse_series = [h["mse"].get(net_id)
                          for h in self.history[-HISTORY_CAP:]]
            return {"id": net.id, "params": net.n_params(),
                    "cycle": f.cycle,
                    "flops": net.flops, "experience": net.experience,
                    "gains": net.gains(), "mask": list(net.mask),
                    "w1": [list(r) for r in net.w1], "b1": list(net.b1),
                    "w2": list(net.w2), "b2": net.b2,
                    "mse": _finite_or_none(f.probe[net.id]),
                    "rho": _finite_or_none(f.rho[net.id]),
                    "samples": samples,
                    "in_messages": in_messages, "param_delta": delta,
                    "status": self.net_status.get(net_id, "unknown"),
                    "skips": self.skip_tally.get(net_id, 0),
                    "idle_cycles": f.cycle - f.last_trained[net_id],
                    "slots": f.slot_counts[net_id],
                    "regime_history": {
                        r: _finite_or_none(
                            f.regime_probe.get(r, {}).get(net_id))
                        for r in f.seasons.schedule()},
                    "mse_series": mse_series}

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

    def handle_one_request(self):
        # Browsers routinely abort idle keep-alive/SSE connections;
        # that is not a server event worth a traceback.
        try:
            super().handle_one_request()
        except (ConnectionAbortedError, ConnectionResetError,
                BrokenPipeError):
            self.close_connection = True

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
                    regime = ENGINE._regime(f)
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
                        regime = ENGINE._regime(f)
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
            elif url.path.startswith("/api/history/"):
                ent_id = url.path.rsplit("/", 1)[-1]
                self._send(200, json.dumps(ENGINE.entity_history(ent_id)))
            elif url.path == "/api/telemetry":
                with ENGINE.lock:
                    body = {"summary": ENGINE.telemetry.summary(),
                            "coverage": T.coverage(),
                            "kernel": ENGINE._kernel_extra(),
                            "goal0_cached": ENGINE.goal0_cache is not None,
                            "goal0_status": ENGINE.goal0_status}
                self._send(200, json.dumps(_clean(body)))
            elif url.path == "/api/telemetry/history":
                q = parse_qs(url.query)
                limit = int(q.get("limit", ["120"])[0])
                self._send(200, json.dumps(_clean(
                    ENGINE.telemetry.history(limit))))
            elif url.path == "/api/telemetry/export":
                q = parse_qs(url.query)
                fmt = q.get("format", ["jsonl"])[0]
                if fmt == "csv":
                    self._send(200, ENGINE.telemetry.export_csv(),
                               "text/csv")
                elif fmt == "json":
                    self._send(200, ENGINE.telemetry.export_json())
                else:
                    self._send(200, ENGINE.telemetry.export_jsonl(),
                               "text/plain")
            elif url.path == "/api/diagnostics":
                last = ENGINE.telemetry.latest() or {}
                self._send(200, json.dumps(_clean({
                    "diagnostics": last.get("diagnostics") or [],
                    "goal0": (ENGINE.goal0_cache or {}).get(
                        "diagnostics") or [],
                    "cycle": last.get("cycle")})))
            elif url.path == "/api/coverage":
                self._send(200, json.dumps(T.coverage()))
            elif url.path == "/api/goal0":
                q = parse_qs(url.query)
                if q.get("run", ["0"])[0] == "1":
                    ENGINE._start_goal0_probe()
                if ENGINE.goal0_cache is None:
                    if ENGINE.goal0_status != "running":
                        ENGINE._start_goal0_probe()
                    self._send(202, json.dumps(
                        {"status": ENGINE.goal0_status,
                         "note": "probe running in background (~1 min); "
                                 "poll /api/goal0"}))
                else:
                    probe = dict(ENGINE.goal0_cache)
                    probe["status"] = ENGINE.goal0_status
                    if q.get("rows", ["0"])[0] != "1":
                        probe.pop("rows", None)  # summary by default
                    self._send(200, json.dumps(_clean(probe)))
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
    # Crash-loop breaker: a faulting engine must halt loudly, not spin.
    # Five consecutive step failures auto-pause the run, journal one
    # operator-auto-pause event, and surface the fault in the UI.
    # A manual Step (fresh salt, journaled) or any operator control can
    # resume from there; a successful cycle clears everything.
    while True:
        if engine.running:
            try:
                engine.step_one()
            except Exception as exc:  # noqa: BLE001 — breaker below
                import traceback
                print("step failed:", exc, file=sys.stderr)
                traceback.print_exc()
                engine.fail_streak += 1
                if engine.fail_streak == 5:
                    engine.fault = {"message": str(exc)[:200],
                                    "cycle": engine.forest.cycle,
                                    "streak": engine.fail_streak}
                    try:
                        engine.control("pause", {})
                    finally:
                        try:
                            engine._op("auto-pause",
                                       reason=engine.fault["message"])
                        except Exception:
                            pass
                        print("breaker tripped @ cycle %d: %s"
                              % (engine.forest.cycle, exc), file=sys.stderr)
        time.sleep(max(0.05, engine.tick / max(0.1, engine.speed)))


def main():
    global ENGINE
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8077)
    ap.add_argument("--nets", type=int, default=1,
                    help="founder sensors; cyber populations self-divide "
                         "on measured evidence up to the division cap")
    ap.add_argument("--env", default="cyber", choices=sorted(ENVIRONMENTS))
    ap.add_argument("--edge-mode", default="dynamic", choices=EDGE_MODES)
    ap.add_argument("--growth", action="store_true")
    ap.add_argument("--no-divide", action="store_true",
                    help="disable demo-side self-division")
    args = ap.parse_args()
    ENGINE = Engine(nets=args.nets, env_name=args.env,
                    edge_mode=args.edge_mode, growth=args.growth,
                    divide=not args.no_divide)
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

