"""Read-only views of engine state: science panel, journal tail, the per-cycle snapshot broadcast to the browser, and per-cell detail.

Mixin of observatory_server.Engine (split from the 2.2k-line
monolith; behaviour unchanged). Uses engine state through self.
"""
from ._shared import *  # noqa: F401,F403
from ._shared import (_clean, _finite_or_none, _guard_seed,  # noqa: F401
                      _int, _num)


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
        # Per-cell operational record (doc 72): purpose, objective,
        # current action and measured contribution, for every env.
        OPV.attach(nets, self.env_name, regime,
                   competence=(self.science or {}).get("competence"),
                   tactics=({r: v["tactic"] for r, v in CY.INTEL.items()}
                            if self.env_name == "cyber" else None),
                   operator_intent=(intent_block or {}).get("objective"))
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
                "health": _clean(self._health(nets)),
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

    def _health(self, nets, window=120):
        """What the run is telling us, from committed measurements only.

        Read-only diagnosis over the telemetry ring (last `window`
        cycles) and the latest science block: where compute goes, how
        long the budget lasts, which campaigns are (not) improving,
        whether cells differentiate, whether each edge earns its cost,
        and how much structure churns. Findings are ranked; each names
        its evidence and a suggested lever. Unknown stays unknown.
        """
        recs = self.telemetry.history(limit=window)
        f = self.forest
        out = {"window": len(recs),
               "cycles": ([recs[0]["cycle"], recs[-1]["cycle"]]
                          if recs else None)}
        burn = {k: 0 for k in ("cell_train", "edge_total", "measured")}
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
            "science_every": self.science_every}
        res = self._reserves()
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
        half = len(recs) // 2
        reg = {}
        for i, r in enumerate(recs):
            if r.get("avg_mse") is None:
                continue
            k = "early" if i < half else "late"
            reg.setdefault(r["regime"], {}).setdefault(k, []).append(
                r["avg_mse"])
        learning = []
        for g, d in sorted(reg.items()):
            e = sum(d["early"]) / len(d["early"]) if d.get("early") else None
            lt = sum(d["late"]) / len(d["late"]) if d.get("late") else None
            ch = (lt - e) / e if (e and lt is not None) else None
            learning.append({"regime": g, "early": e, "late": lt,
                             "change": ch})
        out["learning"] = learning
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
        ek = (self.telemetry.summary() or {}).get("event_kind_totals") or {}
        out["churn"] = {k: ek.get(k, 0) for k in (
            "cell-added", "cell-removed", "operator-devop-compete-start",
            "operator-devop-compete-kept-both", "operator-devop-prune",
            "structure-refused")}
        out["findings"] = self._findings(out)
        return out

    @staticmethod
    def _findings(h):
        F = []

        def add(sev, title, evidence, lever):
            F.append({"severity": sev, "title": title,
                      "evidence": evidence, "lever": lever})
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
                    "mse_series": mse_series}

    # ---------------- pub/sub ----------------
