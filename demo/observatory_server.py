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
import signal
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import _provenance  # noqa: E402
_provenance.assert_brainos_origin(
    Path(__file__).resolve().parent.parent / "src")

from brainos.app.runtime import Runtime  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402

import cyber as CY  # noqa: E402  (demo-only SOC translation)
from cyber_env import ProceduralCyber  # noqa: E402
from division import DivisionController  # noqa: E402  (demo-only)
import tasks as TSK  # noqa: E402  (demo-only task learning)
from creation import CreationController  # noqa: E402  (demo-only)
from devops import DevOps  # noqa: E402
from population_cap import AdaptiveCap  # noqa: E402  (demo-only)


ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".observatory"
DB_PATH = WORK / "live.db"
CKPT_DIR = WORK / "checkpoints"
DEMO_SEED_START = 1001

from observatory._shared import (DEVELOPMENT_MODES, EDGE_MODES, ENVIRONMENTS,  # noqa: E402
                                HISTORY_CAP, INTEGRATION_PROFILES, check_integration_profile, _clean,
                                _guard_seed)
from observatory.devops import DevopsMixin  # noqa: E402
from observatory.development import MeasuredDevelopmentMixin  # noqa: E402
from observatory.discovery import DiscoveryMixin  # noqa: E402
from observatory.intent import IntentMixin  # noqa: E402
from observatory.persistence import PersistenceMixin  # noqa: E402
from observatory.readouts import Readouts  # noqa: E402
from observatory.runtime_bridge import (  # noqa: E402
    sync_runtime, tick_runtime)
from observatory.self_regulation import OrganismRegulator  # noqa: E402
from observatory.responsibility import ResponsibilityRouter  # noqa: E402
from brainos.cognition.devmemory import DevelopmentalMemory  # noqa: E402
from observatory.framework import FrameworkServices  # noqa: E402
from observatory.treasury import Treasury  # noqa: E402
from observatory.recovery import Recovery  # noqa: E402
from observatory.http_api import handler_for  # noqa: E402
from observatory.monitor import KernelMonitor  # noqa: E402
from observatory.journal_tally import JournalTally  # noqa: E402
from observatory.measurement import Measurement  # noqa: E402
from observatory.spend import SpendMeter  # noqa: E402
from observatory.viewers import Viewers  # noqa: E402
from observatory.console import (CYBER_MODES, OperatorConsole,  # noqa: E402
                                 check_workers)


