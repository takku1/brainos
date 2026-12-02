"""BrainOS Live Developmental Observatory — demo server (stdlib only).

A continuously running window into the actual developmental ecology, not a
report on a finished run. A background thread steps a real Forest (the
slice-1b experimental engine) cycle by cycle; the browser receives a live
snapshot over SSE and sends operator interventions back over REST.

Everything displayed traces to real engine state: journaled store events,
measured edge deliveries, metered flops, held-probe MSE. Governed population
changes, lifecycle dormancy/wake/retirement and peer teaching are wired
through the demo's developmental controls. Structural growth and dynamic
discovery exist behind flags: enable them on a fresh population.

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
import signal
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

from brainos.app.runtime import Runtime  # noqa: E402
from brainos.kernel.authority import Authority, Scope  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
from brainos.ecology.complement import (complementarity_index,  # noqa: E402
                                differentiation_index, error_report,
                                pearson)
from brainos.ecology.controls import ENVS  # noqa: E402
from brainos.ecology.edges import EdgeAdapter  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.forest import Forest, edge_seed  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.ecology.seasons import QUAL_SEEDS, Seasons  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402

import intent0_env as ienv  # noqa: E402  (demo-local, side-effect free)
import telemetry as T  # noqa: E402  (demo-local telemetry overhaul)
import cyber as CY  # noqa: E402  (demo-only SOC translation)
from cyber_env import CyberSeasons, ProceduralCyber  # noqa: E402
from division import DivisionController  # noqa: E402  (demo-only)
import tasks as TSK  # noqa: E402  (demo-only task learning)
from creation import CreationController  # noqa: E402  (demo-only)
from devops import OPERATIONS as DEVOP_CATALOGUE, DevOps  # noqa: E402
from population_cap import AdaptiveCap  # noqa: E402  (demo-only)


ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".observatory"
DB_PATH = WORK / "live.db"
CKPT_DIR = WORK / "checkpoints"
DEMO_SEED_START = 1001

from observatory._shared import (DEVELOPMENT_MODES, EDGE_MODES, ENVIRONMENTS,  # noqa: E402
                                BURN_KEYS, HISTORY_CAP, PROBE_REFRESH, IntentService, _clean,
                                _finite_or_none, _guard_seed, _int, _num)
from observatory.devops import DevopsMixin  # noqa: E402
from observatory.development import MeasuredDevelopmentMixin  # noqa: E402
from observatory.discovery import DiscoveryMixin  # noqa: E402
from observatory.intent import IntentMixin  # noqa: E402
from observatory.persistence import PersistenceMixin  # noqa: E402
from observatory.readouts import ReadoutsMixin  # noqa: E402
from observatory.runtime_bridge import (  # noqa: E402
    runtime_summary, sync_runtime, tick_runtime)
from observatory.self_regulation import OrganismRegulator  # noqa: E402
from observatory.responsibility import ResponsibilityRouter  # noqa: E402
from brainos.cognition.devmemory import DevelopmentalMemory  # noqa: E402
from observatory.framework import FrameworkServices  # noqa: E402


class Engine(MeasuredDevelopmentMixin, DiscoveryMixin, DevopsMixin, IntentMixin,
             ReadoutsMixin, PersistenceMixin):
    """Owns one Forest and steps it forever. All mutation under self.lock."""

    def __init__(self, nets=7, hidden=6, capacity=8_000_000,
                 seed_start=DEMO_SEED_START, edge_mode="learned",
                 growth=False, env_name="seasons", divide=False,
                 development="measured", cyber_mode=None, training_workers=None):
        if env_name not in ENVIRONMENTS:
            raise ValueError("unknown environment")
        if development not in DEVELOPMENT_MODES:
            raise ValueError("unknown development mode")
        if edge_mode not in EDGE_MODES:
            raise ValueError("unknown edge mode")
        # Paths are read once from the module config at construction
        # (tests point WORK/DB_PATH/CKPT_DIR at a temp dir first);
        # mixins use these attributes, never the globals.
        self.work, self.db_path, self.ckpt_dir = WORK, DB_PATH, CKPT_DIR
        self.work.mkdir(parents=True, exist_ok=True)
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)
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
        # measured: src ForestDevelopment (default). legacy: the demo
        # DevOps/Division/Creation controllers, kept as a comparison arm.
        self.development = development
        self.cyber_mode = cyber_mode or ("procedural" if development == "measured" else "fixture")
        if self.cyber_mode not in ("procedural", "fixture"):
            raise ValueError("unknown cyber mode")
        default_workers = 2 if env_name == "cyber" and development == "measured" else 1
        self.training_workers = default_workers if training_workers is None else training_workers
        if type(self.training_workers) is not int or not 1 <= self.training_workers <= 32:
            raise ValueError("training_workers must be an integer in 1..32")
        self.env_name = env_name
        self.started_at = time.time()
        self.step_ms_recent = []
        self._probe_sig = {}   # (campaign, cell) -> (signature, visits)
        self.probe_stats = None
        self._rt_clock = 1.0
        self.auto_regulate = True
        self._last_probe_samples = None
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
        self.science_cycle = None
        self.manifest = {"init": self._init_record(),
                         "cycles": [], "interventions": []}
        # Demo-side sunlight: recurring income into a bounded reserve,
        # implemented ONLY with the existing Budgets API (Budgets.fund on
        # the one live training budget). No src/ semantics are touched,
        # so the fixed-budget experiments are unchanged.
        self.sun_on = True
        self.income = 350000
        # Live-demo economics (not frozen evidence): consultation may use
        # at most comm_share of per-cycle income from the training
        # budget, so messages (phase 1) cannot crowd out training slots;
        # None restores the historical unlimited behaviour. The full
        # science block (per-edge removal tests) is the most expensive
        # instrument and runs every science_every cycles.
        self.comm_share = 0.35
        # Phase-1 edge evidence work (revalidation + candidate gating)
        # gets its own share of income; past it, edges are revalidated
        # on a rotating later cycle. Without this cap a grown edge
        # population spent all income before any cell trained (live
        # run, cycles ~10950+: cell-train 0, every slot budget-skipped).
        self.evidence_share = 0.35
        self.science_every = 5
        self.reserve_cap = capacity
        self.life = dict.fromkeys(BURN_KEYS, 0)
        self.skip_tally = {}   # net_id -> lifetime slot-skips
        # Per-cycle cell training spend for the last SPEND_WINDOW
        # cycles; concentration (HHI) is computed on this window, not
        # on lifetime flops (lifetime shares rank cells by AGE: the one
        # cell surviving from cycle 0 held 83% while spend was shared).
        self.recent_cell_spend = []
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
                "env": self.env_name, "divide": self.divide_flag,
                "cyber_mode": self.cyber_mode,
                "training_workers": self.training_workers}

    def _regime(self, f=None):
        """Current demand regime, following the environment's own
        schedule at any length (Seasons has six seasons, control
        environments run a single main regime)."""
        f = f or self.forest
        if hasattr(f.seasons, "regime_at"):
            # Snapshot reads do not advance simulator state. The stepping
            # path updates the environment's working set before calling us.
            return self.pinned or f.seasons.current
        sched = f.seasons.schedule()
        return self.pinned or sched[f.cycle % len(sched)]

    def _expire_contexts(self):
        from observatory.contexts import expire_contexts
        expire_contexts(self)

    def _scenario_intel(self, regime):
        env = self.forest.seasons
        if self.env_name == "cyber" and hasattr(env, "intel"):
            return env.intel(regime)
        return CY.INTEL.get(regime, CY.INTEL["baseline"])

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
            return self.store.count()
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
        db = self.store.db
        try:
            pend = db.execute(
                "SELECT COUNT(*) FROM effects WHERE state='PENDING'").fetchone()[0]
            total = db.execute("SELECT COUNT(*) FROM effects").fetchone()[0]
            events = self.store.event_count()
        except Exception:
            pend, total, events = None, None, None
        try:
            db_bytes = (sum(p.stat().st_size for p in (
                self.db_path, self.db_path.with_suffix(".db-wal")) if p.exists())
                if self.db_path.exists() else None)
        except Exception:
            db_bytes = None
        try:
            # Classified inside SQLite: permits and holdings are the two
            # fastest-growing kinds, so decoding them per cycle dominated
            # the live step. Permits carry "expires" (not "expires_at").
            now = self.runtime.clock()
            p_active, p_revoked, p_expired = db.execute(
                "SELECT"
                " COALESCE(SUM(r = 0 AND e > ?), 0),"
                " COALESCE(SUM(r = 1), 0),"
                " COALESCE(SUM(r = 0 AND e <= ?), 0)"
                " FROM (SELECT COALESCE(json_extract(body,'$.revoked'),0) AS r,"
                "              COALESCE(json_extract(body,'$.expires'),0) AS e"
                "       FROM records WHERE kind='permit')", (now, now)).fetchone()
            h_live, h_all = db.execute(
                "SELECT COALESCE(SUM(json_extract(body,'$.state') = 'HELD'), 0),"
                " COUNT(*) FROM records WHERE kind='holding'").fetchone()
            h_term = h_all - h_live
        except Exception:
            p_active = p_revoked = p_expired = h_live = h_term = None
        try:
            ckpts = list(self.ckpt_dir.glob("*.json"))
            ckpt_count = len(ckpts)
            ckpt_bytes = sum(p.stat().st_size for p in ckpts)
        except Exception:
            ckpt_count, ckpt_bytes = 0, 0
        ms = sorted(self.step_ms_recent)
        step_ms = ({
            "last": round(self.step_ms_recent[-1], 2),
            "p50": round(ms[len(ms) // 2], 2),
            "p95": round(ms[min(len(ms) - 1, int(0.95 * len(ms)))], 2),
        } if ms else {"last": None, "p50": None, "p95": None})
        return {"effects_pending": pend, "effects_total": total,
                "journal_events": events, "db_bytes": db_bytes,
                "store_records": self._store_counts(),
                "permits_active": p_active, "permits_revoked": p_revoked,
                "permits_expired": p_expired,
                "holdings_live": h_live, "holdings_terminal": h_term,
                "ckpt_count": ckpt_count, "ckpt_bytes": ckpt_bytes,
                "step_ms": step_ms}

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
        created_ids = {r["child"] for r in self.division.lineage} if self.division else set()
        health = {
            "has_data": bool(rec),
            "audit_balanced": kernel.get("audit_balanced"),
            "fault": snap.get("fault"),
            "starving": sum((n.get("idle_cycles") or 0) >= 12 for n in nets),
            "reserves_frac": ((resources.get("reserves") or 0)
                              / max(1, resources.get("reserve_cap")
                                    or 1)),
            "utilisation": (sum(1 for n in nets
                                if (n.get("slots") or 0) > 0)
                            / max(1, len(nets))),
            # Alive fraction of everything ever created — not
            # created/(created+pruned), which passed at 0.55 while
            # 4 of 5 children had already been pruned (live run).
            "child_survival": (sum(n["id"] in created_ids for n in nets)
                               / max(1, len(created_ids))),
        }
        self.pop_cap.review((snap.get("cycle") or 0), health)

    def _record_telemetry(self, core):
        """Reduce + store one cycle record (monitor only: a failure here
        must never break the live cycle)."""
        try:
            self.telemetry.record_snapshot(core, self._kernel_extra())
        except Exception:
            pass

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

    def entity_history(self, entity_id, limit=60):
        """Evolutionary-archive readout for one cell or edge: every
        journaled event mentioning it, most recent last, capped."""
        with self.lock:
            hist = self.forest.history_for(entity_id)
        return _clean(hist[-limit:])

    def _existing_budget(self, budget_id, role):
        """Resume a checkpointed budget if this store holds it. A
        checkpoint copied into another store cannot name its budgets;
        journal that and let construction issue a fresh one."""
        if not budget_id:
            return None
        try:
            if not self.store.get("budget", budget_id).get("retired"):
                return budget_id
        except Refused:
            pass
        self.store.event("budget-reissued", role=role, missing=budget_id)
        return None

    def _open_run(self, nets, hidden, capacity, seed_start, fresh_store,
                  measure_bid=None, edge_mode="learned", growth=False,
                  env_name="seasons", runtime_budget_id=None,
                  train_budget_id=None, rt_clock=None, discovery_state=None):
        if env_name not in ENVIRONMENTS:
            raise ValueError("unknown environment")
        if fresh_store and self.db_path.exists():
            self.db_path.unlink()
            for suffix in (".db.lock", ".db-wal", ".db-shm", ".db-journal"):
                side = self.db_path.with_suffix(suffix)
                if side.exists():
                    side.unlink()
        _guard_seed(seed_start)
        # The runtime clock drives permit expiry and scheduler deadlines,
        # so it must continue across restarts, never restart at 1.0.
        self._rt_clock = 1.0 if rt_clock is None else float(rt_clock)
        resumed_from = None
        if runtime_budget_id:
            try:
                self.runtime = Runtime(str(self.db_path), clock=lambda: self._rt_clock,
                                       resume_budget_id=runtime_budget_id)
                resumed_from = runtime_budget_id
            except Refused:
                # A checkpoint copied into a different store cannot name
                # that store's budget; issue a fresh one and journal it.
                pass
        if resumed_from is None:
            self.runtime = Runtime(str(self.db_path), clock=lambda: self._rt_clock,
                                   capacity={"ticks": 10 ** 9})
        self.store = self.runtime.store
        if runtime_budget_id and resumed_from is None:
            self.store.event("runtime-budget-reissued", missing=runtime_budget_id,
                             issued=self.runtime.budget_id)
        self.auth = self.runtime.authority
        self.budgets = self.runtime.budgets
        self.spent_base = 0
        self.env_name = env_name
        resume_train = self._existing_budget(train_budget_id, "train")
        measure_bid = self._existing_budget(measure_bid, "measure")
        self.forest, self.budget_id = self.runtime.open_forest(
            n_nets=nets, hidden=hidden, arm="F-E", edge_mode=edge_mode,
            growth=growth, seed=seed_start, resume_budget_id=resume_train,
            measure_bid=measure_bid,
            capacity=None if resume_train else {"flops": capacity},
            seasons=(ProceduralCyber() if env_name == "cyber"
                     and self.cyber_mode == "procedural" else ENVIRONMENTS[env_name]()))
        self.forest.training_workers = self.training_workers
        self.organ_reg = OrganismRegulator(
            auto_regulate=getattr(self, "auto_regulate", True))
        # Responsibility routing (doc 90): on a campaign's cycle only its
        # owners train, so training diets differ and cells differentiate.
        # Contextual developmental memory (doc 91): latent traces of
        # pruned/suspended cells (restorable) and soft, decaying
        # penalties for routing moves that were reverted.
        self.devmem = DevelopmentalMemory()
        self.router = ResponsibilityRouter(
            enabled=getattr(self, "routing", True), memory=self.devmem)
        sync_runtime(self.runtime, self.forest)
        row = self.store.db.execute("SELECT MAX(seq) FROM events").fetchone()
        self.last_seq = row[0] or 0
        self._last_events = []
        # Population ceiling is adaptive: earns slow increases
        # (population_cap.py), never unblocked outright.
        grows = getattr(self, "divide_flag", False) or env_name == "cyber"
        self.pop_cap = AdaptiveCap() if grows else None
        # Demo task layer (cyber only): learn to DO tasks against a
        # simulated estate. Real connectors refuse until configured.
        self.task_learner = TSK.TaskLearner() if (
            env_name == "cyber") else None
        self.task_connector = TSK.SimulatedConnector()
        self.division = self.creation = self.devops = self.develop = None
        if grows and getattr(self, "development", "measured") == "legacy":
            # Comparison arm: demo-side division / creation / DevOps.
            self.division = DivisionController(max_pop=self.pop_cap)
            self.creation = CreationController(self.division,
                                               max_pop=self.pop_cap)
            self.devops = DevOps(self.creation, self.division,
                                 trial_horizon=4 * 5 * len(
                                     self.forest.seasons.schedule()))
            # Structural mutations are governed or do not happen.
            self.division.governor = self._structure_governor
        elif grows:
            # Default: the general src DevelopmentLoop decides structure
            # from measured pressure and commits it through the governed
            # structure API (src/brainos/ecology/forest_development.py).
            self._init_measured_development()
        # Live concept discovery (doc 99) beside the cyber forest.
        self.discovery = None
        if env_name == "cyber":
            try:
                self._init_discovery(discovery_state)
            except (Refused, KeyError, TypeError, ValueError) as exc:
                self.store.event("discovery-state-discarded", why=str(exc))
                self._init_discovery()
        if env_name == "intent":
            self._init_intent()
        else:
            self.intent = None
        self.framework = FrameworkServices(self)
        self._retire_orphan_budgets()
        self._reclaim()     # terminal holdings and dead permits from before

    def _live_budget_ids(self):
        live = {self.runtime.budget_id, self.budget_id, self.forest.measure_bid,
                getattr(self.runtime, "flops_pool_id", None),
                (self.discovery or {}).get("budget_id")}
        live |= self._checkpoint_budget_ids()   # restorable later
        live.discard(None)
        for bid in list(live):           # pools these were carved from
            while bid:
                try:
                    bid = self.store.get("budget", bid).get("parent")
                except Refused:
                    break
                if bid:
                    live.add(bid)
        return live

    def _checkpoint_budget_ids(self):
        """Budgets named by any saved checkpoint: a restore may resume
        them at any time, so they are never orphans."""
        ids = set()
        for path in self.ckpt_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            ids.update(data.get(k) for k in (
                "runtime_budget_id", "train_budget_id", "measure_bid"))
            ids.add((data.get("concept_discovery") or {}).get("budget_id"))
        return ids

    def _retire_orphan_budgets(self):
        """Withdraw root pools no live component can reach.

        Earlier builds minted a fresh training budget on every income
        cycle, and every restore issued fresh ones beside the checkpointed
        pools; each abandoned pool still showed spendable available.
        Retirement (Budgets.retire) keeps their figures for lifetime
        accounting but closes them to holds, carves and funding. One
        transaction for the sweep; a pool with a live reservation is
        left open and journaled. Returns the number retired.
        """
        live = self._live_budget_ids()
        rows = self.store.db.execute(
            "SELECT id FROM records WHERE kind='budget'"
            " AND json_extract(body,'$.parent') IS NULL"
            " AND COALESCE(json_extract(body,'$.retired'),0)=0").fetchall()
        orphans = [bid for (bid,) in rows if bid not in live]
        retired = 0
        with self.store.transaction():
            for bid in orphans:
                rec = self.store.get("budget", bid)
                try:
                    retired += self.budgets.retire(
                        bid, rec.get("principal"), reason="orphaned pool")
                except Refused as exc:
                    self.store.event("budget-retire-skipped", budget=bid,
                                     why=str(exc))
        if retired:
            self.store.event("orphan-budgets-retired", count=retired)
        return retired

    def _coverage(self):
        rows = T.coverage()
        if getattr(self, 'framework', None) is None:
            return rows
        mapping = {
            'cognition.epistemic': ('live', 'bounded governed validation research, retained observations and request queue'),
            'cognition.reliability': ('partial', 'verified simulated task outcome scoring; diagnostic proxy, not routing'),
            'ecology.interoception': ('partial', 'cycle-driven native-flop reserve bands and pressure; diagnostic only'),
            'capabilities.skills': ('live' if self.task_learner else 'partial', 'core SkillExecutor with registered simulated connector contracts'),
        }
        for row in rows:
            if row['module'] in mapping:
                row['status'], row['detail'] = mapping[row['module']]
                row['telemetry'] = 'framework'
        rows.append(dict(module='cognition.activities', status='partial',
            detail='paid validation analysis jobs on companion cells; Forest training unchanged', telemetry='framework.activities'))
        return rows

    SPEND_WINDOW = 50

    def _note_cell_spend(self, nflops_before):
        """Record this cycle's per-cell training spend in the recent
        window; return the cycle total (burn.cell_train)."""
        f = self.forest
        d = {n.id: n.flops - nflops_before.get(n.id, 0) for n in f.nets}
        self.recent_cell_spend.append(d)
        del self.recent_cell_spend[:-self.SPEND_WINDOW]
        return sum(d.values())

    def _recent_spend_shares(self):
        """Share of training spend per live cell over the recent window
        (None when nothing was spent in it)."""
        live = {n.id for n in self.forest.nets}
        tot = {}
        for d in getattr(self, "recent_cell_spend", []):
            for k, v in d.items():
                if k in live:
                    tot[k] = tot.get(k, 0) + v
        s = sum(tot.values())
        return {k: v / s for k, v in tot.items()} if s > 0 else None

    def _reserves(self):
        """Available flops on the live training budget (authoritative)."""
        try:
            rec = self.store.get("budget", self.budget_id)
            return int(rec.get("available", {}).get("flops", 0))
        except Exception:
            return 0

    def _fund(self, amount):
        """Operator income into the live training budget.

        Uses the kernel's Budgets.fund so the pool keeps one identity:
        capacity and lifetime spend accumulate on one record. (The demo
        previously minted a fresh budget per top-up and carried the
        reserve over, leaving every predecessor still showing its
        available balance: ~1 orphaned budget per cycle.)
        Returns (reserve before, amount added).
        """
        before = self._reserves()
        self.budgets.fund(self.budget_id, "operator", {"flops": amount})
        return before, amount

    def _sunlight(self):
        """Recurring income into a bounded reserve, journaled every cycle
        (traceable) but filtered from the live feed (too chatty)."""
        eff_share = (self.organ_reg.effective_comm_share(self.comm_share)
                     if getattr(self, "organ_reg", None) is not None
                     else self.comm_share)
        self.forest.comm_cap = (None if eff_share is None else
                                int(eff_share * max(0, self.income)))
        self.forest.evidence_cap = (
            None if self.evidence_share is None else
            int(self.evidence_share * max(0, self.income)))
        if not self.sun_on or self.income <= 0:
            return
        avail = self._reserves()
        add = min(self.income, max(0, self.reserve_cap - avail))
        if add <= 0:
            return
        before = avail
        self._fund(add)
        with self.store.transaction():
            self.store.event("operator-sunlight", cycle=self.forest.cycle,
                             income=self.income, added=add,
                             reserve_before=before, cap=self.reserve_cap)

    # ---------------- main loop ----------------
    @staticmethod
    def _probe_signature(f, net):
        """What a cell's consulted probe output depends on: its own
        training count and, per active in-edge, the edge version and the
        source cell's training count."""
        return (net.experience, tuple(sorted(
            (e.id, e.version, f.by_id[e.source].experience)
            for e in f._active_in(net.id) if e.source in f.by_id)))

    def _probe_lift_record(self, f, regime, seed, salt, trained):
        """Refresh every net's held-probe readout, consultation lift,
        science block, and competence history. Shared by the cycle and
        intent loops; identical content either way."""
        _, probe = f.seasons.train_block(regime, seed, salt=salt)
        # Change-gated measurement: re-probe a cell only when something
        # its consulted output depends on changed since its last probe on
        # this campaign (its weights, an active in-edge, or a source
        # cell), or when the reading is PROBE_REFRESH visits old. An
        # unchanged cell's last reading for this campaign stands; the
        # sample noise it skips is not new evidence.
        known = f.regime_probe.setdefault(regime, {})
        sigs = self._probe_sig
        probed = 0
        for net in f.nets:
            key = (regime, net.id)
            sig = self._probe_signature(f, net)
            last = sigs.get(key)
            if (net.id not in known or last is None or last[0] != sig
                    or last[1] >= PROBE_REFRESH):
                known[net.id] = f._eval_consult(net, probe)
                sigs[key] = (sig, 0)
                probed += 1
            else:
                sigs[key] = (sig, last[1] + 1)
            f.probe[net.id] = known[net.id]
        live = set(f.by_id)
        for key in [k for k in sigs if k[1] not in live]:
            del sigs[key]
        self.probe_stats = {"probed": probed, "cells": len(f.nets),
                            "refresh": PROBE_REFRESH}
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
        due = (not self.science or self.science_cycle is None
               or f.cycle - self.science_cycle >= self.science_every)
        if due:
            self.science = self._science(regime, probe)
            self.science_cycle = f.cycle
        self.competence_history.append(
            {"cycle": f.cycle, "regime": regime,
             "mse": {n.id: f.probe[n.id] for n in f.nets}})
        del self.competence_history[:-HISTORY_CAP]
        self._last_probe_samples = probe
        return probe, lift

    def step_one(self):
        """One developmental cycle; returns the full operator snapshot."""
        with self.lock:
            return self._view(self.advance())

    def advance(self):
        """One developmental cycle on the real engine; returns the
        committed cycle record (the live loop's entry point)."""
        if self.env_name == "intent":
            return self.step_intent()
        with self.lock:
            t0 = time.perf_counter()
            f = self.forest
            prev_probe = dict(f.probe)
            if hasattr(f.seasons, "regime_at"):
                f.seasons.regime_at(f.cycle)
                self._expire_contexts()
            self._sunlight()
            regime = self._regime(f)
            self._current_regime = regime
            seed = self.seed_start + f.cycle
            _guard_seed(seed)
            before_slots = dict(f.slot_counts)
            sends_before = {e.id: e.sends for e in f.edges.values()}
            nflops_before = {n.id: n.flops for n in f.nets}
            charged_before = dict(f.charged)
            meas_before = f.measure_flops
            self.framework.serve_pending()
            self._purge_ghosts()
            router = getattr(self, "router", None)
            owners = (router.trainees(f, regime)
                      if router is not None else None)
            if owners:
                # Same salt bookkeeping as Forest.run_cycle; only the
                # trainee set differs (the campaign's owners).
                salt = f._regime_counts.get(regime, 0)
                f._regime_counts[regime] = salt + 1
                tr_block, pr_block = f.seasons.train_block(regime, seed,
                                                           salt=salt)
                f.run_custom_cycle(tr_block, pr_block, regime=regime,
                                   trainees=owners)
            else:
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
            if router is not None:
                router.observe(f, regime, f.cycle, set(trained))
                mv = router.rebalance(f, list(dict.fromkeys(
                    f.seasons.schedule())), f.cycle)
                if mv and mv["op"] == "grow":
                    # Capacity for a dedicated, still-stuck owner: governed
                    # like every structural change (permit + charge).
                    net = f.by_id.get(mv["cell"])
                    if net is not None:
                        try:
                            cyc = f.cycle
                            self._structure_governor(
                                "grow-cell", net.id, 4 * net.n_params(),
                                do=lambda: net.grow(2, seed=cyc * 31 + 11))
                        except Refused as exc:
                            mv["why"] += " (refused: %s)" % exc
                if mv:
                    self._op("routing-" + mv["op"], regime=mv["regime"],
                             to=",".join(mv["to"]), why=mv["why"][:160])
            # Development windows train mirror cells and copy accepted
            # weights back; that compute is charged as "development",
            # so shift it out of the per-cell training tally.
            dev_before = {n.id: n.flops for n in f.nets}
            self._measured_development_step()
            for n in f.nets:
                moved = n.flops - dev_before.get(n.id, n.flops)
                if n.id not in dev_before:
                    moved = n.flops   # born this window
                nflops_before[n.id] = nflops_before.get(n.id, 0) + moved
            # Developmental operations (legacy arm): create /
            # divide / prune / replace / compete, evidence-chosen.
            if self.devops is not None:
                comp = {n.id: {r: f.regime_probe.get(r, {}).get(n.id)
                               for r in f.seasons.schedule()} for n in f.nets}
                reg = getattr(self, "organ_reg", None)
                # Respect OrganismRegulator defer-growth AND avoid spawning a
                # cell when reserves cannot also afford initial curriculum
                # training (stops spawn -> creation-training-blocked churn).
                allow_growth = not (
                    reg is not None and reg.auto_regulate
                    and (getattr(reg, "defer_growth", False)
                         or self._reserves() < 2500))
                op = self.devops.evaluate(f, comp, allow_growth=allow_growth,
                                          evidence_id=dict(f._regime_counts))
                if op:
                    self._op("devop-" + op["op"],
                             evidence=str(op.get("evidence"))[:200],
                             node=op.get("node", ""),
                             campaign=(op.get("proposal") or {}).get(
                                 "curriculum", "") if op.get("proposal")
                             else op.get("campaign", ""))
                    prop = op.get("proposal")
                    refused_reason = (op.get("refused")
                                      or (prop or {}).get("refused"))
                    if refused_reason:
                        with self.store.transaction():
                            self.store.event("structure-refused",
                                             cycle=f.cycle,
                                             operation="add-cell",
                                             cell="",
                                             reason=str(refused_reason))
                    if prop and prop.get("spawned"):
                        self._train_created_child(
                            prop["spawned"], prop["curriculum"])
                    self._apply_devop(op, comp)
            self._run_task(regime)  # learn to do, not just detect
            self._discovery_step()  # learn which distinctions matter
            self._rt_clock += 1.0
            tick_runtime(self.runtime, f, regime, statuses=self.net_status,
                         lift=lift, prev_probe=prev_probe)
            deliveries = {eid: e.sends - sends_before.get(eid, 0)
                          for eid, e in f.edges.items()}
            burn = {
                "cell_train": self._note_cell_spend(nflops_before),
                # Charged edge spend on the TRAINING budget (messages,
                # revalidation, candidate gating). Per-edge flop counters
                # also include measurement-budget inference, which is
                # already in "measured"; summing them double-counted it
                # and made measurement look like communication.
                "edge_total": sum(
                    v - charged_before.get(k, 0)
                    for k, v in f.charged.items() if k.startswith("edge-")),
                "development": (f.charged.get("development", 0)
                                - charged_before.get("development", 0)),
                "measured": f.measure_flops - meas_before,
            }
            for k in self.life:
                self.life[k] += burn.get(k, 0)
            self.framework.advance(regime, burn)
            self.manifest["cycles"].append(
                {"cycle": f.cycle, "regime": regime, "seed": seed,
                 "trainees": list(owners) if owners else None})
            core = self._commit_cycle(regime, trained, deliveries, burn, t0)
            if f.cycle % 25 == 0:
                self._reclaim()
                if getattr(self, "devmem", None) is not None:
                    self.devmem.evict(f.cycle)
            self._publish(core)
            return core

    def _commit_cycle(self, regime, trained, deliveries, burn, t0):
        """Close a stepped cycle: build its record, then make every
        decision that reads it (statuses, regulation, population cap).
        Shared by the forest and intent steps."""
        f = self.forest
        self._last_events = self._tail_events()
        core = self._cycle_core(regime, trained, deliveries, burn,
                                committed=True)
        self.net_status = {n["id"]: n["status"] for n in core["nets"]}
        if getattr(self, "organ_reg", None) is not None:
            core["health"]["regulation"] = self.organ_reg.step(
                self, core["health"],
                probe=getattr(self, "_last_probe_samples", None))
        for n in f.nets:
            self.prev_snaps[n.id] = n.snapshot()
        self.fail_streak = 0
        self.fault = None
        self.history.append(core["strip"])
        del self.history[:-HISTORY_CAP]
        self.step_ms_recent.append((time.perf_counter() - t0) * 1000.0)
        del self.step_ms_recent[:-60]
        self._record_telemetry(core)
        # A decision, so it is not inside telemetry's never-fail guard:
        # a failure here surfaces through the step's fault breaker.
        self._review_pop_cap(core)
        self._last_view = None
        return core

    def _view(self, core):
        """The operator snapshot for a committed cycle, built at most
        once (the SSE push and the step's caller share it)."""
        cached = getattr(self, "_last_view", None)
        if cached is not None and cached[0] is core:
            return cached[1]
        snap = self._present(core)
        self._last_view = (core, snap)
        return snap

    def _publish(self, core):
        """Push the cycle to live viewers. With none subscribed the
        presentation is never built."""
        if self.subs:
            self._broadcast({"type": "snapshot", "snapshot": self._view(core)})

    def _op(self, kind, **fields):
        with self.store.transaction():
            self.store.event("operator-" + kind, cycle=self.forest.cycle,
                             **fields)
        self.manifest["interventions"].append(
            {"cycle": self.forest.cycle, "op": kind, "fields": fields,
             "t": time.time()})

    def control(self, op, args):
        with self.lock:
            result = None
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
                avail, _ = self._fund(flops)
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
            elif op == "economics":
                if "comm_share" in args:
                    v = args["comm_share"]
                    self.comm_share = (None if v is None
                                       else min(1.0, max(0.0, float(v))))
                    self.organ_reg.organism_comm_share = None
                if "science_every" in args:
                    self.science_every = max(1, int(args["science_every"]))
                self._op("economics", comm_share=self.comm_share,
                         science_every=self.science_every)
            elif op == "auto_regulate":
                self.auto_regulate = bool(args.get("on", True))
                self.organ_reg.auto_regulate = self.auto_regulate
                self._op("auto-regulate", on=self.auto_regulate)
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
                cyber_mode = args.get("cyber_mode", (
                    "procedural" if self.development == "measured" else "fixture"))
                workers = args.get("training_workers", (
                    2 if env_name == "cyber" and self.development == "measured" else 1))
                if cyber_mode not in ("procedural", "fixture"):
                    raise ValueError("unknown cyber mode")
                if type(workers) is not int or not 1 <= workers <= 32:
                    raise ValueError("training_workers must be an integer in 1..32")
                self.cyber_mode, self.training_workers = cyber_mode, workers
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
                self.life = dict.fromkeys(BURN_KEYS, 0)
                self.skip_tally = {}
                self.recent_cell_spend = []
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
            elif op == 'research_request':
                ticket = self.framework.request(args.get('regime') or self._regime(), requester='operator')
                self._op('research-request', key=ticket['key'], status=ticket['status'])
                result = dict(status=ticket['status'], key=ticket['key'])
            else:
                raise ValueError("unknown op")
            self.fail_streak = 0  # a human is driving; fault clears only
            f = self.forest       # on a successful cycle, never by fiat
            regime = self._regime(f)
            snap = self._snapshot(regime, [], {})
            snap["history"] = list(self.history)
            snap["competence_history"] = list(self.competence_history)
            self._broadcast({"type": "snapshot", "snapshot": snap})
            if result is not None:
                snap["control_result"] = result
            return snap

    # ---------------- checkpoints (full weight snapshots) ----------------
    def _broadcast(self, msg):
        raw = json.dumps(msg)
        for q in list(self.subs):
            try:
                q.put_nowait(raw)
            except queue.Full:
                pass


