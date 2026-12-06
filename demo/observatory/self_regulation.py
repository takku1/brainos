"""Organism self-regulation & internal recognition loop (observatory).

Answers HEALTH's central question: does BrainOS itself recognize
inefficiency, investigate its causes, select a bounded response, and
improve the condition — as distinct from an external dashboard merely
flagging problems?

Built on ``brainos.cognition.regulation`` (doc 77) and governed
operations. Never fabricates recognition or outcomes: every condition
records separately whether telemetry detected it externally and whether
the organism's own internal regulator recognized and acted on it.
"""
from brainos.cognition.regulation import (
    Regulator,
    diagnose as diagnose_disagreement,
    propose as propose_disagreement,
)
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed
from brainos.cognition.control import CycleGate


def _act_bin(v):
    """Discretize scalar prediction into coarse risk/output band."""
    if v is None or v != v:
        return "invalid"
    if v < 0.25:
        return "low"
    if v < 0.75:
        return "mid"
    return "high"


def _format_outcome(out_info):
    """Format a measured regulation outcome without crashing on cleared/None bounds."""
    if not out_info:
        return "not measured"
    before, after = out_info.get("before"), out_info.get("after")
    suffix = " [regime shifted]" if out_info.get("regime_changed") else ""
    if out_info.get('units'):
        suffix += ' [%s; lower is better]' % out_info['units']
    suffix += ' [observational; causal benefit unqualified]'
    if before is None or after is None:
        b_txt = "%.3f" % before if before is not None else "–"
        a_txt = "%.3f" % after if after is not None else "unmeasured"
        return "%s (%s -> %s)%s" % (out_info.get("status", "unknown"), b_txt, a_txt, suffix)
    return "%s (%.3f -> %.3f)%s" % (out_info["status"], before, after, suffix)


