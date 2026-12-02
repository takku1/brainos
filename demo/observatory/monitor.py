"""KernelMonitor: the one owner of the Observatory's monitoring state.

Monitoring was spread over the engine class as loose attributes and
methods: the telemetry ring buffer, recent step timings, the on-demand
Goal-0 probe and its status, store-level counters and the src coverage
table. They share one owner here with one rule: a monitor reports and
never raises into the live cycle. Every reading degrades to None, zero
or an empty mapping on failure.

Two things deliberately stay outside this service:

- the kernel's record schema (pending effects, permit and holding
  classification) is read through kernel APIs (Store.effect_counts,
  Authority.permit_counts, Budgets.holding_counts), never through SQL
  written here;
- the population-cap review is a decision, so the engine runs it in the
  commit path. This service only assembles the measured health it reads
  (cap_health), outside telemetry's never-fail guard.
"""
import threading

import telemetry as T

STEP_WINDOW = 60   # step timings kept for the p50/p95 readout


class KernelMonitor:
    def __init__(self, engine):
        self.e = engine
        self.telemetry = T.TelemetryCollector()
        self.step_ms_recent = []
        self.goal0_cache = None     # last /api/goal0 probe (on-demand only)
        self.goal0_status = "idle"  # idle|running|done|error:<msg>

    # ---------------- per-cycle recording ----------------
    def note_step(self, ms):
        """Record one committed cycle's wall time in milliseconds."""
        self.step_ms_recent.append(ms)
        del self.step_ms_recent[:-STEP_WINDOW]

    def record(self, core):
        """Reduce and store one cycle record. A monitor: a failure here
        must never break the live cycle."""
        try:
            self.telemetry.record_snapshot(core, self.kernel_extra())
        except Exception:
            pass

    # ---------------- store and kernel readings ----------------
    def store_counts(self):
        """Record counts by kind so store growth is visible. Reports an
        empty mapping on any failure, never raises."""
        try:
            return self.e.store.count()
        except Exception:
            return {}

    def kernel_extra(self):
        """Store-level telemetry the snapshot does not carry: effect
        reconciliation backlog, journal length, DB size, permit and
        holding classification, checkpoints and step timing."""
        e = self.e
        try:
            effects = e.store.effect_counts()
            pend, total = effects["pending"], effects["total"]
            events = e.store.event_count()
        except Exception:
            pend, total, events = None, None, None
        try:
            db_bytes = (sum(p.stat().st_size for p in (
                e.db_path, e.db_path.with_suffix(".db-wal")) if p.exists())
                if e.db_path.exists() else None)
        except Exception:
            db_bytes = None
        try:
            # Counted inside SQLite by their owners: permits and holdings
            # are the two fastest-growing kinds. A foreign-clock permit
            # is unexpired by its stored stamp, so the readout has always
            # shown it as active; reclaim() removes it.
            permits = e.auth.permit_counts()
            p_active = permits["active"] + permits["foreign"]
            p_revoked, p_expired = permits["revoked"], permits["expired"]
            holdings = e.budgets.holding_counts()
            h_live, h_term = holdings["live"], holdings["terminal"]
        except Exception:
            p_active = p_revoked = p_expired = h_live = h_term = None
        try:
            ckpts = list(e.ckpt_dir.glob("*.json"))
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
                "store_records": self.store_counts(),
                "permits_active": p_active, "permits_revoked": p_revoked,
                "permits_expired": p_expired,
                "holdings_live": h_live, "holdings_terminal": h_term,
                "ckpt_count": ckpt_count, "ckpt_bytes": ckpt_bytes,
                "step_ms": step_ms}

    # ---------------- measured health for the population cap ----------------
    def cap_health(self, snap, created_ids):
        """Measured health the adaptive population cap reviews: the
        latest telemetry record and audit plus the committed cycle
        record. Insufficient data (no record yet) holds the cap."""
        rec = self.telemetry.latest() or {}
        kernel = rec.get("kernel") or {}
        resources = snap.get("resources") or {}
        nets = snap.get("nets") or []
        return {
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

    # ---------------- on-demand Goal-0 probe ----------------
    def start_goal0_probe(self):
        """Run the governed Goal-0 probe on a daemon thread: it uses its
        own temp store, takes about a minute (kernel journal per tick),
        and must never freeze the live cycle or hold the engine lock
        while it runs. Returns False when a probe is already running."""
        if self.goal0_status == "running":
            return False
        self.goal0_status = "running"
        lock = self.e.lock

        def work():
            try:
                probe = T.run_goal0_probe(force=True)
                with lock:
                    self.goal0_cache = probe
                    self.goal0_status = "done"
            except Exception as exc:  # noqa: BLE001 — surface, don't die
                with lock:
                    self.goal0_status = "error:%s" % str(exc)[:160]

        threading.Thread(target=work, daemon=True).start()
        return True

    # ---------------- src coverage ----------------
    def coverage(self):
        """Which src modules the live run exercises, and how."""
        rows = T.coverage()
        e = self.e
        if getattr(e, "framework", None) is None:
            return rows
        mapping = {
            'cognition.epistemic': ('live', 'bounded governed validation research, retained observations and request queue'),
            'cognition.reliability': ('partial', 'verified simulated task outcome scoring; diagnostic proxy, not routing'),
            'ecology.interoception': ('partial', 'cycle-driven native-flop reserve bands and pressure; diagnostic only'),
            'capabilities.skills': ('live' if e.task_learner else 'partial', 'core SkillExecutor with registered simulated connector contracts'),
        }
        for row in rows:
            if row['module'] in mapping:
                row['status'], row['detail'] = mapping[row['module']]
                row['telemetry'] = 'framework'
        rows.append(dict(module='cognition.activities', status='partial',
            detail='paid validation analysis jobs on companion cells; Forest training unchanged', telemetry='framework.activities'))
        return rows