class Engine(MeasuredDevelopmentMixin, DiscoveryMixin, DevopsMixin, IntentMixin,
             PersistenceMixin):
    """Owns one Forest and steps it forever. All mutation under self.lock."""

    def __init__(self, nets=7, hidden=6, capacity=8_000_000,
                 seed_start=DEMO_SEED_START, edge_mode="learned",
                 growth=False, env_name="seasons", divide=False,
                 development="measured", cyber_mode=None, training_workers=None,
                 work_dir=None, activity_profile="serial", domain_research=False):
        if activity_profile not in ("serial", "concurrent"):
            raise ValueError("unknown activity profile")
        self.activity_profile = activity_profile
        self.domain_research = bool(domain_research)
        self.integration_profile = None
        if env_name not in ENVIRONMENTS:
            raise ValueError("unknown environment")
        if development not in DEVELOPMENT_MODES:
            raise ValueError("unknown development mode")
        if edge_mode not in EDGE_MODES:
            raise ValueError("unknown edge mode")
        # Paths are read once from the module config at construction
        # (tests point WORK/DB_PATH/CKPT_DIR at a temp dir first);
        # mixins use these attributes, never the globals.
        if work_dir is None:
            self.work, self.db_path, self.ckpt_dir = WORK, DB_PATH, CKPT_DIR
        else:
            self.work = Path(work_dir).expanduser().resolve()
            self.db_path = self.work / 'live.db'
            self.ckpt_dir = self.work / 'checkpoints'
        self.work.mkdir(parents=True, exist_ok=True)
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.treasury = Treasury(self)   # owns every budget the run uses
        self.recovery = Recovery(self)   # recovery cut + crash recovery
        self.monitor = KernelMonitor(self)  # telemetry, timings, Goal-0 probe
        self.tally = JournalTally(self)     # journal cursor and its tallies
        self.measurement = Measurement(self)  # held-probe readings, science
        self.spend = SpendMeter(self)       # metered burn per cycle and lifetime
        self.viewers = Viewers(self)        # live SSE viewers, cached view
        self.console = OperatorConsole(self)  # operator commands, interventions
        self.readouts = Readouts(self)      # cycle record and operator views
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
        if self.cyber_mode not in CYBER_MODES:
            raise ValueError("unknown cyber mode")
        default_workers = 2 if env_name == "cyber" and development == "measured" else 1
        self.training_workers = default_workers if training_workers is None else training_workers
        check_workers(self.training_workers)
        self.env_name = env_name
        self.started_at = time.time()
        self._rt_clock = 1.0
        self.auto_regulate = True
        self._open_run(nets, hidden, capacity, seed_start, fresh_store=False,
                       edge_mode=edge_mode, growth=growth,
                       env_name=env_name)
        self.running = True
        self.speed = 1.0       # cycles per tick multiplier
        self.tick = 1.0        # seconds per cycle at 1x
        self.pinned = None     # pinned regime name or None (follow schedule)
        self.history = []      # per-cycle aggregates, capped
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
        # science block (Measurement.science_every) is the most expensive
        # instrument.
        self.comm_share = 0.35
        # Phase-1 edge evidence work (revalidation + candidate gating)
        # gets its own share of income; past it, edges are revalidated
        # on a rotating later cycle. Without this cap a grown edge
        # population spent all income before any cell trained (live
        # run, cycles ~10950+: cell-train 0, every slot budget-skipped).
        self.evidence_share = 0.35
        self.reserve_cap = capacity
        self.prev_snaps = {}   # net_id -> previous weight snapshot
        self.net_status = {}   # net_id -> latest execution state
        self._current_regime = None  # regime of the cycle being stepped
        self.fault = None      # engine fault that tripped the breaker
        self.fail_streak = 0   # consecutive step_one failures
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
                "domain_research": self.domain_research,
                **(dict(integration_profile=self.integration_profile,
                        development=self.development, activity_profile=self.activity_profile)
                   if self.integration_profile is not None else {}),
                "training_workers": self.training_workers}

    def activate_integration_profile(self, name, *, research_policy=None):
        """Explicit fresh composition; never migrate an established run."""
        from observatory.domain_learning import DomainLearning
        if research_policy is not None and research_policy not in DomainLearning.AGENDA_POLICIES:
            raise Refused('unknown research policy')
        configuration = dict(self._init_record(), development=self.development,
                             activity_profile=self.activity_profile, domain_research=True)
        check_integration_profile(name, configuration)
        if name is None:
            raise Refused('named integration profile required')
        if self.integration_profile not in (None, name) or (
                self.integration_profile is None and self.forest.cycle != 0):
            raise Refused('existing run requires a separately authorized profile migration')
        policy = self.develop.comparison_policy() if self.develop is not None else {}
        if not policy.get('enabled') or not policy.get('topology'):
            raise Refused('integration profile requires comparative topology development')
        learning = self.framework.domain_learning
        previous = learning.state.get('agenda') if learning is not None else None
        selected = research_policy or (previous or {}).get('policy', 'observed-demand')
        if self.forest.cycle != 0 and previous != dict(policy=selected, seed=self.seed_start):
            raise Refused('agenda control cannot change after operation begins')
        self.framework.enable_domain_research()
        self.framework.domain_learning.configure_agenda(selected, self.seed_start)
        self.integration_profile = name
        self.manifest['init'] = self._init_record()

    def integration_profile_record(self):
        if self.integration_profile is None:
            return None
        return dict(id=self.integration_profile, configuration=self._init_record(),
                    agenda=dict(self.framework.domain_learning.state['agenda']),
                    comparison_policy=self.develop.comparison_policy(),
                    qualification='engineering composition; O1-O4 unqualified')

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

    def entity_history(self, entity_id, limit=60):
        """Evolutionary-archive readout for one cell or edge: every
        journaled event mentioning it, most recent last, capped."""
        with self.lock:
            hist = self.forest.history_for(entity_id)
        return _clean(hist[-limit:])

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
        resume_train = self.treasury.resume(train_budget_id, "train")
        measure_bid = self.treasury.resume(measure_bid, "measure")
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
        self.tally.sync_to_tip()
        # Population ceiling is adaptive: earns slow increases
        # (population_cap.py), never unblocked outright.
        grows = getattr(self, "divide_flag", False) or env_name == "cyber"
        self.pop_cap = AdaptiveCap() if grows else None
        # Demo task layer (cyber only): learn to DO tasks against a
        # simulated estate. Real connectors refuse until configured.
        self.task_learner = TSK.TaskLearner() if (
            env_name == "cyber" and self.cyber_mode == "fixture") else None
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
        self.treasury.retire_orphans()
        self.treasury.reclaim()     # terminal holdings and dead permits from before

    def step_one(self):
        """One developmental cycle; returns the full operator snapshot."""
        with self.lock:
            return self.viewers.view(self.advance())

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
            self.treasury.sunlight()
            regime = self._regime(f)
            self._current_regime = regime
            seed = self.seed_start + f.cycle
            _guard_seed(seed)
            before_slots = dict(f.slot_counts)
            sends_before = {e.id: e.sends for e in f.edges.values()}
            mark = self.spend.mark()
            self.framework.serve_pending()
            self._purge_ghosts()
            router = getattr(self, "router", None)
            owners = (router.trainees(f, regime)
                      if router is not None else None)
            # Routed cycle (doc 90): on a campaign's cycle only its owners
            # train; otherwise Forest picks.
            salt_used = f.run_cycle(regime, seed, trainees=owners or None)
            trained = [nid for nid in f.by_id
                       if f.slot_counts[nid] > before_slots[nid]]
            # Competence of EVERY net on this cycle's probe, on the
            # declared measurement budget (journaled "measured", never
            # mixed into training spend), and consultation lift: how much
            # of each net's performance is owed to its connections.
            probe, lift = self.measurement.record(
                f, regime, seed, salt_used, trained)
            if router is not None:
                router.observe(f, regime, f.cycle, set(trained))
                mv = router.rebalance(f, list(dict.fromkeys(
                    f.seasons.schedule())), f.cycle)
                if mv and mv["op"] == "grow":
                    # Capacity for a dedicated, still-stuck owner: governed
                    # like every structural change (permit + charge).
                    net = f.by_id.get(mv["cell"])
                    if net is not None and self.develop is not None:
                        self.develop.note_need(net.id, mv['regime'], f.cycle,
                            source='responsibility-routing', evidence=dict(reason=mv['why']))
                        mv = dict(mv, op='development-need',
                                  why=mv['why'] + ' (awaiting comparative diagnosis)')
                    elif net is not None:
                        try:
                            cyc = f.cycle
                            self._structure_governor(
                                "grow-cell", net.id, 4 * net.n_params(),
                                do=lambda: net.grow(2, seed=cyc * 31 + 11))
                        except Refused as exc:
                            mv["why"] += " (refused: %s)" % exc
                if mv:
                    self.console.op("routing-" + mv["op"], regime=mv["regime"],
                             to=",".join(mv["to"]), why=mv["why"][:160])
            # Development windows train mirror cells and copy accepted
            # weights back; that compute is charged as "development",
            # so shift it out of the per-cell training tally.
            dev_before = self.spend.mark_development()
            self._measured_development_step()
            self.spend.exclude_development(mark, dev_before)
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
                         or self.treasury.reserves() < 2500))
                op = self.devops.evaluate(f, comp, allow_growth=allow_growth,
                                          evidence_id=dict(f._regime_counts))
                if op:
                    self.console.op("devop-" + op["op"],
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
            burn = self.spend.close(mark, development=True)
            self.framework.advance(regime, burn)
            self.manifest["cycles"].append(
                {"cycle": f.cycle, "regime": regime, "seed": seed,
                 "trainees": list(owners) if owners else None})
            core = self._commit_cycle(regime, trained, deliveries, burn, t0)
            if f.cycle % 25 == 0:
                self.treasury.reclaim()
                if getattr(self, "devmem", None) is not None:
                    self.devmem.evict(f.cycle)
            self.viewers.publish(core)
            return core

    def _commit_cycle(self, regime, trained, deliveries, burn, t0):
        """Close a stepped cycle: build its record, then make every
        decision that reads it (statuses, regulation, population cap).
        Shared by the forest and intent steps."""
        f = self.forest
        self.tally.last_events = self.tally.tail()
        core = self.readouts.cycle_core(regime, trained, deliveries, burn,
                                committed=True)
        self.net_status = {n["id"]: n["status"] for n in core["nets"]}
        if getattr(self, "organ_reg", None) is not None:
            core["health"]["regulation"] = self.organ_reg.step(
                self, core["health"],
                probe=self.measurement.last_probe_samples)
        for n in f.nets:
            self.prev_snaps[n.id] = n.snapshot()
        self.fail_streak = 0
        self.fault = None
        self.history.append(core["strip"])
        del self.history[:-HISTORY_CAP]
        self.monitor.note_step((time.perf_counter() - t0) * 1000.0)
        self.monitor.record(core)
        # A decision, so it is not inside telemetry's never-fail guard:
        # a failure here surfaces through the step's fault breaker. The
        # cap earns slow increases only, never an unblocking.
        if self.pop_cap is not None:
            created = ({r["child"] for r in self.division.lineage}
                       if self.division else set())
            self.pop_cap.review(core.get("cycle") or 0,
                                self.monitor.cap_health(core, created))
        self.viewers.remember(core)
        return core

    def control(self, op, args):
        """Apply one operator command (see OperatorConsole) and return
        the operator snapshot after it."""
        return self.console.control(op, args)

    def operator_snapshot(self, competence_history=False):
        """Operator view between cycles (polls, controls, a new viewer).
        No cycle is stepped, so per-cell statuses are carried from the
        last committed cycle."""
        core = self.viewers.committed()
        if core is None:
            snap = self.readouts.snapshot(self._regime(self.forest), [], {})
        else:
            # Refresh owner/configuration state after operator commands while
            # retaining the measured deltas of the most recent cycle.
            current = self.readouts.cycle_core(
                self._regime(self.forest), core['trained'],
                {edge['id']: edge['delta'] for edge in core['edges']},
                core['resources']['burn'])
            current['frame'] = core['frame']
            snap = self.readouts.present(current)
        snap["history"] = list(self.history)
        if competence_history:
            snap["competence_history"] = list(
                self.measurement.competence_history)
        return snap

    def open_fresh_run(self, seed, env_name):
        """Reopen the run on the same store under the current settings:
        a new population, and every service forgets the previous run's
        readings and records."""
        n, h, cap = self.nets_n, self.hidden, self.capacity
        self.store.close()
        self._open_run(n, h, cap, seed, fresh_store=False,
                       edge_mode=self.edge_mode, growth=self.growth,
                       env_name=env_name)
        if self.pinned not in self.forest.seasons.schedule():
            self.pinned = None
        self.history = []
        self.measurement.reset()
        self.tally.reset()
        self.spend.reset()
        self.prev_snaps = {}
        self.net_status = {}
        self.fault = None
        self.fail_streak = 0
        self.manifest = {"init": self._init_record(),
                         "cycles": [], "interventions": []}


ENGINE = None


# The HTTP surface (demo/observatory/http_api.py) acts on whichever engine
# is live here; tests swap ENGINE before serving.
Handler = handler_for(lambda: ENGINE)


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
                        engine.recovery.commit()   # doc 124 recovery cut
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
                            engine.console.op("auto-pause",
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
    ap.add_argument("--work-dir", type=Path, default=None,
                    help="isolated state directory; existing state resumes, no data is deleted")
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
    ap.add_argument("--activity-profile", choices=("serial", "concurrent"), default="serial",
                    help="staged-job execution profile (ADR 0021 S3); serial is the reference")
    ap.add_argument('--domain-research', action='store_true',
                    help='opt in to receipt-backed domain acquisition and neural rehearsal')
    ap.add_argument('--integration-profile', choices=sorted(INTEGRATION_PROFILES), default=None,
                    help='explicit minimal-origin composition; established unnamed runs are not migrated')
    ap.add_argument('--research-policy', choices=('observed-demand', 'random', 'no-research'), default=None,
                    help='fresh-profile agenda control; default preserves a resumed profile policy')
    ap.add_argument("--training-workers", type=int, default=None,
                    help="bounded private-copy training workers (1..32; live cyber default 2)")
    args = ap.parse_args()
    if args.research_policy is not None and args.integration_profile is None:
        ap.error('--research-policy requires --integration-profile')
    try:
        ENGINE = Engine(nets=args.nets, env_name=args.env,
                        edge_mode=args.edge_mode, growth=args.growth,
                        divide=not args.no_divide,
                        development=args.development, cyber_mode=args.cyber_mode,
                        training_workers=args.training_workers, work_dir=args.work_dir,
                        activity_profile=args.activity_profile)
    except Refused as exc:
        if "already has an owner" not in str(exc):
            raise
        # One engine owns the live store (single-owner lock). The usual
        # cause is an observatory that is already running: say so.
        print("observatory already running (another process owns %s).\n"
              "  open:  http://localhost:%d\n"
              "  stop:  Get-NetTCPConnection -LocalPort %d -State Listen | "
              "%% { Stop-Process -Id $_.OwningProcess }  (autosaved every 25 cycles; Ctrl-C in its own window saves exactly)"
              % ((args.work_dir.resolve() / 'live.db') if args.work_dir else DB_PATH,
                 args.port, args.port))
        raise SystemExit(2) from exc
    latest = ENGINE.ckpt_dir / "latest.json"
    if ENGINE.recovery.cut() is not None:
        # The in-store cut is authoritative (doc 124): it recovers from an
        # interruption at any point, not only from a clean shutdown.
        report = ENGINE.recovery.recover()
        print("recovered to cut @ cycle %d (abandoned %d journal events, "
              "rewound %d records)" % (report["cycle"],
                                       report["abandoned_events"],
                                       report["rewound"] + report["removed"]))
    elif latest.exists():
        try:
            ENGINE._restore_checkpoint("latest")   # legacy JSON import
            print("resumed from checkpoint latest @ cycle",
                  ENGINE.forest.cycle)
        except Exception as exc:  # noqa: BLE001 — start fresh instead
            print("checkpoint resume failed (%s); starting fresh" % exc)
    # Every run, fresh, imported or recovered, starts from a committed cut,
    # so no step is ever outside recovery's reach (doc 124).
    ENGINE.recovery.commit()
    if args.domain_research and args.integration_profile is None:
        ENGINE.framework.enable_domain_research()
        ENGINE.recovery.commit()
    if args.integration_profile is not None:
        ENGINE.activate_integration_profile(args.integration_profile, research_policy=args.research_policy)
        ENGINE.recovery.commit()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    stop = threading.Event()
    worker = threading.Thread(target=run_loop, args=(ENGINE, stop), daemon=True)
    worker.start()
    print("observatory: http://localhost:%d  (Ctrl-C to stop; "
          "state persists in %s)" % (args.port, ENGINE.work))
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
                    ENGINE.recovery.commit()
                    print("saved recovery cut @ cycle", ENGINE.forest.cycle)
                except Exception as exc:  # noqa: BLE001
                    print("checkpoint save failed:", exc, file=sys.stderr)
                finally:
                    ENGINE.store.close()
        finally:
            signal.signal(signal.SIGINT, previous_sigint)


if __name__ == "__main__":
    main()

