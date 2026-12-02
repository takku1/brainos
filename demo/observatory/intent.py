"""The live intent loop: demand ticks, governed allocation, the unexecuted monolithic reference, and intent spend accounting.

Mixin of observatory_server.Engine (split from the 2.2k-line
monolith; behaviour unchanged). Uses engine state through self.
"""
from ._shared import *  # noqa: F401,F403
from ._shared import (_clean, _finite_or_none, _guard_seed,  # noqa: F401
                      _int, _num)
from .runtime_bridge import tick_runtime


class IntentMixin:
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
        from brainos.kernel.authority import Scope
        from brainos.kernel.contracts import Refused
        with self.lock:
            t0 = time.perf_counter()
            f = self.forest
            prev_probe = dict(f.probe)
            I = self.intent
            sched = f.seasons.schedule()
            regime = self.pinned or sched[I["block"] % len(sched)]
            self._current_regime = regime
            self._sunlight()
            sends_before = {e.id: e.sends for e in f.edges.values()}
            nflops_before = {n.id: n.flops for n in f.nets}
            eflops_before = {e.id: e.flops for e in f.edges.values()}
            meas_before = f.measure_flops
            self.framework.serve_pending()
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
            self._rt_clock += 1.0
            tick_runtime(self.runtime, f, regime, statuses=self.net_status,
                         lift=self.lift, prev_probe=prev_probe)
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
            self.framework.advance(regime, burn)
            self.manifest["cycles"].append(
                {"cycle": f.cycle, "tick": I["ticks"], "regime": regime,
                 "seed": self.seed_start + I["block"]})
            self._last_events = self._tail_events()
            snap = self._snapshot(regime, trained, deliveries, burn, committed=True)
            self.net_status = {n["id"]: n["status"] for n in snap["nets"]}
            self._regulate_snapshot(snap)
            self._record_telemetry(snap)
            for n in f.nets:
                self.prev_snaps[n.id] = n.snapshot()
            self.fail_streak = 0
            self.fault = None
            self.history.append(snap["strip"])
            del self.history[:-HISTORY_CAP]
            self.step_ms_recent.append((time.perf_counter() - t0) * 1000.0)
            del self.step_ms_recent[:-60]
            self._broadcast({"type": "snapshot", "snapshot": snap})
            return snap

    # ---------------- scientific instruments ----------------
    # Every number traces to engine state on the current validation
    # probe: labels are used for SCORING only, never for selection.
    # deploy_choice() takes no targets (structural label-blindness).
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