class OrganismRegulator:
    """Internal homeostatic & developmental regulator for the live organism."""

    def __init__(self, auto_regulate=True):
        self.auto_regulate = auto_regulate
        self.regulator = Regulator(persist=3, trial_budget_frac=0.1)
        self.organism_comm_share = None   # internal throttle <= operator cap
        self.defer_growth = False         # active when reserve-depletion persists
        self.streaks = {}                 # condition_id -> consecutive cycles
        self.history = []                 # recent regulation decisions (bounded)
        self.pending = {}                 # condition_id -> {cycle, before, op, regime}
        self.outcomes = {}                # condition_id -> latest outcome dict
        self.last_diag = None             # latest doc-77 disagreement diagnosis
        self.last_conditions = []         # latest reconciled conditions list
        self.cycle_gate = CycleGate()

    def snapshot_state(self):
        return {
            "auto_regulate": self.auto_regulate,
            "organism_comm_share": self.organism_comm_share,
            "defer_growth": self.defer_growth,
            "streaks": dict(self.streaks),
            "pending": dict(self.pending),
            "outcomes": dict(self.outcomes),
            "history": list(self.history[-30:]),
            "last_diag": self.last_diag,
            "last_conditions": self.last_conditions,
            "control_cycle": self.cycle_gate.last_cycle,
            "regulator": self.regulator.state(),
        }

    def restore_state(self, data):
        if not data:
            return
        self.auto_regulate = bool(data.get("auto_regulate", True))
        self.organism_comm_share = data.get("organism_comm_share")
        self.defer_growth = bool(data.get("defer_growth", False))
        self.streaks = dict(data.get("streaks") or {})
        self.pending = dict(data.get("pending") or {})
        self.outcomes = dict(data.get("outcomes") or {})
        self.history = list(data.get("history") or [])
        self.last_conditions = list(data.get("last_conditions") or [])
        self.cycle_gate = CycleGate(data.get("control_cycle"))
        if "control_cycle" not in data:
            # Legacy counters counted render calls, not certified cycles.
            self.streaks = {}
        self.last_diag = data.get("last_diag")
        if "regulator" in data:
            self.regulator.restore(data["regulator"])

    def effective_comm_share(self, operator_share):
        if operator_share is None:
            return None
        if self.auto_regulate and self.organism_comm_share is not None:
            return min(operator_share, self.organism_comm_share)
        return operator_share

    def _record_event(self, engine, condition, action, detail):
        rec = {"cycle": engine.forest.cycle, "condition": condition,
               "action": action, "detail": detail}
        self.history.append(rec)
        del self.history[:-60]
        try:
            with engine.store.transaction():
                engine.store.event(
                    "organism-regulation", cycle=engine.forest.cycle,
                    condition=condition, action=action,
                    detail=str(detail)[:160])
        except Exception:
            pass

    def _eval_pending(self, cycle, metrics_now, regime_now=None):
        for cid in list(self.pending):
            p = self.pending[cid]
            if cycle - p["cycle"] < 5:
                continue
            before = p["before"]
            after = metrics_now.get(cid)
            if before is None:
                status = "not measured"
            elif after is None:
                status = "not observed; recovery unverified"
            elif after < before - 1e-6:
                status = "improved"
            elif after > before + 1e-6:
                status = "worsened"
            else:
                status = "unchanged"
            reg_before = p.get("regime")
            self.outcomes[cid] = {
                "status": status, "before": before, "after": after,
                "action": p["op"], "evaluated_cycle": cycle,
                "units": ('fraction of reserve cap depleted' if cid == 'reserve-depletion' else None),
                "causal_value": None,
                "regime_changed": bool(
                    reg_before and regime_now and reg_before != regime_now),
            }
            del self.pending[cid]

    def step(self, engine, health, probe=None):
        """Run one internal recognition + response cycle.

        Uses only measurements committed by the engine's own loop and
        held validation probe. Returns the regulation block for HEALTH.
        """
        f = engine.forest
        cycle = f.cycle
        if not self.cycle_gate.claim(cycle):
            return self.block(engine)
        sp = health.get("spend") or {}
        sh = sp.get("share") or {}
        b = health.get("budget") or {}
        act = health.get("activity") or {}
        comm = health.get("communication") or {}
        org = health.get("organization") or {}

        # 1. Disagreement diagnosis via core brainos.cognition.regulation
        if probe and len(f.nets) >= 2:
            sub = probe[:min(24, len(probe))]
            preds = {n.id: [n.predict(x) for x, _ in sub] for n in f.nets}
            outcomes = [t for _, t in sub]
            diag = diagnose_disagreement(preds, outcomes, _act_bin)
            self.regulator.observe("population", diag)
            reserves = b.get("reserves") or 0
            estimates = {
                "abstain": {"benefit": 0.0, "uncertainty": 0.0,
                            "cost_now": 0.0, "cost_future": 0.0,
                            "estimator": "homeostasis"},
                "seek-information": {"benefit": None, "uncertainty": None,
                                     "cost_now": 200.0, "cost_future": 0.0,
                                     "estimator": "probe-cost"},
                "reweight": {"benefit": 0.05, "uncertainty": 0.02,
                             "cost_now": 50.0, "cost_future": 0.0,
                             "estimator": "thompson-rho"},
                "specialize": {"benefit": 0.08, "uncertainty": 0.04,
                               "cost_now": 300.0, "cost_future": 100.0,
                               "estimator": "regime-spread"},
                "spawn-experimental": {"benefit": 0.12, "uncertainty": 0.08,
                                       "cost_now": 1000.0,
                                       "cost_future": 500.0,
                                       "estimator": "creation-ctrl"},
                "alternative-approach": {"benefit": 0.10, "uncertainty": 0.08,
                                         "cost_now": 800.0,
                                         "cost_future": 400.0,
                                         "estimator": "devop-ctrl"},
            }
            cands = propose_disagreement(
                diag, "reduce probe error", estimates)
            chosen, reason = self.regulator.select(
                "population", cands, max(0.0, float(reserves)))
            self.last_diag = {
                "diagnosis": diag["diagnosis"],
                "reason": diag["evidence"].get("reason"),
                "action_agreement": diag["evidence"].get("action_agreement"),
                "best_cell": diag["evidence"].get("best"),
                "streak": self.regulator.streak.get("population", 0),
                "candidates": [{
                    "operation": c["operation"],
                    "cost_now": c["cost_now"],
                    "benefit": c["benefit"],
                    "uncertainty": c["uncertainty"],
                } for c in cands],
                "selected": chosen["operation"] if chosen else None,
                "selection_reason": reason,
                "executed": False,
            }
            if self.auto_regulate and chosen and chosen['operation'] == 'seek-information':
                services = getattr(engine, 'framework', None)
                if services is not None:
                    try:
                        ticket = services.request(getattr(engine, '_current_regime', None)
                            or engine._regime(), probe, requester='regulator')
                        self.last_diag.update(executed=ticket['status'] in ('queued', 'coalesced', 'answered'),
                                              research_ticket=ticket)
                    except Refused as exc:
                        self.last_diag['actuator_refused'] = str(exc)

        # 2. Internal recognition of systemic health conditions
        tr = sh.get("cell_train") or 0.0
        ed = sh.get("edge_total") or 0.0
        res_frac = b.get("fraction")
        lf = act.get("learning_fraction")
        no_val = comm.get("no_value") or 0
        div = org.get("diversity")
        starving = [n.id for n in f.nets
                    if (cycle - 1 - f.last_trained.get(n.id, 0)) >= 12]
        stuck = [g for g in (health.get("learning") or [])
                 if g.get("late") is not None and g["late"] > 0.2
                 and (g.get("change") is None or g["change"] > -0.05)]
        div_events = sum((engine.tally.div_tally or {}).values())

        detected = {}
        if tr and ed > 2.0 * tr:
            detected["comm-crowding"] = {
                "severity": "high",
                "evidence": "edge share %.0f%% vs train %.0f%%" % (
                    ed * 100, tr * 100),
                "metric": ed / max(1e-9, tr + ed),
                "proposals": [
                    {"op": "throttle-comm-share", "cost": 0,
                     "benefit": "recover training budget share",
                     "uncertainty": "low"},
                    {"op": "retire-unhelpful-edge", "cost": 0,
                     "benefit": "stop unpaid/useless traffic",
                     "uncertainty": "low"},
                ],
            }
        if res_frac is not None and res_frac < 0.08:
            detected["reserve-depletion"] = {
                "severity": "high",
                "evidence": "reserves at %.1f%% of cap" % (res_frac * 100),
                "metric": 1.0 - res_frac,
                "proposals": [
                    {"op": "throttle-comm-share", "cost": 0,
                     "benefit": "reduce per-cycle burn",
                     "uncertainty": "low"},
                    {"op": "defer-growth", "cost": 0,
                     "benefit": "avoid structural spend",
                     "uncertainty": "low"},
                ],
            }
        if lf is not None and lf < 0.5:
            detected["learning-starvation"] = {
                "severity": "high" if res_frac is not None and res_frac < 0.05 else "medium",
                "evidence": "learning %.0f%% of %s" % (lf * 100, act.get('fraction_basis', 'cell-cycles')),
                "metric": 1.0 - lf,
                "proposals": [
                    {"op": "throttle-comm-share", "cost": 0,
                     "benefit": "free training budget",
                     "uncertainty": "medium"},
                ],
            }
        if no_val > 0:
            detected["unproductive-edges"] = {
                "severity": "medium",
                "evidence": "%d/%d active edges have removal delta <= 0" % (
                    no_val, comm.get("valued") or 0),
                "metric": float(no_val),
                "proposals": [
                    {"op": "retire-worst-edge", "cost": 0,
                     "benefit": "eliminate %.1fM flops waste" % (
                         (comm.get("no_value_flops") or 0) / 1e6),
                     "uncertainty": "low"},
                ],
            }
        if starving:
            detected["cell-starvation"] = {
                "severity": "medium",
                "evidence": "%d cell(s) idle >=12c: %s" % (
                    len(starving), ", ".join(starving[:4])),
                "metric": float(len(starving)),
                "proposals": [
                    {"op": "fair-admission", "cost": None,
                     "benefit": "bounded exploration via routed admission",
                     "uncertainty": "opportunity scheduled; outcome unmeasured"},
                ],
            }
        if div is not None and div < 1e-3 and len(f.nets) > 1:
            detected["mask-similarity"] = {
                "severity": "low",
                "evidence": "input-mask variance %.1e across %d cells; functional redundancy unknown" % (
                    div, len(f.nets)),
                "metric": 1.0 / max(1e-9, div * 1000.0),
                "proposals": [
                    {"op": "evaluate-functional-redundancy", "cost": None,
                     "benefit": "establish whether overlapping computation has avoidable cost",
                     "uncertainty": "unmeasured"},
                ],
            }
        if stuck:
            detected["campaign-stagnation"] = {
                "severity": "medium",
                "evidence": ", ".join("%s=%.3f" % (g["regime"], g["late"])
                                      for g in stuck),
                "metric": max(g["late"] for g in stuck),
                "proposals": [
                    {"op": "create-or-specialize", "cost": 1000,
                     "benefit": "targeted campaign competence",
                     "uncertainty": "medium"},
                ],
            }
        if div_events > 0:
            detected["edge-divergence"] = {
                "severity": "low",
                "evidence": "%d divergence(s), %d flops rolled back" % (
                    div_events, engine.tally.div_waste or 0),
                "metric": float(div_events),
                "proposals": [
                    {"op": "rollback-protect", "cost": 0,
                     "benefit": "candidate rejected before deploy",
                     "uncertainty": "low"},
                ],
            }

        # Update persistence streaks and evaluate pending outcomes
        for k in list(self.streaks):
            if k not in detected:
                self.streaks[k] = 0
        for k in detected:
            self.streaks[k] = self.streaks.get(k, 0) + 1
        regime_now = getattr(engine, "_current_regime", None)
        self._eval_pending(
            cycle, {k: v["metric"] for k, v in detected.items()},
            regime_now=regime_now)

        # 3. Execute bounded internal regulatory responses when persistent
        selected_map = {}
        self.defer_growth = bool(
            self.auto_regulate and self.streaks.get("reserve-depletion", 0) >= 2)
        if self.auto_regulate:
            # 3a. Internal communication throttle under crowding or depletion
            need_throttle = (
                self.streaks.get("comm-crowding", 0) >= 3
                or self.streaks.get("reserve-depletion", 0) >= 2
            )
            if need_throttle:
                cid = ("comm-crowding"
                       if "comm-crowding" in detected
                       else "reserve-depletion")
                if engine.comm_share is None:
                    selected_map[cid] = (
                        "deferred: operator pinned comm_share=unlimited")
                else:
                    cur = (self.organism_comm_share
                           if self.organism_comm_share is not None
                           else engine.comm_share)
                    nxt = round(max(0.15, cur - 0.05), 2)
                    if nxt < cur:
                        self.organism_comm_share = nxt
                        f.comm_cap = int(nxt * max(0, engine.income))
                        act_str = "throttled internal comm_share %.2f -> %.2f" % (
                            cur, nxt)
                        selected_map[cid] = act_str
                        self.pending[cid] = {
                            "cycle": cycle,
                            "before": detected[cid]["metric"],
                            "op": act_str,
                            "regime": regime_now}
                        self._record_event(engine, cid, "throttle-comm",
                                           act_str)
                    else:
                        selected_map[cid] = (
                            "holding internal comm_share at floor %.2f" % cur)
                if self.defer_growth and "reserve-depletion" in detected \
                        and "reserve-depletion" not in selected_map:
                    selected_map["reserve-depletion"] = (
                        "defer-growth active (new cell spawns held)")
            elif self.organism_comm_share is not None \
                    and not detected.get("comm-crowding") \
                    and (res_frac is None or res_frac > 0.4):
                # Recover gradually when crowding and reserve stress clear
                cur = self.organism_comm_share
                nxt = round(min(engine.comm_share or 1.0, cur + 0.05), 2)
                if nxt > cur:
                    self.organism_comm_share = (
                        None if engine.comm_share is not None
                        and nxt >= engine.comm_share else nxt)
                    self._record_event(
                        engine, "recovery", "relax-comm",
                        "relaxed internal comm_share %.2f -> %.2f" % (cur, nxt))

            # 3b. Retire persistently zero/negative-value edges in dynamic mode
            # through the governed lifecycle boundary.
            if self.streaks.get("unproductive-edges", 0) >= 3 \
                    and getattr(f, "edge_mode", None) == "dynamic":
                worst = [e for e in (comm.get("edges") or [])
                         if e.get("delta") is not None and e["delta"] <= 0]
                if worst:
                    worst.sort(key=lambda e: (e["delta"], -(e["flops"] or 0)))
                    target_eid = worst[0]["id"]
                    edge = f.edges.get(target_eid)
                    if edge is not None and edge.state == "active":
                        def _retire():
                            edge.state = "retired"
                            f._retired.add(edge.id)

                        try:
                            governed(
                                engine.store, engine.budgets, engine.auth,
                                "operator", engine.budget_id,
                                kind="lifecycle", target=edge.id,
                                operation="retire-edge", cap=0,
                                do=_retire,
                                journal=("edge-retired", {
                                    "cycle": cycle, "edge": edge.id,
                                    "source": "organism-regulator",
                                    "delta": worst[0]["delta"]}))
                            act_str = "retired zero-value edge %s (delta=%.4f)" % (
                                edge.id, worst[0]["delta"])
                            selected_map["unproductive-edges"] = act_str
                            self.pending["unproductive-edges"] = {
                                "cycle": cycle,
                                "before": detected["unproductive-edges"]["metric"],
                                "op": act_str,
                                "regime": regime_now}
                            self._record_event(engine, "unproductive-edges",
                                               "retire-edge", act_str)
                        except Refused as exc:
                            selected_map["unproductive-edges"] = (
                                "retire-edge refused (%s)" % exc)

        # 4. Reconcile external findings vs internal recognition
        ext_to_cond = {
            "Communication is crowding out learning": "comm-crowding",
            "Budget exhausted": "reserve-depletion",
            "Cells are mostly not learning": "learning-starvation",
            "Campaigns not improving": "campaign-stagnation",
            "Cells lack learning opportunities": "cell-starvation",
            "Input masks are similar": "mask-similarity",
            "Edges with no measured value": "unproductive-edges",
            "Structural churn without resolution": "structural-churn",
            "Measurement is a large share of compute": "measurement-overhead",
        }
        reconciled = []
        seen_cids = set()
        for fnd in health.get("findings") or []:
            cid = ext_to_cond.get(fnd["title"], fnd["title"])
            seen_cids.add(cid)
            intern = detected.get(cid)
            recognized = intern is not None
            sel = selected_map.get(cid)
            if not sel:
                if not recognized:
                    sel = "not recognized internally (external finding only)"
                elif not self.auto_regulate:
                    sel = "auto-regulate disabled (proposal held)"
                elif self.streaks.get(cid, 0) < 3:
                    sel = "monitoring persistence (%d/3 cycles)" % self.streaks.get(cid, 0)
                else:
                    sel = "no autonomous actuator for this class (lever: %s)" % fnd["lever"]
            out_info = self.outcomes.get(cid)
            if cid in self.pending:
                out_status = "evaluating (since c%d)" % self.pending[cid]["cycle"]
            else:
                out_status = _format_outcome(out_info)
            reconciled.append({
                "id": cid,
                "title": fnd["title"],
                "severity": fnd["severity"],
                "external_detected": True,
                "organism_recognized": recognized,
                "evidence": (intern or {}).get("evidence") or fnd["evidence"],
                "duration": self.streaks.get(cid, 1 if recognized else 0),
                "proposed": (intern or {}).get("proposals") or [
                    {"op": "external-lever", "cost": None,
                     "benefit": fnd["lever"], "uncertainty": "unknown"}],
                "selected": sel,
                "outcome": out_status,
                "lever": fnd["lever"],
            })
        for cid, intern in detected.items():
            if cid in seen_cids:
                continue
            sel = selected_map.get(cid) or (
                "monitoring (%d/3)" % self.streaks.get(cid, 0)
                if self.streaks.get(cid, 0) < 3
                else ("awaiting routed admission; no outcome measured"
                      if cid == "cell-starvation"
                      else "observing; no actuator executed"))
            out_info = self.outcomes.get(cid)
            out_status = (
                "evaluating (since c%d)" % self.pending[cid]["cycle"]
                if cid in self.pending else _format_outcome(out_info))
            reconciled.append({
                "id": cid,
                "title": cid.replace("-", " ").title(),
                "severity": intern["severity"],
                "external_detected": False,
                "organism_recognized": True,
                "evidence": intern["evidence"],
                "duration": self.streaks.get(cid, 1),
                "proposed": intern["proposals"],
                "selected": sel,
                "outcome": out_status,
                "lever": intern["proposals"][0]["benefit"] if intern["proposals"] else "–",
            })
        # Health supplies evidence to the existing developmental owner. It
        # does not select a structural response or claim a corrective outcome.
        dev = getattr(engine, 'develop', None)
        if dev is not None and dev.loop.integrated:
            if self.auto_regulate and cycle % max(1, engine.dev_every) == 0:
                owners = getattr(getattr(engine, 'router', None), 'owners', {})
                observations = []
                for condition, targets in (
                        ('cell-starvation', [(c, k) for k, cells in owners.items()
                                             for c in cells if c in starving]),
                        ('campaign-stagnation', [(c, g['regime']) for g in stuck
                                                 for c in owners.get(g['regime'], [])])):
                    for target, context in targets:
                        if target not in f.by_id:
                            continue
                        observations.append((condition, target, context))
                for condition, target, context in sorted(set(observations)):
                    dev.note_need(target, context, cycle, source='health:' + condition,
                                  evidence=dict(condition=condition,
                                                metric=detected[condition]['metric'],
                                                units='idle cells' if condition == 'cell-starvation' else 'diagnostic MSE',
                                                cycles=health.get('cycles'),
                                                provenance='committed health observation',
                                                causal_status='unresolved'))
            for row in reconciled:
                records = [r for r in dev.needs if r['source'] == 'health:' + row['id']]
                row['developmental_needs'] = [dict(id=r['id'], target=r['target'],
                                                   context=r['context'], status=r['status'],
                                                   reason=r['reason'],
                                                   measured_needs=r.get('measured_needs', []))
                                              for r in records]
        self.last_conditions = reconciled
        return self.block(engine)

    def block(self, engine):
        """Observe committed regulation state; never advance its clock."""
        return {
            "auto_regulate": self.auto_regulate,
            "organism_comm_share": self.organism_comm_share,
            "effective_comm_share": self.effective_comm_share(
                engine.comm_share),
            "defer_growth": self.defer_growth,
            "disagreement": self.last_diag,
            "conditions": list(self.last_conditions),
            "recent_actions": list(self.history[-12:]),
        }
