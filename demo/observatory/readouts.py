"""Readouts: the Observatory's read model.

The cycle record (cycle_core) holds the measured facts the engine
decides from; the presentation (present) builds operator views over it;
health, findings, per-cell detail, the intent and capability views and
the cycle history are readouts over committed state. The service owns no
state: every value is read from the engine's owners (forest, treasury,
measurement, tally, spend, monitor, controllers). Nothing here feeds a
decision except the cycle record itself (doc 110: committed read models
only; polling cannot change decisions).
"""
from ._shared import *  # noqa: F401,F403
from ._shared import (_clean, _finite_or_none, _guard_seed,  # noqa: F401
                      _int, _num)
from .runtime_bridge import runtime_summary
from .science_registry import hypothesis_registry
from .workbench import current_pools, project


class Readouts:
    def __init__(self, engine):
        self.e = engine

    # ---------------- snapshot ----------------
    def snapshot(self, regime, trained, deliveries, burn=None, *, committed=False):
        """Full operator view: the cycle record plus presentation."""
        return self.present(self.cycle_core(
            regime, trained, deliveries, burn, committed=committed))

    def cycle_core(self, regime, trained, deliveries, burn=None, *, committed=False):
        """The cycle record: measured facts the engine decides from.

        Statuses, health (the regulator's input), the population-cap
        review and telemetry all read this record and nothing else, so
        presentation code (_present) can change, or be skipped when no
        one is watching, without changing any decision (doc 110:
        committed read models only; polling cannot change decisions).
        Keys match the snapshot's, so the snapshot is a superset.
        """
        f = self.e.forest
        if not committed and self.e.history:
            regime = self.e.history[-1]["regime"]
        maxflops = max((n.flops for n in f.nets), default=1) or 1
        total = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        events = list(self.e.tally.last_events)
        skipped_now = {r.get("net") for r in events
                       if r.get("kind") == "slot-skipped-budget"}
        in_delta, out_delta = {}, {}
        for e in f.edges.values():
            d = deliveries.get(e.id, 0)
            out_delta[e.source] = out_delta.get(e.source, 0) + d
            in_delta[e.target] = in_delta.get(e.target, 0) + d
        disc = {"queue": len(getattr(f, "_discovery", [])),
                "retired": len(getattr(f, "_retired", set()))}
        intent = self.e.intent
        ticks = intent["ticks"] if intent else 0
        durable_lineage = (list(self.e.division.lineage) if self.e.division else
                           self.e._lineage_records())
        lin_by_child = {
            r.get("child"): r
            for r in durable_lineage
        }
        eu_map = (self.e.measurement.science or {}).get("edge_utility") or {}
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
                st = self.e.net_status.get(n.id, st)
            lrec = lin_by_child.get(n.id)
            nets.append({
                "id": n.id, "params": n.n_params(), "flops": n.flops,
                "hidden": n.n_hidden, "architecture": n.architecture(),
                "experience": n.experience, "gains": n.gains(),
                "mse": _finite_or_none(f.probe[n.id]),
                "rho": _finite_or_none(f.rho[n.id]),
                "slots": f.slot_counts[n.id],
                "trained": n.id in trained,
                "idle_cycles": idle,
                "flops_share": n.flops / max(1, total),
                "size_norm": (n.flops / maxflops) ** 0.5,
                "status": st,
                "skips": self.e.tally.skip_tally.get(n.id, 0),
                "in_msgs": in_delta.get(n.id, 0),
                "out_msgs": out_delta.get(n.id, 0),
                "lift": self.e.measurement.lift.get(n.id, 0.0),
                "parent": getattr(n, "parent", None) or (lrec or {}).get("parent"),
                "born": (getattr(n, "born_cycle", None) if getattr(n, "born_cycle", None) is not None
                         else (lrec or {}).get("born")),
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
        domain = getattr(self.e.framework, 'domain_learning', None)
        if domain is not None:
            for row in nets:
                row['functional_role'] = domain.role(row['id'])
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
                "contrib": self.e.measurement.edge_contrib(e),
                "removal_delta": delta_v,
                "delta_per_mflop": _finite_or_none(dpm),
                "divs": self.e.tally.div_tally.get(e.id, 0),
                "streak": getattr(e, "dormant_streak", 0),
                "born": getattr(e, "born_cycle", 0),
                "verdict": self.e.tally.verdicts.get(e.id),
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
        recent = self.e.spend.recent_shares()
        shares = (list(recent.values()) if recent is not None
                  else [n["flops_share"] for n in nets])
        concentration = sum(s * s for s in shares)
        spent = self.e.spent_base + total
        try:
            train_rec = self.e.budgets.store.get("budget", self.e.budget_id)
            budget_train = train_rec.get("spent", {}).get("flops", 0)
            meas_rec = self.e.budgets.store.get("budget", f.measure_bid)
            budget_measure = meas_rec.get("spent", {}).get("flops", 0)
        except Exception:
            budget_train, budget_measure = 0, 0
        metrics = {
            "avg_mse": (sum(mses) / len(mses)) if mses else None,
            "best_mse": min(mses) if mses else None,
            "active_edges": sum(1 for e in edges if e["state"] == "active"),
            "deliveries": sum(deliveries.values()),
            "promoted": promoted, "rejected": rejected,
            "spent": spent, "capacity": self.e.capacity,
            "budget_spent_train": budget_train,
            "budget_spent_measure": budget_measure,
            "compute_pct": 100.0 * spent / self.e.capacity,
            "diversity": diversity, "concentration": concentration,
            "diversity_basis": "variance of sigmoid input-mask gains; not functional competence diversity",
            "total_params": sum(n["params"] for n in nets),
            "measured_flops": f.measure_flops,
        }
        owners = (getattr(self.e, "router", None).owners.get(regime, [])
                  if getattr(self.e, "router", None) is not None else [])
        owner_errors = [n["mse"] for n in nets if n["id"] in owners
                        and n["mse"] is not None]
        metrics["best_owner_mse"] = min(owner_errors) if owner_errors else None
        burn = burn or dict.fromkeys(BURN_KEYS, 0)
        try:
            charged_train, train_caps = self.e.store.db.execute(
                "SELECT COALESCE(SUM(COALESCE(json_extract(body,'$.spent.flops'),0)),0),"
                " COALESCE(SUM(COALESCE(json_extract(body,'$.capacity.flops'),0)),0)"
                " FROM records WHERE kind='budget' AND id IS NOT ?",
                (f.measure_bid,)).fetchone()
        except Exception:
            charged_train, train_caps = budget_train, self.e.capacity
        resources = {
            "spend_truth": self.e.treasury.charged_vs_metered(),
            "income": self.e.income if self.e.sun_on else 0,
            "sun_on": self.e.sun_on,
            "reserve_cap": self.e.reserve_cap,
            "reserves": self.e.treasury.reserves(),
            "burn": burn,
            "lifetime_metered": dict(self.e.spend.life),
            "lifetime_charged_train": charged_train,
            "lifetime_capacity_issued": train_caps,
            "reservations": held_n,
            "audit": self.e.treasury.audit(),
            "store_records": self.e.monitor.store_counts(),
        }
        intent_block = self.e._intent_block(regime)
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
        window = ([s for s in self.e.history[-10:]] + [strip])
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
        health_block = _clean(self.health(nets, resources))
        return {
            "cycle": f.cycle, "regime": regime, "running": self.e.running,
            "frame": {"source": "committed-cycle" if committed else "initial-or-restored",
                      "cycle": f.cycle, "deltas_available": committed},
            "fault": self.e.fault, "fail_streak": self.e.fail_streak,
            "env": self.e.env_name, "discovery": disc,
            "nets": nets, "edges": edges, "metrics": metrics,
            "resources": resources, "freeze": freeze, "intent": intent_block,
            "stability": {
                "div_by_edge": dict(self.e.tally.div_tally),
                "div_by_regime": dict(self.e.tally.div_by_regime),
                "div_waste_flops": self.e.tally.div_waste,
                "quarantines": self.e.tally.gov_counts.get(
                    "operator-restore-quarantine", 0),
                "legacy_regime_counters_discarded": self.e.tally.legacy_regime_counters_discarded,
            },
            "events": events, "trained": trained, "strip": strip,
            "history": list(self.e.history),
            "science": _clean(self.e.measurement.science),
            "science_cycle": self.e.measurement.science_cycle,
            "health": health_block}

    def present(self, core):
        """Presentation over a cycle record: operator views, readouts and
        explanations. Read-only; nothing here feeds a decision."""
        f = self.e.forest
        regime, trained, nets = core["regime"], core["trained"], core["nets"]
        intent_block, health_block = core["intent"], core["health"]
        rt = (runtime_summary(self.e.runtime)
              if getattr(self.e, "runtime", None) is not None else None)
        rt_cells = (rt or {}).get("cells") or {}
        for n in nets:
            n["cell_runtime"] = rt_cells.get(n["id"])
        # Per-cell operational record (doc 72): purpose, objective,
        # current action and measured contribution, for every env.
        OPV.attach(nets, self.e.env_name, regime,
                   competence=(self.e.measurement.science or {}).get("competence"),
                   tactics=({r: self.e._scenario_intel(r)["tactic"]
                             for r in f.seasons.schedule()}
                            if self.e.env_name == "cyber" else None),
                   operator_intent=(intent_block or {}).get("objective"))
        tasks_block = _clean(self.e.task_learner.block()
                             if self.e.task_learner else None)
        tel_summary = _clean(self.e.monitor.telemetry.summary())
        intent_view = _clean(self.intent_view(
            regime, nets, intent_block, health_block, tasks_block))
        metrics, resources = core["metrics"], core["resources"]
        edges = core["edges"]
        out = {"net_status_basis": (
                    "stepped cycle: status from this cycle's training"
                    if trained else
                    "poll snapshot: no cycle was stepped for this "
                    "render, so per-net status (learning/starving) is "
                    "provisional — idle_cycles is factual, status is "
                    "carried from the last stepped cycle"),
                "cycle": core["cycle"], "regime": regime,
                "running": core["running"],
                "elapsed_s": round(
                    time.time() - getattr(self.e, "started_at", time.time()), 1),
                "speed": self.e.speed, "pinned": self.e.pinned,
                "fault": core["fault"], "fail_streak": core["fail_streak"],
                "arm": f.arm, "seed_start": self.e.seed_start,
                "env": self.e.env_name, "schedule": f.seasons.schedule(),
                "context_labels": {key: task['label'] for key, task in
                                   getattr(f.seasons, 'tasks', {}).items()},
                "config": {"env": self.e.env_name,
                           "integration_profile": self.e.integration_profile_record(),
                           "cyber_mode": self.e.cyber_mode,
                           "training_workers": f.training_workers,
                           "edge_mode": self.e.edge_mode,
                           "growth": self.e.growth,
                           "nets": self.e.nets_n, "hidden": self.e.hidden},
                "discovery": core["discovery"],
                "runtime": _clean(rt),
                "nets": nets, "edges": edges, "metrics": metrics,
                "resources": resources, "freeze": core["freeze"],
                "intent": intent_block,
                "intent_view": intent_view,
                "sun": {"on": self.e.sun_on, "income": self.e.income,
                        "cap": self.e.reserve_cap},
                "stability": core["stability"],
                "events": core["events"], "trained": trained,
                "strip": core["strip"],
                "history": core["history"],
                "science": core["science"],
                "science_cycle": core["science_cycle"],
                "science_defs": self.e.measurement.DEFS,
                "science_registry": hypothesis_registry(),
                "goal0_status": self.e.monitor.goal0_status,
                "goal0_summary": (
                    _clean({k: v for k, v in self.e.monitor.goal0_cache.items()
                            if k != "rows"})
                    if self.e.monitor.goal0_cache else None),
                "competence_history": list(self.e.measurement.competence_history),
                "lineage": _clean(list(self.e.division.lineage)
                                  if self.e.division else
                                  sorted(self.e._lineage_records(),
                                         key=lambda r: (r.get("born", 0),
                                                        str(r.get("child"))))[-40:]),
                "development": _clean(self.e._development_readout()),
                "concept_discovery": _clean(self.e._discovery_readout()),
                "development_mode": getattr(self.e, "development", "measured"),
                "creations": _clean(
                    {"proposals": list(self.e.creation.proposals[-12:]),
                     "creations": list(self.e.creation.creations)}
                    if self.e.creation else None),
                "population_cap": _clean(
                    self.e.pop_cap.block() if self.e.pop_cap else None),
                "devops": _clean(
                    {"catalogue": DEVOP_CATALOGUE,
                     "ops": list(self.e.devops.ops[-16:]),
                     "trial": ({"a": self.e.devops.trial["a"],
                                "b": self.e.devops.trial["b"],
                                "campaign": self.e.devops.trial["campaign"]}
                               if self.e.devops.trial else None),
                     "archived_pruned": [a["id"] for a in
                                         self.e.devops.archive],
                     "suspended": [r["id"] for r in
                                   self.e.devops.suspended],
                     "retired": list(self.e.devops.retired)}
                    if self.e.devops else None),
                "tasks": tasks_block,
                "framework": _clean(self.e.framework.block()),
                "capabilities": _clean(self.capabilities_view(
                    nets, rt, tasks_block)),
                "telemetry": tel_summary,
                "cyber": CY.soc_block({
                    "env": self.e.env_name, "regime": regime,
                    "scenario_intel": self.e._scenario_intel(regime),
                    "schedule": f.seasons.schedule(),
                    "procedural": hasattr(f.seasons, "regime_at"),
                    "metrics": metrics, "nets": nets, "edges": edges,
                    "resources": resources, "science": _clean(self.e.measurement.science),
                    "telemetry": tel_summary, "tasks": tasks_block}),
                "health": health_block,
                "routing": _clean(self.e.router.block(self.e.forest)
                                  if getattr(self.e, "router", None) is not None
                                  else None),
                "coverage": self.e.monitor.coverage(),
                "not_implemented": (
                    ["structural development: legacy demo DevOps/Division/"
                     "Creation arm is running (src ForestDevelopment is off)"]
                    if getattr(self.e, "develop", None) is None else []) + (
                    ["concept discovery (cognition.concepts / acquisition) "
                     "runs only in cyber runs"]
                    if getattr(self.e, "discovery", None) is None else []) + [
                    "research value calibration, full learning-artifact "
                    "versioning, and collective reliability routing remain open"]}
        out['controls'] = dict(environments=list(ENVIRONMENTS),edge_modes=list(EDGE_MODES),
                               development_modes=list(DEVELOPMENT_MODES))
        out['frame'] = dict(core.get('frame') or {})
        out['frame']['journal_seq'] = self.e.store.db.execute(
            'SELECT COALESCE(MAX(seq),0) FROM events').fetchone()[0]
        out['run'] = dict(id=self.e.runtime.budget_id,seed=self.e.seed_start,
                          profile=self.e.env_name)
        out['observatory'] = project(out,activities=self.e.framework.activities.snapshot(),
            pools=current_pools(self.e,resources.get('audit') or {}))
        return out

    def overview(self):
        return self.e.operator_snapshot()['observatory']

    def health(self, nets, resources=None, window=120):
        """What the run is telling us, from committed measurements only.

        Read-only diagnosis over the telemetry ring (last `window`
        cycles) and the latest science block: where compute goes, how
        long the budget lasts, which campaigns are (not) improving,
        whether cells differentiate, whether each edge earns its cost,
        and how much structure churns. Findings are ranked; each names
        its evidence and a suggested lever. Unknown stays unknown.
        """
        recs = self.e.monitor.telemetry.history(limit=window)
        f = self.e.forest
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
        income = self.e.income if self.e.sun_on else 0
        out["spend"] = {
            "per_cycle": per,
            "share": ({k: v / total for k, v in burn.items()}
                      if total else None),
            "income": income,
            "training_budget_per_cycle": per["cell_train"]
            + per["edge_total"],
            "comm_cap": f.comm_cap, "comm_share": self.e.comm_share,
            "comm_skipped": f.comm_skipped,
            "evidence_cap": getattr(f, "evidence_cap", None),
            "evidence_share": getattr(self.e, "evidence_share", None),
            "evidence_deferred": getattr(f, "evidence_deferred", 0),
            "science_every": self.e.measurement.science_every}
        res = self.e.treasury.reserves()
        deficit = out["spend"]["training_budget_per_cycle"] - income
        out["budget"] = {"reserves": res, "cap": self.e.reserve_cap,
                         "fraction": (res / self.e.reserve_cap
                                      if self.e.reserve_cap else None),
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
                                                 / cs if cs else None),
                           "fraction_basis": "cell-cycles"}
        rt = getattr(self.e, "router", None)
        if rt is not None and rt.enabled and rt.owner_cycles:
            # Routing mode (doc 90): a non-owner idling on another
            # campaign's cycle is by design, not starvation. Learning is
            # measured over the owners who were offered the cycle.
            out["activity"]["all_cells_fraction"] = out["activity"]["learning_fraction"]
            out["activity"]["learning_fraction"] = (rt.owner_trained
                                                    / rt.owner_cycles)
            out["activity"]["basis"] = "owners of the cycle's campaign"
            out["activity"]["fraction_basis"] = "owner opportunities"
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
        sc = self.e.measurement.science or {}
        diff = sc.get("differentiation") or {}
        out["organization"] = {
            "cells": len(f.nets),
            "diversity": recs[-1].get("diversity") if recs else None,
            "differentiation_mean_D": diff.get("mean_D"),
            "science_cycle": self.e.measurement.science_cycle}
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
        # Use the same observation window as the other health measurements.
        ek = {}
        for record in recs:
            for kind, count in (record.get('event_kinds') or {}).items():
                ek[kind] = ek.get(kind, 0) + count
        out["churn"] = {k: ek.get(k, 0) for k in (
            "cell-added", "cell-removed", "operator-devop-compete-start",
            "operator-devop-compete-kept-both", "operator-devop-prune",
            "structure-refused")}
        trial = self.e.devops.trial if self.e.devops is not None else None
        unavailable = ([p for p in (trial["a"], trial["b"]) if p not in f.by_id]
                       if trial else [])
        starved = [n["id"] for n in nets if (n.get("idle_cycles") or 0) >= 12]
        out["progress"] = {
            "state": ("blocked-development" if unavailable else
                      "unserved-learning-demand" if starved else "running"),
            "unavailable_trial_participants": unavailable,
            "starved_cells": starved,
            "trial_pending": trial is not None}
        out["findings"] = self.findings(out)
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
                "divergences": sum((self.e.tally.div_tally or {}).values()),
                "div_waste_flops": self.e.tally.div_waste,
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
        skips_sum = ek.get('slot-skipped-budget', 0)
        out['refusals'] = dict(window_slot_skips=skips_sum,
                               lifetime_slot_skips=sum(c.get('skips', 0) for c in nets),
                               units='refused slot admissions', cycles=out['cycles'],
                               observations=len(recs), provenance='committed cycle events')
        conc = recs[-1].get("concentration") if recs else None
        learning_fraction = out["activity"]["learning_fraction"]
        learning_status = ("crit" if "learning_frozen" in last_diag_codes else
                           "warn" if starving_n or (learning_fraction is not None
                                                    and learning_fraction < 0.5) else
                           "not_measured" if learning_fraction is None else "ok")
        learning_evidence = ("not measured" if learning_fraction is None else
                             "%.0f%% %s learning" % (
                                 learning_fraction * 100, out["activity"]["fraction_basis"]))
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
             "status": ("not_measured" if not recs else "warn" if skips_sum > 10 or out["churn"].get("structure-refused", 0) > 0 else "ok"),
             "evidence": "last %d observed cycles: slot skips %d · structure refused %d" % (len(recs), skips_sum, out["churn"].get("structure-refused", 0))},
            {"key": "excessive_churn", "label": "Excessive developmental churn",
             "status": "warn" if (out["churn"].get("cell-added", 0) >= 5 and out["churn"].get("operator-devop-compete-kept-both", 0) >= 5) else "ok",
             "evidence": "+%d / -%d cells · %d kept-both duels" % (out["churn"].get("cell-added", 0), out["churn"].get("cell-removed", 0), out["churn"].get("operator-devop-compete-kept-both", 0))},
            {"key": "redundant_compute", "label": "Functional redundancy",
             "status": "not_measured",
             "evidence": "input-mask variance does not establish functional redundancy; requires comparative removal evidence"},
            {"key": "unproductive_comm", "label": "Unproductive communication",
             "status": ("not_measured" if not out["communication"]["valued"]
                        else ("warn" if out["communication"]["no_value"] > 0 else "ok")),
             "evidence": "%d/%d edges delta<=0" % (out["communication"]["no_value"], out["communication"]["valued"]) if out["communication"]["valued"] else "no edges measured"},
            {"key": "learning_starvation", "label": "Learning starvation",
             "status": learning_status,
             "evidence": "%s · %d starving" % (learning_evidence, starving_n)},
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
                 (self.e.forest.cycle - self.e.measurement.science_cycle)
                 if self.e.measurement.science_cycle is not None else "–",
                 self.e.measurement.science_every,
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
        if getattr(self.e, "organ_reg", None) is not None:
            out["regulation"] = self.e.organ_reg.block(self.e)
        return out

    @staticmethod
    def findings(h):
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
                "only %.0f%% of %s trained" % (
                    lf * 100, h["activity"].get("fraction_basis", "cell-cycles")),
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
                "investigate training, observations, representation, interference and capacity before selecting an intervention")
        org = h["organization"]
        if org["diversity"] is not None and org["diversity"] < 1e-3:
            add("low", "Input masks are similar",
                "input-mask variance %.1e across %d cells" % (org["diversity"],
                                                    org["cells"]),
                "functional redundancy is unknown; compare outputs and removal outcomes before consolidation")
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
        with self.e.lock:
            f = self.e.forest
            net = f.by_id[net_id]
            samples = []
            network = None
            for x in self.e.cell_samples:
                graph = net.activation_graph(x, include_weights=network is None)
                if network is None:
                    network = graph
                values = {node["id"]: node["values"] for node in graph["nodes"]}
                samples.append({"x": list(x), "h": values["hidden-1"],
                                "y": values["output"][0], "activations": values})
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
            prev = self.e.prev_snaps.get(net_id)
            cur = net.snapshot()
            if prev:
                def _l2(a, b):
                    if isinstance(a, dict) or isinstance(b, dict):
                        a = a if isinstance(a, dict) else {}
                        b = b if isinstance(b, dict) else {}
                        return sum(_l2(a.get(k, 0), b.get(k, 0))**2 for k in sorted(a.keys() | b.keys()))**.5
                    if isinstance(a, list) or isinstance(b, list):
                        a = a if isinstance(a, list) else []
                        b = b if isinstance(b, list) else []
                        return sum(_l2(a[k] if k < len(a) else 0,
                                       b[k] if k < len(b) else 0)**2
                                   for k in range(max(len(a), len(b))))**.5
                    return abs((a or 0) - (b or 0))
                delta = {"w": _l2(cur["w1"], prev["w1"])
                         + _l2(cur["w2"], prev["w2"])
                         + _l2(cur["b1"], prev["b1"])
                         + abs(cur["b2"] - prev["b2"])
                         + _l2(cur.get("dense"), prev.get("dense"))
                         + _l2(cur.get("blocks"), prev.get("blocks")),
                         "mask_l1": sum(abs(a - b) for a, b in
                                        zip(cur["mask"], prev["mask"])),
                         "flops": cur["flops"] - prev["flops"],
                         "experience": (cur["experience"]
                                        - prev["experience"])}
            mse_series = [h["mse"].get(net_id)
                          for h in self.e.history[-HISTORY_CAP:]]
            return {"id": net.id, "params": net.n_params(),
                    "cycle": f.cycle,
                    "flops": net.flops, "experience": net.experience,
                    "gains": net.gains(), "mask": list(net.mask),
                    "w1": [list(r) for r in net.w1], "b1": list(net.b1),
                    "w2": list(net.w2), "b2": net.b2,
                    "mse": _finite_or_none(f.probe[net.id]),
                    "rho": _finite_or_none(f.rho[net.id]),
                    "samples": samples, "network": network,
                    "architecture": net.architecture(),
                    "in_messages": in_messages, "param_delta": delta,
                    "status": self.e.net_status.get(net_id, "unknown"),
                    "skips": self.e.tally.skip_tally.get(net_id, 0),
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
                        for h in self.e.history[-60:]
                    ],
                    "cell_runtime": (
                        runtime_summary(self.e.runtime).get("cells", {}).get(net_id)
                        if getattr(self.e, "runtime", None) is not None else None),
                    "unavailable": [
                        "held-probe & inference ground-truth labels",
                        "other cells' internal weights & activations",
                        "outputs from non-linked cells",
                        "QUAL-sealed evaluation seeds",
                    ]}

    def intent_view(self, regime, nets, intent_block, health_block,
                     tasks_block):
        """Unified motivational & actionable view across all environments."""
        ops = [n.get("operational") for n in nets if n.get("operational")]
        purpose = (ops[0]["purpose"] if ops
                   else ("protect the simulated estate"
                         if self.e.env_name == "cyber"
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
        if getattr(self.e, "creation", None) is not None:
            for p in reversed(self.e.creation.proposals[-6:]):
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
        if getattr(self.e, "devops", None) is not None:
            if self.e.devops.trial:
                t = self.e.devops.trial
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
            for op in reversed(self.e.devops.ops[-6:]):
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
                             if self.e.env_name == "cyber"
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
        framework = getattr(self.e, 'framework', None)
        objective_graph = (framework.activities.objective_graph() if framework is not None
                           else dict(nodes=[], relations=[], revisions=[]))
        if objective_graph['nodes']:
            hierarchy = [hierarchy[0]] + [
                dict(level=g['category'], title=g['desired'], status=g['state'],
                     source=g['originator'], objective_id=g['id'], revision=g['revision'])
                for g in objective_graph['nodes']]
        recruitment = {
            "cells_active": len(nets),
            "cells_dormant": len(self.e.devops.suspended) if self.e.devops else 0,
            "cells_retired": len(self.e.devops.retired) if self.e.devops else 0,
            "connectors": (
                [self.e.task_connector.name + " (" + self.e.task_connector.kind + ")"]
                if getattr(self.e, "task_connector", None) else []),
            "workflows": (list(DEVOP_CATALOGUE.keys())
                          if self.e.devops else []),
            "models": ["TinyNet 4-h-1 (%d cells)" % len(nets)],
            "budget_id": self.e.budget_id,
        }
        return {
            "purpose": purpose,
            "self_selected_count": self_intent_count,
            "cell_count": len(ops),
            "hierarchy": hierarchy,
            "objective_graph": objective_graph,
            "proposals": proposals[:24],
            "recruitment": recruitment,
        }

    def capabilities_view(self, nets, rt, tasks_block):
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
        framework = self.e.framework.block()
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
        with self.e.lock:
            recs = self.e.monitor.telemetry.history(limit=HISTORY_CAP)
            rec = next((r for r in recs if r.get("cycle") == cycle_num), None)
            strip = next((h for h in self.e.history if h.get("cycle") == cycle_num), None)
            comp = next((c for c in self.e.measurement.competence_history
                         if c.get("cycle") == cycle_num), None)
            try:
                rows = self.e.store.db.execute(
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
