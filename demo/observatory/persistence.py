"""Checkpoint save/restore with quarantine of inconsistent data and journal replay.

Mixin of observatory_server.Engine (split from the 2.2k-line
monolith; behaviour unchanged). Uses engine state through self.
"""
from ._shared import *  # noqa: F401,F403
from ._shared import (_clean, _finite_or_none, _guard_seed,  # noqa: F401
                      _int, _num)
from .runtime_bridge import sync_runtime
from brainos.kernel.contracts import Refused
import os
import tempfile


class PersistenceMixin:
    def _development_state(self):
        """Persist policy evidence as well as the population's weights."""
        state = {}
        fields = {
            "devops": ("history", "trial", "archive", "suspended", "retired",
                       "last_pruned_campaign", "ops"),
            "division": ("last_division_cycle", "_id_highwater"),
            "creation": ("last_attempt", "proposals", "creations"),
            "task_learner": ("stats", "history", "total", "blocked_total"),
            "pop_cap": ("current", "initial", "ceiling", "last_review_cycle",
                        "history"),
        }
        for name, keys in fields.items():
            obj = getattr(self, name, None)
            if obj is not None:
                state[name] = {k: getattr(obj, k) for k in keys
                               if hasattr(obj, k)}
        if self.division is not None:
            state["division"]["_id_highwater"] = getattr(
                self.division, "_id_highwater", 0)
        if self.devops is not None:
            state["devops"]["op_last"] = [
                [list(k), v] for k, v in self.devops._op_last.items()]
            state["devops"]["merge_rejected"] = [
                sorted(pair) for pair in self.devops.merge_rejected]
        if getattr(self, "develop", None) is not None:
            state["develop"] = self.develop.snapshot_state()
        return state

    def _restore_development(self, state):
        # Use the current schema as an allowlist; never restore object
        # references (governors, controllers, callable caps) from JSON.
        if getattr(self, "develop", None) is not None and state.get("develop"):
            try:
                self.develop.restore_state(state["develop"])
            except (Refused, KeyError, TypeError, ValueError) as exc:
                self.store.event("development-state-discarded", why=str(exc))
        for name, defaults in self._development_state().items():
            if name == "develop":
                continue
            obj = getattr(self, name)
            saved = state.get(name, {})
            for key in defaults:
                if key in saved and key not in ("op_last", "merge_rejected"):
                    setattr(obj, key, saved[key])
            if name == "devops":
                obj._op_last = {tuple(k): v for k, v in saved.get("op_last", [])}
                obj.merge_rejected = {frozenset(p)
                                      for p in saved.get("merge_rejected", [])}

    def _ckpt_path(self, name):
        safe = "".join(c for c in name if c.isalnum() or c in "-_") or "x"
        return self.ckpt_dir / (safe + ".json")

    def _save_checkpoint(self, name):
        with self.lock:
            self._write_checkpoint(name)

    def _write_checkpoint(self, name):
        data = self._checkpoint_data()
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)
        # Never truncate the last good checkpoint. Replacement happens only
        # after serialization and the complete temporary file have succeeded.
        payload = json.dumps(_clean(data), allow_nan=False)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                             dir=self.ckpt_dir, suffix=".tmp",
                                             delete=False) as out:
                temp_path = Path(out.name)
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp_path, self._ckpt_path(name))
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _checkpoint_data(self):
        """Every in-memory owner a restore needs, as JSON-ready data.
        Shared by named JSON checkpoints and the in-store recovery cut."""
        f = self.forest
        data = {"init": self._init_record(), "cycle": f.cycle,
                "capacity": self.capacity, "spent_base": self.spent_base,
                "development": self._development_state(),
                "controls": {"comm_share": self.comm_share,
                             "science_every": self.measurement.science_every,
                             "auto_regulate": self.auto_regulate},
                "framework": self.framework.snapshot_state(),
                "runtime_budget_id": self.runtime.budget_id,
                "train_budget_id": self.budget_id,
                "rt_clock": self._rt_clock,
                "edge_mode": f.edge_mode,
                "measure_bid": f.measure_bid,
                "measure_flops": f.measure_flops,
                "regime_probe": f.regime_probe,
                "regime_counts": f._regime_counts,
                "stale": f._stale,
                # Continuation owners (doc 121 package 1): without these a
                # restored run re-probes every cell, re-queues candidate
                # edges and forgets recent spend, so it diverges from the
                # uninterrupted run on its first cycle.
                "net_order": [n.id for n in f.nets],
                "edge_discovery": list(f._discovery),
                "edge_retired": sorted(f._retired),
                "probe_cache": [[r, nid, sig, age] for (r, nid), (sig, age)
                                in self.measurement.probe_cache.items()],
                "recent_cell_spend": self.spend.recent_cell_spend,
                "lift": self.measurement.lift,
                "net_status": self.net_status,
                "gains": {"total_gain": f.gains.total_gain,
                          "total_cost": f.gains.total_cost,
                          "samples": f.gains.samples},
                "rho": f.rho, "last_trained": f.last_trained,
                "slot_counts": f.slot_counts, "probe": f.probe,
                "pinned": self.pinned,
                "sun": {"on": self.sun_on, "income": self.income,
                        "cap": self.reserve_cap},
                "life": self.spend.life, "skip_tally": self.tally.skip_tally,
                "div_tally": self.tally.div_tally,
                "div_by_regime": self.tally.div_by_regime,
                "regime_divergence_version": 1,
                "legacy_regime_counters_discarded":
                    self.tally.legacy_regime_counters_discarded,
                "div_waste": self.tally.div_waste,
                "verdicts": self.tally.verdicts,
                "prev_snaps": self.prev_snaps,
                "competence_history": self.measurement.competence_history[-HISTORY_CAP:],
                "gov_counts": self.tally.gov_counts,
                "last_visit": self.measurement.last_visit,
                "science": self.measurement.science,
                "science_cycle": self.measurement.science_cycle,
                "lineage": list(self.division.lineage)
                           if self.division else [],
                "pruned": [a["id"] for a in self.devops.archive]
                          if self.devops else [],
                "nets": {n.id: n.snapshot() for n in f.nets},
                "competence": {n.id: n.competence_state() for n in f.nets},
                "lineages_issued": getattr(f, "lineages_issued", 0),
                "edges": {e.id: {"snap": e.snapshot(), "state": e.state,
                                 "a": e.a, "b": e.b, "w": e.w,
                                 "version": e.version, "sends": e.sends,
                                 "flops": e.flops, "evidence": e.evidence,
                                 "source": e.source, "target": e.target}
                          for e in f.edges.values()},
                "history": self.history[-HISTORY_CAP:],
                "manifest": self.manifest,
                "organ_reg": (self.organ_reg.snapshot_state()
                              if getattr(self, "organ_reg", None) is not None
                              else None),
                "concept_discovery": self._discovery_state(),
                "router": (self.router.snapshot_state()
                           if getattr(self, "router", None) is not None
                           else None),
                "intent": ({k: v for k, v in self.intent.items()
                            if k != "streams"}
                           if self.intent is not None else None)}
        return data

    @staticmethod
    def _restored_clock(data):
        """Runtime clock to resume at. Older checkpoints did not save it;
        the clock advances 1.0 per cycle from 1.0 at every (re)start, so
        cycle + 1 is never behind any value it reached. Monotonic."""
        saved = data.get("rt_clock")
        floor = float(_int(data.get("cycle", 0)) + 1)
        return max(floor, _num(saved, floor)) if saved is not None else floor

    def _restore_checkpoint(self, name):
        """Restore a named JSON checkpoint (operator save, or a legacy
        ``latest``). It carries no recovery claim: the store may have
        moved past it. Spend, income and logical time never move back
        (doc 124): the clock resumes at the store's high-water mark and
        the step counter continues past every step already funded."""
        data = _clean(json.loads(self._ckpt_path(name).read_text(
            encoding="utf-8")))
        self._restore_data(data)
        self.recovery.continue_after_import()

    def _restore_data(self, data):
        init = data["init"]
        # A named composition must remain compatible before closing or
        # rebuilding any current owner. Historical init records have no name.
        profile = init.get('integration_profile')
        check_integration_profile(profile, init)
        if profile is not None:
            from .domain_learning import DomainLearning
            agenda = ((data.get('framework') or {}).get('domain_learning') or {}).get('agenda')
            DomainLearning.validate_agenda(agenda)
            policy = ((data.get('development') or {}).get('develop') or {}).get('comparison_policy') or {}
            if agenda['seed'] != init['seed_start'] or not policy.get('enabled') or not policy.get('topology'):
                raise Refused('incompatible integration profile checkpoint policy')
        self.integration_profile = profile
        self.nets_n, self.hidden = init["nets"], init["hidden"]
        self.capacity = data["capacity"]
        self.seed_start = init["seed_start"]
        self.edge_mode = init.get("edge_mode", "learned")
        self.growth = init.get("growth", False)
        self.divide_flag = init.get("divide", self.divide_flag)
        # Historical checkpoints retain their original fixture semantics.
        self.cyber_mode = init.get("cyber_mode", "fixture")
        self.domain_research = bool(init.get('domain_research', False))
        self.training_workers = init.get("training_workers", 1)
        if self.cyber_mode not in ("procedural", "fixture"):
            raise ValueError("unknown checkpoint cyber mode")
        if type(self.training_workers) is not int or not 1 <= self.training_workers <= 32:
            raise ValueError("invalid checkpoint worker count")
        controls = data.get("controls", {})
        self.comm_share = controls.get("comm_share", self.comm_share)
        self.measurement.science_every = controls.get("science_every", self.measurement.science_every)
        self.auto_regulate = controls.get("auto_regulate", self.auto_regulate)
        env_name = init.get("env", "seasons")
        if env_name not in ENVIRONMENTS:
            env_name = "seasons"
        # Read the store's clock high-water mark before closing it.
        rt_clock = max(self._restored_clock(data),
                       self.recovery.clock_floor())
        self.store.close()
        self._open_run(self.nets_n, self.hidden, self.capacity,
                       self.seed_start, fresh_store=False,
                       measure_bid=data.get("measure_bid"),
                       edge_mode=self.edge_mode, growth=self.growth,
                       env_name=env_name, runtime_budget_id=data.get('runtime_budget_id'),
                       train_budget_id=data.get("train_budget_id"),
                       rt_clock=rt_clock,
                       discovery_state=data.get("concept_discovery"))
        f = self.forest
        self._restore_development(data.get("development", {}))
        f.measure_flops = _int(data.get("measure_flops", 0))
        f.regime_probe = {
            k: {nk: _num(nv, float("inf")) for nk, nv in v.items()}
            for k, v in data.get("regime_probe", {}).items()}
        f._regime_counts = {k: _int(v)
                            for k, v in data.get("regime_counts", {}).items()}
        # Only buffers of edges between saved cells: older checkpoints carry
        # thousands left behind by removed cells (see Forest.remove_net).
        saved = set(data.get("nets") or {})
        f._stale = {eid: v for eid, v in (data.get("stale") or {}).items()
                    if set(eid[1:].split("->")) <= saved}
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
            from brainos.ecology.nets import TinyNet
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
        # Any other saved cell (measured development spawns through the
        # governed structure API, whose lineage lives in the store) is
        # re-registered here; saved membership is authoritative.
        from brainos.ecology.nets import TinyNet
        for cid in sorted(nets_data):
            if cid not in f.by_id:
                f.add_net(TinyNet(cid, f.nets[0].n_in, self.hidden,
                                  1000 + len(f.nets)))
        if getattr(self, "develop", None) is not None:
            self.develop.note_ids(nets_data)
        f.lineages_issued = max(getattr(f, "lineages_issued", 0),
                                _int(data.get("lineages_issued", 0)))
        competence = data.get("competence", {}) or {}
        for n in f.nets:
            if n.id in competence:
                n.resume(nets_data[n.id], competence[n.id])
            elif n.id in nets_data:
                n.restore(nets_data[n.id])
        # Fresh founders may themselves have been pruned. Saved membership
        # is authoritative, including suspended children absent from nets.
        for n in list(f.nets):
            if n.id not in nets_data:
                f.remove_net(n.id)
        edges_data = data.get("edges", {}) or {}
        for eid, ed in edges_data.items():
            if eid not in f.edges:
                # Dynamic/learned edges do not exist in a freshly built
                # forest: recreate them, or every restart silently drops
                # the learned topology and nodes rediscover it from
                # scratch. Edges to nets that no longer exist stay gone.
                snap = ed.get("snap", {}) or {}
                src, tgt = ed.get("source"), ed.get("target")
                if src not in f.by_id or tgt not in f.by_id:
                    continue
                f.edges[eid] = EdgeAdapter(
                    eid, src, tgt, seed=edge_seed(f.cycle, eid),
                    fixed=(self.edge_mode == "fixed"),
                    born_cycle=_int(snap.get("born_cycle", 0)),
                    joint=bool(snap.get("joint", False)),
                    n_in=_int(snap.get("n_in", 4)))
            e = f.edges[eid]
            e.restore(ed.get("snap", {}) or {})
            e.state = ed.get("state", "dormant")
            e.a, e.b = ed.get("a"), ed.get("b")
            e.w, e.version, e.sends = (_num(ed.get("w")),
                                       _int(ed.get("version")),
                                       _int(ed.get("sends")))
            e.flops = _int(ed.get("flops"))
            e.evidence = ed.get("evidence", {}) or {}
        # Retired ids are never re-proposed (forest invariant); the set
        # is not saved separately, so rebuild it from restored states.
        f._retired |= {eid for eid, e in f.edges.items()
                       if e.state == "retired"}
        # Edges were written straight into f.edges above: invalidate the
        # consultation index, or restored active edges stay invisible to
        # _active_in until some later edge change happens to mark it dirty.
        f._edge_dirty = True
        f.rho = {k: _num(v) for k, v in data["rho"].items()}
        f.last_trained = {k: _int(v, -10)
                          for k, v in data["last_trained"].items()}
        f.slot_counts = {k: _int(v)
                         for k, v in data["slot_counts"].items()}
        f.probe = {k: _num(v, float("inf"))
                   for k, v in data["probe"].items()}
        self._restore_continuation_owners(f, data)
        f.cycle = _int(data.get("cycle", 0))
        if hasattr(f.seasons, "regime_at"):
            f.seasons.regime_at(max(0, f.cycle - 1))
        self.spent_base = int(data.get("spent_base", 0))
        self.pinned = data.get("pinned")
        sun = data.get("sun", {})
        self.sun_on = bool(sun.get("on", True))
        self.income = int(sun.get("income", 350000))
        self.reserve_cap = int(sun.get("cap", data.get("capacity",
                                                       self.capacity)))
        self.spend.life = dict.fromkeys(BURN_KEYS, 0)
        self.spend.life.update({k: int(v) for k, v in
                                (data.get("life") or {}).items()
                                if k in self.spend.life})
        self.tally.skip_tally = {k: int(v)
                           for k, v in data.get("skip_tally", {}).items()}
        self.tally.div_tally = {k: int(v)
                          for k, v in data.get("div_tally", {}).items()}
        self.tally.div_by_regime = {k: int(v)
                              for k, v in data.get("div_by_regime", {}).items()}
        self.tally.legacy_regime_counters_discarded = data.get(
            "legacy_regime_counters_discarded", False)
        if data.get("regime_divergence_version") != 1:
            # Old code incremented these counts on every edge verdict. Retain
            # the trustworthy entity total without inventing regime attribution.
            actual = sum(self.tally.div_tally.values())
            self.tally.div_by_regime = {"unknown": actual} if actual else {}
            self.tally.legacy_regime_counters_discarded = True
        self.tally.div_waste = _int(data.get("div_waste", 0))
        self.tally.verdicts = data.get("verdicts", {}) or {}
        self.prev_snaps = data.get("prev_snaps", {})
        self.measurement.competence_history = data.get("competence_history", [])
        self.tally.gov_counts = {k: int(v)
                           for k, v in data.get("gov_counts", {}).items()}
        self.measurement.last_visit = data.get("last_visit", {})
        self.measurement.science = data.get("science", {})
        if data.get("science_cycle") is not None:
            self.measurement.science_cycle = data["science_cycle"]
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
        if getattr(self, "organ_reg", None) is not None \
                and data.get("organ_reg"):
            self.organ_reg.restore_state(data["organ_reg"])
        if getattr(self, "router", None) is not None \
                and data.get("router"):
            self.router.restore_state(data["router"])
        if data.get('framework'):
            self.framework.restore_state(data['framework'])
        if getattr(self, "runtime", None) is not None:
            sync_runtime(self.runtime, f, statuses=self.net_status)
        self.tally.sync_to_tip()

    def _restore_continuation_owners(self, f, data):
        """Restore state that only shapes future cycles. Checkpoints from
        before these keys existed keep the old rebuild-from-structure
        behaviour."""
        live = set(f.by_id)
        order = [nid for nid in data.get("net_order") or [] if nid in live]
        if order and set(order) == live:
            # Population order drives training picks and iteration; the
            # rebuild above re-adds cells in id order, not birth order.
            f.nets[:] = [f.by_id[nid] for nid in order]
        if "edge_discovery" in data:
            f._discovery[:] = [
                eid for eid in data["edge_discovery"] or []
                if eid not in f.edges
                and set(eid[1:].split("->")) <= live]
        if "edge_retired" in data:
            f._retired |= set(data["edge_retired"] or [])
        if "probe_cache" in data:
            self.measurement.probe_cache = {
                (r, nid): ((_int(sig[0]), tuple(tuple(x) for x in sig[1])),
                           _int(age))
                for r, nid, sig, age in data["probe_cache"] or []
                if nid in live}
        if "recent_cell_spend" in data:
            self.spend.recent_cell_spend = [
                {k: _int(v) for k, v in d.items()}
                for d in data["recent_cell_spend"] or []]
        if "lift" in data:
            self.measurement.lift = {k: _num(v) for k, v in (data["lift"] or {}).items()}
        if "net_status" in data:
            self.net_status = dict(data["net_status"] or {})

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
            self.tally.count_outcome("operator-restore-quarantine")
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
        self.measurement.competence_history = []
        self.tally.gov_counts = {}
        self.measurement.last_visit = {}
        self.measurement.science = {}
        self.manifest = {"init": init, "cycles": [], "interventions": []}
        self.running = False
        for c in cycles:
            f = self.forest
            regime, seed = c["regime"], c["seed"]
            self._purge_ghosts()
            # faithful replay, including routed cycles (doc 90)
            salt_used = f.run_cycle(regime, seed, trainees=[
                t for t in c.get("trainees") or [] if t in f.by_id] or None)
            _, probe = f.seasons.train_block(regime, seed, salt=salt_used)
            for net in f.nets:
                f.probe[net.id] = f._eval_consult(net, probe)
                f.regime_probe.setdefault(regime, {})[net.id] = f.probe[net.id]
            self.manifest["cycles"].append(c)
            self.history.append(
                self.readouts.cycle_core(regime, [], {})["strip"])
            del self.history[:-HISTORY_CAP]

    # ---------------- cell inspector (label-blind) ----------------