ENGINE = None


WEB = ROOT / "web"   # front end: index.html, observatory.css, js/*.js
STATIC_TYPES = {".css": "text/css; charset=utf-8",
                ".js": "text/javascript; charset=utf-8"}


def _static_asset(rel):
    """Resolve a /static/ path inside WEB, or None. Only known asset
    types are served and the resolved path must stay inside WEB (no
    traversal, no absolute paths, no other files)."""
    if not rel or "\\" in rel or rel.startswith("/"):
        return None
    path = (WEB / rel).resolve()
    root = WEB.resolve()
    if root not in path.parents or path.suffix not in STATIC_TYPES             or not path.is_file():
        return None
    return path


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
                self._send(200, (WEB / "index.html").read_bytes(),
                           "text/html; charset=utf-8")
            elif url.path.startswith("/static/"):
                asset = _static_asset(url.path[len("/static/"):])
                if asset is None:
                    self._send(404, json.dumps({"error": "not found"}))
                else:
                    self._send(200, asset.read_bytes(),
                               STATIC_TYPES[asset.suffix])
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
                            "coverage": ENGINE._coverage(),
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
                self._send(200, json.dumps(ENGINE._coverage()))
            elif url.path == '/api/framework':
                with ENGINE.lock:
                    block = ENGINE.framework.block()
                self._send(200, json.dumps(block))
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
            elif url.path.startswith("/api/cycle/"):
                cyc = int(url.path.rsplit("/", 1)[-1])
                self._send(200, json.dumps(_clean(ENGINE.cycle_history(cyc))))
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
                self._send(200, json.dumps({"ok": True, "cycle": snap["cycle"],
                                            "result": snap.get("control_result")}))
            else:
                self._send(404, json.dumps({"error": "not found"}))
        except Exception as exc:  # noqa: BLE001 — demo surface, report it
            self._send(400, json.dumps({"error": str(exc)}))


