"""Read-only views of engine state: science panel, journal tail, the per-cycle snapshot broadcast to the browser, and per-cell detail.

Mixin of observatory_server.Engine (split from the 2.2k-line
monolith; behaviour unchanged). Uses engine state through self.
"""
from ._shared import *  # noqa: F401,F403
from ._shared import (_clean, _finite_or_none, _guard_seed,  # noqa: F401
                      _int, _num)
from .runtime_bridge import runtime_summary
from .science_registry import hypothesis_registry


class ReadoutsMixin:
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
                              "sends": e.sends, "w": e.w,
                              "flops": e.flops}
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
            "SELECT seq, body FROM events WHERE seq > ? ORDER BY seq",
            (self.last_seq,)).fetchall()
        if rows:
            self.last_seq = max(self.last_seq, max(r[0] for r in rows))
        out = []
        for seq, body in rows:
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
                reg = self._current_regime
                if reg:
                    self.div_by_regime[reg] = self.div_by_regime.get(reg, 0) + 1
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
        return out[-limit:]

    # ---------------- snapshot ----------------
    def _snapshot(self, regime, trained, deliveries, burn=None, *, committed=False):
        """Full operator view: the cycle record plus presentation."""
        return self._present(self._cycle_core(
            regime, trained, deliveries, burn, committed=committed))

    def _cycle_core(self, regime, trained, deliveries, burn=None, *, committed=False):
        """The cycle record: measured facts the engine decides from.

        Statuses, health (the regulator's input), the population-cap
        review and telemetry all read this record and nothing else, so
        presentation code (_present) can change, or be skipped when no
        one is watching, without changing any decision (doc 110:
        committed read models only; polling cannot change decisions).
        Keys match the snapshot's, so the snapshot is a superset.
        """
        f = self.forest
        if not committed and self.history:
            regime = self.history[-1]["regime"]
        maxflops = max((n.flops for n in f.nets), default=1) or 1
        total = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        events = list(getattr(self, "_last_events", []))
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
        lin_by_child = {
            r.get("child"): r
            for r in (list(self.division.lineage) if self.division else [])
        }
        eu_map = (self.science or {}).get("edge_utility") or {}
        unavailable_list = [
            "held-probe & inference ground-truth labels",
            "other cells' internal weights & activations",
            "outputs from non-linked cells",
            "QUAL-sealed evaluation seeds",
        ]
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
            if not committed:
                st = self.net_status.get(n.id, st)
            lrec = lin_by_child.get(n.id)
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
                "lineage_reason": lrec.get("reason") if lrec else None,
                "unavailable": unavailable_list,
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
            eu_e = eu_map.get(e.id) or {}
            delta_v = _finite_or_none(eu_e.get("delta"))
            dpm = (delta_v / (e.flops / 1e6)
                   if delta_v is not None and e.flops else None)
            edges.append({
                "id": e.id, "source": e.source, "target": e.target,
                "state": e.state, "w": e.w, "a": e.a, "b": e.b,
                "sends": e.sends, "delta": deliveries.get(e.id, 0),
                "flops": e.flops, "evidence": e.evidence,
                "contrib": self._edge_contrib(e),
                "removal_delta": delta_v,
                "delta_per_mflop": _finite_or_none(dpm),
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
        recent = (self._recent_spend_shares()
                  if hasattr(self, "_recent_spend_shares") else None)
        shares = (list(recent.values()) if recent is not None
                  else [n["flops_share"] for n in nets])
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
        owners = (getattr(self, "router", None).owners.get(regime, [])
                  if getattr(self, "router", None) is not None else [])
        owner_errors = [n["mse"] for n in nets if n["id"] in owners
                        and n["mse"] is not None]
        metrics["best_owner_mse"] = min(owner_errors) if owner_errors else None
        burn = burn or dict.fromkeys(BURN_KEYS, 0)
        try:
            charged_train, train_caps = self.store.db.execute(
                "SELECT COALESCE(SUM(COALESCE(json_extract(body,'$.spent.flops'),0)),0),"
                " COALESCE(SUM(COALESCE(json_extract(body,'$.capacity.flops'),0)),0)"
                " FROM records WHERE kind='budget' AND id IS NOT ?",
                (f.measure_bid,)).fetchone()
        except Exception:
            charged_train, train_caps = budget_train, self.capacity
        resources = {
            "spend_truth": self.treasury.charged_vs_metered(),
            "income": self.income if self.sun_on else 0,
            "sun_on": self.sun_on,
            "reserve_cap": self.reserve_cap,
            "reserves": self.treasury.reserves(),
            "burn": burn,
            "lifetime_metered": dict(self.life),
            "lifetime_charged_train": charged_train,
            "lifetime_capacity_issued": train_caps,
            "reservations": held_n,
            "audit": self.treasury.audit(),
            "store_records": self.monitor.store_counts(),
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
        health_block = _clean(self._health(nets, resources))
        return {
            "cycle": f.cycle, "regime": regime, "running": self.running,
            "fault": self.fault, "fail_streak": self.fail_streak,
            "env": self.env_name, "discovery": disc,
            "nets": nets, "edges": edges, "metrics": metrics,
            "resources": resources, "freeze": freeze, "intent": intent_block,
            "stability": {
                "div_by_edge": dict(self.div_tally),
                "div_by_regime": dict(self.div_by_regime),
                "div_waste_flops": self.div_waste,
                "quarantines": self.gov_counts.get(
                    "operator-restore-quarantine", 0),
                "legacy_regime_counters_discarded": getattr(
                    self, "legacy_regime_counters_discarded", False),
            },
            "events": events, "trained": trained, "strip": strip,
            "history": list(self.history),
            "science": _clean(self.science),
            "science_cycle": getattr(self, "science_cycle", None),
            "health": health_block}

    def _present(self, core):
        """Presentation over a cycle record: operator views, readouts and
        explanations. Read-only; nothing here feeds a decision."""
        f = self.forest
        regime, trained, nets = core["regime"], core["trained"], core["nets"]
        intent_block, health_block = core["intent"], core["health"]
        rt = (runtime_summary(self.runtime)
              if getattr(self, "runtime", None) is not None else None)
        rt_cells = (rt or {}).get("cells") or {}
        for n in nets:
            n["cell_runtime"] = rt_cells.get(n["id"])
        # Per-cell operational record (doc 72): purpose, objective,
        # current action and measured contribution, for every env.
        OPV.attach(nets, self.env_name, regime,
                   competence=(self.science or {}).get("competence"),
                   tactics=({r: self._scenario_intel(r)["tactic"]
                             for r in f.seasons.schedule()}
                            if self.env_name == "cyber" else None),
                   operator_intent=(intent_block or {}).get("objective"))
        tasks_block = _clean(self.task_learner.block()
                             if self.task_learner else None)
        tel_summary = _clean(self.monitor.telemetry.summary())
        intent_view = _clean(self._intent_view(
            regime, nets, intent_block, health_block, tasks_block))
        metrics, resources = core["metrics"], core["resources"]
        edges = core["edges"]
        return {"net_status_basis": (
                    "stepped cycle: status from this cycle's training"
                    if trained else
                    "poll snapshot: no cycle was stepped for this "
                    "render, so per-net status (learning/starving) is "
                    "provisional — idle_cycles is factual, status is "
                    "carried from the last stepped cycle"),
                "cycle": core["cycle"], "regime": regime,
                "running": core["running"],
                "elapsed_s": round(
                    time.time() - getattr(self, "started_at", time.time()), 1),
                "speed": self.speed, "pinned": self.pinned,
                "fault": core["fault"], "fail_streak": core["fail_streak"],
                "arm": f.arm, "seed_start": self.seed_start,
                "env": self.env_name, "schedule": f.seasons.schedule(),
                "config": {"env": self.env_name,
                           "cyber_mode": self.cyber_mode,
                           "training_workers": f.training_workers,
                           "edge_mode": self.edge_mode,
                           "growth": self.growth,
                           "nets": self.nets_n, "hidden": self.hidden},
                "discovery": core["discovery"],
                "runtime": _clean(rt),
                "nets": nets, "edges": edges, "metrics": metrics,
                "resources": resources, "freeze": core["freeze"],
                "intent": intent_block,
                "intent_view": intent_view,
                "sun": {"on": self.sun_on, "income": self.income,
                        "cap": self.reserve_cap},
                "stability": core["stability"],
                "events": core["events"], "trained": trained,
                "strip": core["strip"],
                "history": core["history"],
                "science": core["science"],
                "science_cycle": core["science_cycle"],
                "science_defs": self.DEFS,
                "science_registry": hypothesis_registry(),
                "goal0_status": self.monitor.goal0_status,
                "goal0_summary": (
                    _clean({k: v for k, v in self.monitor.goal0_cache.items()
                            if k != "rows"})
                    if self.monitor.goal0_cache else None),
                "competence_history": list(self.competence_history),
                "lineage": _clean(list(self.division.lineage)
                                  if self.division else
                                  sorted(self._lineage_records(),
                                         key=lambda r: (r.get("born", 0),
                                                        str(r.get("child"))))[-40:]),
                "development": _clean(self._development_readout()),
                "concept_discovery": _clean(self._discovery_readout()),
                "development_mode": getattr(self, "development", "measured"),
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
                "tasks": tasks_block,
                "framework": _clean(self.framework.block()),
                "capabilities": _clean(self._capabilities_view(
                    nets, rt, tasks_block)),
                "telemetry": tel_summary,
                "cyber": CY.soc_block({
                    "env": self.env_name, "regime": regime,
                    "scenario_intel": self._scenario_intel(regime),
                    "schedule": f.seasons.schedule(),
                    "procedural": hasattr(f.seasons, "regime_at"),
                    "metrics": metrics, "nets": nets, "edges": edges,
                    "resources": resources, "science": _clean(self.science),
                    "telemetry": tel_summary, "tasks": tasks_block}),
                "health": health_block,
                "routing": _clean(self.router.block(self.forest)
                                  if getattr(self, "router", None) is not None
                                  else None),
                "coverage": self.monitor.coverage(),
                "not_implemented": (
                    ["structural development: legacy demo DevOps/Division/"
                     "Creation arm is running (src ForestDevelopment is off)"]
                    if getattr(self, "develop", None) is None else []) + (
                    ["concept discovery (cognition.concepts / acquisition) "
                     "runs only in cyber runs"]
                    if getattr(self, "discovery", None) is None else []) + [
                    "research value calibration, full learning-artifact "
                    "versioning, and collective reliability routing remain open"]}

    def _health(self, nets, resources=None, window=120):
        """What the run is telling us, from committed measurements only.

        Read-only diagnosis over the telemetry ring (last `window`
        cycles) and the latest science block: where compute goes, how
        long the budget lasts, which campaigns are (not) improving,
        whether cells differentiate, whether each edge earns its cost,
        and how much structure churns. Findings are ranked; each names
        its evidence and a suggested lever. Unknown stays unknown.
        """
        recs = self.monitor.telemetry.history(limit=window)
        f = self.forest
        out = {"window": len(recs),
               "cycles": ([recs[0]["cycle"], recs[-1]["cycle"]]
                          if recs else None)}
        burn = dict.fromkeys(BURN_KEYS, 0)
        for r in recs:
            b = (r.get("resources") or {}).get("burn") or {}
            for k in burn:
                burn[k] += b.get(k, 0) or 0
        total = sum(burn.values())
        n = max(1, len(recs))
        per = {k: v / n for k, v in burn.items()}
        income = self.income if self.sun_on else 0
        out["spend"] = {
            "per_cycle": per,
            "share": ({k: v / total for k, v in burn.items()}
                      if total else None),
            "income": income,
            "training_budget_per_cycle": per["cell_train"]
            + per["edge_total"],
            "comm_cap": f.comm_cap, "comm_share": self.comm_share,
            "comm_skipped": f.comm_skipped,
            "evidence_cap": getattr(f, "evidence_cap", None),
            "evidence_share": getattr(self, "evidence_share", None),
            "evidence_deferred": getattr(f, "evidence_deferred", 0),
            "science_every": self.science_every}
        res = self.treasury.reserves()
        deficit = out["spend"]["training_budget_per_cycle"] - income
        out["budget"] = {"reserves": res, "cap": self.reserve_cap,
                         "fraction": (res / self.reserve_cap
                                      if self.reserve_cap else None),
                         "deficit_per_cycle": deficit,
                         "runway_cycles": (res / deficit
                                           if deficit > 0 else None)}
        status = {}
        for r in recs:
            for c in r.get("nets") or []:
                k = c.get("status")
                status[k] = status.get(k, 0) + 1
        cs = sum(status.values())
        out["activity"] = {"counts": status,
                           "learning_fraction": (status.get("learning", 0)
                                                 / cs if cs else None)}
        rt = getattr(self, "router", None)
        if rt is not None and rt.enabled and rt.owner_cycles:
            # Routing mode (doc 90): a non-owner idling on another
            # campaign's cycle is by design, not starvation. Learning is
            # measured over the owners who were offered the cycle.
            out["activity"]["all_cells_fraction"] =                 out["activity"]["learning_fraction"]
            out["activity"]["learning_fraction"] = (rt.owner_trained
                                                    / rt.owner_cycles)
            out["activity"]["basis"] = "owners of the cycle's campaign"
        half = len(recs) // 2
        reg, population = {}, {}
        for i, r in enumerate(recs):
            if r.get("avg_mse") is None:
                continue
            k = "early" if i < half else "late"
            population.setdefault(r["regime"], {}).setdefault(k, []).append(r["avg_mse"])
            measured = r.get("best_owner_mse")
            if measured is None:
                measured = r.get("best_mse")
            if measured is not None:
                reg.setdefault(r["regime"], {}).setdefault(k, []).append(measured)
        def trends(groups):
            rows = []
            for g, values in sorted(groups.items()):
                early = values.get("early", [])
                late = values.get("late", [])
                e = sum(early)/len(early) if early else None
                lt = sum(late)/len(late) if late else None
                rows.append({"regime": g, "early": e, "late": lt,
                             "change": (lt-e)/e if e and lt is not None else None})
            return rows
        learning = trends(reg)
        out["learning"] = learning
        out["learning_basis"] = "best-owner diagnostic; best-available fallback, not deployment utility"
        out["population_learning"] = trends(population)
        sc = self.science or {}
        diff = sc.get("differentiation") or {}
        out["organization"] = {
            "cells": len(f.nets),
            "diversity": recs[-1].get("diversity") if recs else None,
            "differentiation_mean_D": diff.get("mean_D"),
            "science_cycle": self.science_cycle}
        edges = []
        for eid, v in (sc.get("edge_utility") or {}).items():
            fl = v.get("flops")
            d = v.get("delta")
            edges.append({"id": eid, "delta": d, "flops": fl,
                          "sends": v.get("sends"),
                          "delta_per_mflop": (d / (fl / 1e6)
                                              if fl and d is not None
                                              else None)})
        edges.sort(key=lambda e: -(e["flops"] or 0))
        useless = [e for e in edges if (e["delta"] or 0) <= 0]
        out["communication"] = {
            "edges": edges, "valued": len(edges),
            "no_value": len(useless),
            "no_value_flops": sum(e["flops"] or 0 for e in useless)}
        ek = (self.monitor.telemetry.summary() or {}).get("event_kind_totals") or {}
        out["churn"] = {k: ek.get(k, 0) for k in (
            "cell-added", "cell-removed", "operator-devop-compete-start",
            "operator-devop-compete-kept-both", "operator-devop-prune",
            "structure-refused")}
        trial = self.devops.trial if self.devops is not None else None
        unavailable = ([p for p in (trial["a"], trial["b"]) if p not in f.by_id]
                       if trial else [])
        starved = [n["id"] for n in nets if (n.get("idle_cycles") or 0) >= 12]
        out["progress"] = {
            "state": ("blocked-development" if unavailable else
                      "unserved-learning-demand" if starved else "running"),
            "unavailable_trial_participants": unavailable,
            "starved_cells": starved,
            "trial_pending": trial is not None}
        out["findings"] = self._findings(out)
        # --- Metabolism: separate charged ledger vs metered work ---
        truth = (resources or {}).get("spend_truth") or {}
        out["metabolism"] = {
            "charged": {
                "training_budget_flops": truth.get("charged_flops_train"),
                "capacity_issued": truth.get("capacity_issued"),
                "reservations_this_cycle": (resources or {}).get("reservations"),
                "audit_balanced": ((resources or {}).get("audit") or {}).get("balanced"),
            },
            "metered": {
                "cell_train_total": (resources or {}).get("lifetime_metered", {}).get("cell_train"),
                "edge_total": (resources or {}).get("lifetime_metered", {}).get("edge_total"),
                "measured_eval_total": (resources or {}).get("lifetime_metered", {}).get("measured"),
                "per_cycle_train": per["cell_train"],
                "per_cycle_comm": per["edge_total"],
                "per_cycle_measure": per["measured"],
                "burn_to_income": (
                    out["spend"]["training_budget_per_cycle"] / income
                    if income > 0 else None),
            },
        }
        # --- Regulatory condition signals (measured only) ---
        unmeasured_cells = sum(1 for c in nets if c.get("mse") is None)
        regimes_seen = [r.get("regime") for r in recs[-20:] if r.get("regime")]
        switches = sum(1 for i in range(1, len(regimes_seen))
                       if regimes_seen[i] != regimes_seen[i - 1])
        starving_n = sum(1 for c in nets if (c.get("idle_cycles") or 0) >= 12)
        out["signals"] = {
            "computational_pressure": (
                round(out["spend"]["training_budget_per_cycle"] / income, 3)
                if income > 0 else None),
            "learning_demand": (
                round(sum(1 for g in learning if (g.get("late") or 0) > 0.2)
                      / max(1, len(learning)), 3) if learning else None),
            "uncertainty": (
                round(unmeasured_cells / max(1, len(nets)), 3) if nets else None),
            "environmental_instability": (
                round(switches / max(1, len(regimes_seen) - 1), 3)
                if len(regimes_seen) > 1 else 0.0),
            "comm_congestion": {
                "comm_share": round(out["spend"]["share"]["edge_total"], 3)
                if out["spend"]["share"] else None,
                "comm_skipped": f.comm_skipped,
            },
            "developmental_pressure": sum(
                out["churn"].get(k, 0) for k in ("cell-added", "cell-removed")),
            "resource_competition": {
                "concentration_hhi": (recs[-1].get("concentration")
                                      if recs else None),
                "starving_cells": starving_n,
            },
            "stability": {
                "divergences": sum((self.div_tally or {}).values()),
                "div_waste_flops": self.div_waste,
            },
        }
        # --- Functional health matrix (10 spec conditions) ---
        last_diag_codes = {d.get("code") for d in (
            (recs[-1].get("diagnostics") if recs else None) or [])}
        ret_vals = [v for v in ((sc.get("retention") or {}).get(
            "delta_vs_last_visit") or {}).values() if v is not None]
        ret_loss = [v for v in ret_vals if v < -0.02]
        stuck_n = sum(1 for g in learning if g.get("late") is not None
                      and g["late"] > 0.2
                      and (g.get("change") is None or g["change"] > -0.05))
        skips_sum = sum(c.get("skips", 0) for c in nets)
        conc = recs[-1].get("concentration") if recs else None
        out["functional_health"] = [
            {"key": "unmet_objectives", "label": "Persistent unmet objectives",
             "status": ("warn" if stuck_n or "intent_below_target" in last_diag_codes else "ok"),
             "evidence": ("%d stuck campaign(s): %s (error > 0.2, not improving)" % (
                 stuck_n, ", ".join("%s %.3f" % (g["regime"], g["late"])
                                    for g in learning
                                    if g.get("late") is not None and g["late"] > 0.2
                                    and (g.get("change") is None or g["change"] > -0.05)))
                          if stuck_n
                          else ("intent below target" if "intent_below_target" in last_diag_codes else "within target"))},
            {"key": "declining_competence", "label": "Declining competence (same regime)",
             "status": "warn" if "mse_regressing" in last_diag_codes else "ok",
             "evidence": "same-regime MSE regressed >50%" if "mse_regressing" in last_diag_codes else "no same-regime regression"},
            {"key": "repeated_failures", "label": "Repeated refused / failed actions",
             "status": "warn" if skips_sum > 10 or out["churn"].get("structure-refused", 0) > 0 else "ok",
             "evidence": "slot skips %d · structure refused %d" % (skips_sum, out["churn"].get("structure-refused", 0))},
            {"key": "excessive_churn", "label": "Excessive developmental churn",
             "status": "warn" if (out["churn"].get("cell-added", 0) >= 5 and out["churn"].get("operator-devop-compete-kept-both", 0) >= 5) else "ok",
             "evidence": "+%d / -%d cells · %d kept-both duels" % (out["churn"].get("cell-added", 0), out["churn"].get("cell-removed", 0), out["churn"].get("operator-devop-compete-kept-both", 0))},
            {"key": "redundant_compute", "label": "Redundant computation (near-clones)",
             "status": ("not_measured" if out["organization"]["diversity"] is None
                        else ("warn" if out["organization"]["diversity"] < 1e-3 and len(nets) > 1 else "ok")),
             "evidence": "diversity %.1e" % out["organization"]["diversity"] if out["organization"]["diversity"] is not None else "not measured"},
            {"key": "unproductive_comm", "label": "Unproductive communication",
             "status": ("not_measured" if not out["communication"]["valued"]
                        else ("warn" if out["communication"]["no_value"] > 0 else "ok")),
             "evidence": "%d/%d edges delta<=0" % (out["communication"]["no_value"], out["communication"]["valued"]) if out["communication"]["valued"] else "no edges measured"},
            {"key": "learning_starvation", "label": "Learning starvation",
             "status": ("crit" if "learning_frozen" in last_diag_codes else ("warn" if (out["activity"]["learning_fraction"] or 1.0) < 0.5 or starving_n else "ok")),
             "evidence": "%.0f%% cell-cycles learning · %d starving" % ((out["activity"]["learning_fraction"] or 0) * 100, starving_n)},
            {"key": "competence_loss", "label": "Loss of acquired competence (retention)",
             "status": ("not_measured" if not ret_vals else ("warn" if ret_loss else "ok")),
             "evidence": ("%d cell(s) regressed vs last visit (worst %+.3f MSE, threshold -0.02)"
                          % (len(ret_loss), min(ret_loss)) if ret_loss else
                          "%d cell(s) regressed vs last visit" % len(ret_loss))
             if ret_vals else "first visit (no prior baseline)"},
            {"key": "capability_concentration", "label": "Concentration of critical capabilities",
             "status": ("not_measured" if conc is None else ("warn" if conc > 0.5 else "ok")),
             "evidence": "HHI %.3f" % conc if conc is not None else "not measured"},
            {"key": "stale_knowledge", "label": "Stale / unmeasured knowledge",
             "status": ("warn" if unmeasured_cells > 0 or "science_stale" in last_diag_codes else "ok"),
             "evidence": "%d unmeasured cell(s) · science %s cycle(s) old (cadence %d)%s" % (
                 unmeasured_cells,
                 (self.forest.cycle - self.science_cycle)
                 if self.science_cycle is not None else "–",
                 self.science_every,
                 " · BEHIND CADENCE" if "science_stale" in last_diag_codes else "")},
        ]
        # --- Compact metabolism & reserve history for HEALTH chart ---
        out["history"] = [
            {
                "cycle": r.get("cycle"),
                "income": (r.get("resources") or {}).get("income") or 0,
                "train": ((r.get("resources") or {}).get("burn") or {}).get("cell_train") or 0,
                "comm": ((r.get("resources") or {}).get("burn") or {}).get("edge_total") or 0,
                "meas": ((r.get("resources") or {}).get("burn") or {}).get("measured") or 0,
                "reserves_frac": (
                    ((r.get("resources") or {}).get("reserves") or 0)
                    / max(1, (r.get("resources") or {}).get("reserve_cap") or 1)),
            }
            for r in recs[-60:]
        ]
        if getattr(self, "organ_reg", None) is not None:
            out["regulation"] = self.organ_reg.block(self)
        return out

    @staticmethod
    def _findings(h):
        F = []

        def add(sev, title, evidence, lever):
            F.append({"severity": sev, "title": title,
                      "evidence": evidence, "lever": lever})
        progress = h.get("progress") or {}
        if progress.get("unavailable_trial_participants"):
            add("high", "Development blocked by invalid trial",
                "unavailable participants: " + ", ".join(progress["unavailable_trial_participants"]),
                "invalidate the trial through the shared progress contract")
        if progress.get("starved_cells"):
            add("medium", "Cells lack learning opportunities",
                "idle >=12 cycles: " + ", ".join(progress["starved_cells"]),
                "bounded fair admission; reserves alone do not establish health")
        sh = (h["spend"] or {}).get("share") or {}
        tr = sh.get("cell_train", 0)
        ed = sh.get("edge_total", 0)
        me = sh.get("measured", 0)
        if tr and ed > 2 * tr:
            add("high", "Communication is crowding out learning",
                "messages use %.0f%% of compute vs %.0f%% for training "
                "(%.1fx)" % (ed * 100, tr * 100, ed / tr),
                "lower the communication share (economics control) or "
                "retire edges with the lowest value per flop")
        b = h["budget"]
        if b["fraction"] is not None and b["fraction"] < 0.05:
            add("high", "Budget exhausted",
                "reserves %d of %d (%.1f%%), spending %.0f per cycle "
                "above income" % (b["reserves"], b["cap"],
                                  b["fraction"] * 100,
                                  max(0, b["deficit_per_cycle"])),
                "cap communication, raise income, or slow the cycle rate")
        lf = h["activity"]["learning_fraction"]
        if lf is not None and lf < 0.5:
            poor = b["fraction"] is not None and b["fraction"] < 0.05
            add("high" if poor else "medium",
                "Cells are mostly not learning",
                "only %.0f%% of cell-cycles trained" % (lf * 100),
                "free training budget (see communication and budget)"
                if poor else "budget is fine: the scheduler grants few "
                "training slots per cycle (slot allocation, not money)")
        stuck = [g for g in h["learning"] if g["late"] is not None
                 and g["late"] > 0.2
                 and (g["change"] is None or g["change"] > -0.05)]
        if stuck:
            add("medium", "Campaigns not improving",
                ", ".join("%s %.3f" % (g["regime"], g["late"])
                          for g in stuck),
                "these need specialization or knowledge, not more of the "
                "same training (docs 67, 70, 75)")
        org = h["organization"]
        if org["diversity"] is not None and org["diversity"] < 1e-3:
            add("medium", "Cells are near-clones",
                "diversity %.1e across %d cells" % (org["diversity"],
                                                    org["cells"]),
                "the population adds compute without adding function; "
                "interference-driven fission separates them (doc 75)")
        c = h["communication"]
        if c["no_value"]:
            add("medium", "Edges with no measured value",
                "%d of %d active edges have removal delta <= 0 "
                "(%.1fM flops)" % (c["no_value"], c["valued"],
                                   c["no_value_flops"] / 1e6),
                "retire them; value is re-measured every science cycle")
        ch = h["churn"]
        if (ch.get("cell-added", 0) >= 5
                and ch.get("operator-devop-compete-kept-both", 0) >= 5):
            add("low", "Structural churn without resolution",
                "%d cells added, %d removed, %d competitions kept both"
                % (ch["cell-added"], ch["cell-removed"],
                   ch["operator-devop-compete-kept-both"]),
                "operations fire by fixed priority; needs the "
                "developmental selector (doc 71 A1)")
        if me > 0.3:
            add("low", "Measurement is a large share of compute",
                "%.0f%% (separate measurement budget)" % (me * 100),
                "science cadence is every %d cycles"
                % h["spend"]["science_every"])
        order = {"high": 0, "medium": 1, "low": 2}
        F.sort(key=lambda x: order[x["severity"]])
        return F

    # ---------------- operator controls ----------------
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
                    "mse_series": mse_series,
                    "mse_points": [
                        {"cycle": h["cycle"], "regime": h.get("regime"),
                         "mse": _finite_or_none((h.get("mse") or {}).get(net_id))}
                        for h in self.history[-60:]
                    ],
                    "cell_runtime": (
                        runtime_summary(self.runtime).get("cells", {}).get(net_id)
                        if getattr(self, "runtime", None) is not None else None),
                    "unavailable": [
                        "held-probe & inference ground-truth labels",
                        "other cells' internal weights & activations",
                        "outputs from non-linked cells",
                        "QUAL-sealed evaluation seeds",
                    ]}

    def _intent_view(self, regime, nets, intent_block, health_block,
                     tasks_block):
        """Unified motivational & actionable view across all environments."""
        ops = [n.get("operational") for n in nets if n.get("operational")]
        purpose = (ops[0]["purpose"] if ops
                   else ("protect the simulated estate"
                         if self.env_name == "cyber"
                         else "predict seasonal stream within budget"))
        self_intent_count = sum(1 for o in ops if o.get("intent"))
        proposals = []

        # 1. Organism Regulator disagreement/homeostatic proposals
        reg_diag = ((health_block or {}).get("regulation") or {}).get(
            "disagreement")
        if reg_diag:
            sel = reg_diag.get("selected")
            executed = bool(reg_diag.get("executed"))
            for c in reg_diag.get("candidates") or []:
                op = c.get("operation")
                if op == sel:
                    status = "committed" if executed else "proposed"
                    reason = (
                        reg_diag.get("selection_reason") if executed
                        else "%s (advisory only; not yet executed)" % (
                            reg_diag.get("selection_reason") or "selected"))
                else:
                    status = "deferred"
                    reason = "higher cost or not selected"
                proposals.append({
                    "id": "reg:" + str(op),
                    "originator": "OrganismRegulator (doc 77)",
                    "trigger": "disagreement=%s (%s)" % (
                        reg_diag.get("diagnosis"), reg_diag.get("reason")),
                    "action": op,
                    "intended_outcome": "reduce population error/disagreement",
                    "cost": c.get("cost_now"),
                    "benefit": c.get("benefit"),
                    "uncertainty": c.get("uncertainty"),
                    "status": status,
                    "reason": reason,
                })

        # 2. CreationController proposals (need -> vote -> spawn/reject)
        if getattr(self, "creation", None) is not None:
            for p in reversed(self.creation.proposals[-6:]):
                need = p.get("need") or {}
                spawned = p.get("spawned")
                refused = p.get("refused")
                if spawned:
                    p_status = "completed"
                    p_reason = "quorum agreed (%s/%s)" % (
                        p.get("agreed"), p.get("quorum"))
                elif refused:
                    p_status = ("waiting-resources"
                                if "budget" in str(refused).lower()
                                else "blocked")
                    p_reason = str(refused)
                else:
                    p_status = "abandoned"
                    p_reason = "quorum rejected (%s/%s)" % (
                        p.get("agreed"), p.get("quorum"))
                proposals.append({
                    "id": "create:c%s:%s" % (p.get("cycle"),
                                             need.get("campaign")),
                    "originator": "CreationController (quorum %s/%s)" % (
                        p.get("agreed"), p.get("quorum")),
                    "trigger": "need on %s (best MSE %s)" % (
                        need.get("campaign"),
                        round(need.get("best_mse", 0), 3)),
                    "action": ("spawn blank %s" % spawned.upper()
                               if spawned else "spawn blank cell"),
                    "intended_outcome": "cover %s deficiency" % p.get("curriculum"),
                    "cost": 1000,
                    "benefit": "new specialist capacity",
                    "uncertainty": "high",
                    "status": p_status,
                    "reason": p_reason,
                })

        # 3. DevOps proposals/trials/operations
        if getattr(self, "devops", None) is not None:
            if self.devops.trial:
                t = self.devops.trial
                proposals.append({
                    "id": "trial:%s:%s" % (t.get("a"), t.get("b")),
                    "originator": "DevOps (head-to-head trial)",
                    "trigger": "overlapping best campaign %s" % t.get("campaign"),
                    "action": "compete %s vs %s" % (
                        str(t.get("a")).upper(), str(t.get("b")).upper()),
                    "intended_outcome": "prune dominated duplicate",
                    "cost": 250,
                    "benefit": "eliminate redundant cell",
                    "uncertainty": "medium",
                    "status": "executing",
                    "reason": "collecting trial window samples",
                })
            for op in reversed(self.devops.ops[-6:]):
                kind = op.get("op")
                st = ("waiting-resources" if op.get("outcome") == "deferred"
                      else ("abandoned" if "rejected" in str(kind)
                            or op.get("outcome") == "rejection"
                            else "completed"))
                proposals.append({
                    "id": "devop:%s:%s" % (kind, op.get("node", "")),
                    "originator": "DevOps",
                    "trigger": str(op.get("evidence"))[:80],
                    "action": "%s %s" % (kind, op.get("node", op.get("campaign", ""))),
                    "intended_outcome": (
                        DEVOP_CATALOGUE.get(kind, {}).get("does")
                        or kind),
                    "cost": 250 if kind in ("prune", "merge") else None,
                    "benefit": op.get("outcome") or "structural adaptation",
                    "uncertainty": "medium",
                    "status": st,
                    "reason": op.get("outcome") or "evidence threshold met",
                })

        # 4. TaskLearner candidate & locked tasks (cyber)
        if tasks_block:
            from tasks import TASKS as CYBER_TASKS
            t_map = tasks_block.get("tasks") or {}
            recent = tasks_block.get("recent") or []
            last_task = recent[-1] if recent else None
            for tid, info in t_map.items():
                spec = CYBER_TASKS.get(tid, {})
                if regime not in (spec.get("regimes") or ()) and not (
                        last_task and last_task.get("task") == tid):
                    continue
                if not info.get("unlocked"):
                    st = "waiting-authority"
                    why = "high-risk capability locked until proven skill"
                elif last_task and last_task.get("task") == tid:
                    st = ("blocked" if last_task.get("blocked")
                          else ("completed" if last_task.get("ok") else "failed"))
                    why = last_task.get("detail") or ("ucb executed" if last_task.get("ok") else "execution failed")
                else:
                    st = "proposed"
                    why = "regime-relevant UCB candidate (skill %s)" % info.get("skill")
                proposals.append({
                    "id": "task:" + tid,
                    "originator": "TaskLearner (%s)" % info.get("connector_kind"),
                    "trigger": "campaign %s active" % regime,
                    "action": tid,
                    "intended_outcome": info.get("label"),
                    "cost": spec.get("flops"),
                    "benefit": "skill %s · reward %s" % (
                        info.get("skill"), info.get("reward_ema")),
                    "uncertainty": "low" if info.get("attempts") else "high",
                    "status": st,
                    "reason": why,
                })

        # 5. Live intent service allocation objective
        if intent_block:
            avail = intent_block.get("availability")
            proposals.append({
                "id": "intent:allocate",
                "originator": "IntentService (live loop)",
                "trigger": "demand tick on regime %s" % regime,
                "action": "predict + allocate under permit",
                "intended_outcome": "maintain >= 99% availability",
                "cost": 300,
                "benefit": (
                    "%.1f%% avail" % (avail * 100)
                    if avail is not None else "unknown"),
                "uncertainty": "low",
                "status": ("blocked" if intent_block.get("blocked") else "executing"),
                "reason": "%d blocked / %d ticks" % (
                    intent_block.get("blocked", 0),
                    intent_block.get("ticks", 0)),
            })

        hierarchy = [
            {"level": "purpose", "title": purpose,
             "status": "active", "source": "environment authorization"},
            {"level": "objective",
             "title": (intent_block["objective"] if intent_block
                       else ("contain %s campaign risk" % regime
                             if self.env_name == "cyber"
                             else "minimize held-probe error on %s" % regime)),
             "status": "active",
             "source": ("operator objective" if intent_block
                        else "environment stream / scheduler")},
            {"level": "subobjectives",
             "title": "%d cell operational objective(s) · %d self-selected" % (
                 len(ops), self_intent_count),
             "status": "executing" if ops else "idle",
             "source": "per-cell operational record (doc 72)"},
        ]
        recruitment = {
            "cells_active": len(nets),
            "cells_dormant": len(self.devops.suspended) if self.devops else 0,
            "cells_retired": len(self.devops.retired) if self.devops else 0,
            "connectors": (
                [self.task_connector.name + " (" + self.task_connector.kind + ")"]
                if getattr(self, "task_connector", None) else []),
            "workflows": (list(DEVOP_CATALOGUE.keys())
                          if self.devops else []),
            "models": ["TinyNet 4-h-1 (%d cells)" % len(nets)],
            "budget_id": self.budget_id,
        }
        return {
            "purpose": purpose,
            "self_selected_count": self_intent_count,
            "cell_count": len(ops),
            "hierarchy": hierarchy,
            "proposals": proposals[:24],
            "recruitment": recruitment,
        }

    def _capabilities_view(self, nets, rt, tasks_block):
        """Cross-cutting capability inventory (spec section 11)."""
        from tasks import TASKS as CYBER_TASKS
        caps = []
        if tasks_block:
            for tid, info in (tasks_block.get("tasks") or {}).items():
                spec = CYBER_TASKS.get(tid, {})
                caps.append({
                    "kind": "tool/skill",
                    "name": tid,
                    "provenance": "src/brainos/capabilities/skills.py + demo/tasks.py (%s)" % info.get("connector_kind"),
                    "available": bool(info.get("unlocked")),
                    "authority": "effect:cyber-task:" + tid,
                    "cost": spec.get("flops"),
                    "utilization": info.get("attempts", 0),
                    "reliability": info.get("skill"),
                })
        caps.append({
            "kind": "model", "name": "TinyNet",
            "provenance": "src/brainos/ecology/nets.py",
            "available": True, "authority": "training-budget",
            "cost": "per-flop", "utilization": len(nets),
            "reliability": None,
        })
        caps.append({
            "kind": "infrastructure", "name": "Runtime + Scheduler + Medium",
            "provenance": "src/brainos/app/runtime.py",
            "available": rt is not None, "authority": "lifecycle/effect permits",
            "cost": "1 tick/cell",
            "utilization": (rt or {}).get("scheduler_ticks_total", 0),
            "reliability": None,
        })
        framework = self.framework.block()
        for name, source, use, cost in (
            ('ResearchService', 'cognition/epistemic.py', framework['research']['completed'], 'declared validation FLOPs'),
            ('Evidence analysis activities', 'cognition/activities.py', len(framework['activities']['recent']), '1 tick/job'),
            ('Reliability diagnostics', 'cognition/reliability.py', framework['reliability']['verified_events'], 'existing observed task outcomes'),
            ('Reserve interoception', 'ecology/interoception.py', framework['interoception']['cycle'], 'diagnostic scalar updates')):
            caps.append(dict(kind='framework service', name=name, provenance='src/brainos/' + source,
                             available=True, authority='existing runtime scope', cost=cost,
                             utilization=use or 0, reliability=None))
        return caps

    def cycle_history(self, cycle_num):
        """Historical state snapshot for a specific past cycle."""
        with self.lock:
            recs = self.monitor.telemetry.history(limit=HISTORY_CAP)
            rec = next((r for r in recs if r.get("cycle") == cycle_num), None)
            strip = next((h for h in self.history if h.get("cycle") == cycle_num), None)
            comp = next((c for c in self.competence_history
                         if c.get("cycle") == cycle_num), None)
            try:
                rows = self.store.db.execute(
                    "SELECT seq, body FROM events ORDER BY seq DESC LIMIT 250"
                ).fetchall()
                ev_at = []
                for seq, body in reversed(rows):
                    try:
                        d = json.loads(body)
                    except ValueError:
                        continue
                    if d.get("cycle") == cycle_num:
                        d["seq"] = seq
                        ev_at.append(d)
            except Exception:
                ev_at = []
            return {
                "requested_cycle": cycle_num,
                "record": rec,
                "strip": strip,
                "competence": comp,
                "events": ev_at,
            }

    # ---------------- pub/sub ----------------