def run_loop(engine, stop=None):
    stop = stop if stop is not None else threading.Event()
    # Crash-loop breaker: a faulting engine must halt loudly, not spin.
    # Five consecutive step failures auto-pause the run, journal one
    # operator-auto-pause event, and surface the fault in the UI.
    # A manual Step (fresh salt, journaled) or any operator control can
    # resume from there; a successful cycle clears everything.
    while not stop.is_set():
        if engine.running:
            try:
                engine.advance()
                if engine.forest.cycle % 25 == 0:
                    try:
                        engine._save_checkpoint("latest")
                    except Exception as exc:
                        print("automatic checkpoint failed:", exc, file=sys.stderr)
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
        stop.wait(max(0.05, engine.tick / max(0.1, engine.speed)))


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
                    help="disable demo-side self-division (non-cyber envs)")
    ap.add_argument("--development", default="measured",
                    choices=DEVELOPMENT_MODES,
                    help="measured: src DevelopmentLoop (default); legacy: "
                         "demo DevOps controllers (comparison arm)")
    ap.add_argument("--cyber-mode", choices=("procedural", "fixture"), default=None,
                    help="procedural for measured runs; fixed fixture for legacy comparisons")
    ap.add_argument("--training-workers", type=int, default=None,
                    help="bounded private-copy training workers (1..32; live cyber default 2)")
    args = ap.parse_args()
    try:
        ENGINE = Engine(nets=args.nets, env_name=args.env,
                        edge_mode=args.edge_mode, growth=args.growth,
                        divide=not args.no_divide,
                        development=args.development, cyber_mode=args.cyber_mode,
                        training_workers=args.training_workers)
    except Refused as exc:
        if "already has an owner" not in str(exc):
            raise
        # One engine owns the live store (single-owner lock). The usual
        # cause is an observatory that is already running: say so.
        print("observatory already running (another process owns %s).\n"
              "  open:  http://localhost:%d\n"
              "  stop:  Get-NetTCPConnection -LocalPort %d -State Listen | "
              "%% { Stop-Process -Id $_.OwningProcess }  (autosaved every 25 cycles; Ctrl-C in its own window saves exactly)"
              % (DB_PATH, args.port, args.port))
        raise SystemExit(2)
    latest = CKPT_DIR / "latest.json"
    if latest.exists():
        try:
            ENGINE._restore_checkpoint("latest")
            print("resumed from checkpoint latest @ cycle",
                  ENGINE.forest.cycle)
        except Exception as exc:  # noqa: BLE001 — start fresh instead
            print("checkpoint resume failed (%s); starting fresh" % exc)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    stop = threading.Event()
    worker = threading.Thread(target=run_loop, args=(ENGINE, stop), daemon=True)
    worker.start()
    print("observatory: http://localhost:%d  (Ctrl-C to stop; "
          "state persists in demo/.observatory/)" % args.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        # A second Ctrl-C must not interrupt checkpoint serialization. Finish
        # the in-flight cycle before freezing state and closing the database.
        previous_sigint = signal.signal(signal.SIGINT, signal.SIG_IGN)
        stop.set()
        print("stopping worker and saving checkpoint...")
        try:
            worker.join()
            srv.server_close()
            with ENGINE.lock:
                ENGINE.running = False
                try:
                    ENGINE._save_checkpoint("latest")
                    print("saved checkpoint latest @ cycle", ENGINE.forest.cycle)
                except Exception as exc:  # noqa: BLE001
                    print("checkpoint save failed:", exc, file=sys.stderr)
                finally:
                    ENGINE.store.close()
        finally:
            signal.signal(signal.SIGINT, previous_sigint)


if __name__ == "__main__":
    main()

