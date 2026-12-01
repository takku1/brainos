"""Developmental operations applied to the live population: governed structural changes (prune/merge/suspend/reactivate), consolidation trials, created-child training and governed task execution.

Mixin of observatory_server.Engine (split from the 2.2k-line
monolith; behaviour unchanged). Uses engine state through self.
"""
from ._shared import *  # noqa: F401,F403
from ._shared import (_clean, _finite_or_none, _guard_seed,  # noqa: F401
                      _int, _num)
from .runtime_bridge import (dorm_cell, retire_cell, sync_runtime,
                             wake_cell)


class DevopsMixin:
    def _structure_governor(self, operation, net_id, cost):
        """Gate A governance for structural mutations: operation-
        bound lifecycle permit, budget hold -> charge, journaled by
        Forest.add/remove_net (cell-added/cell-removed). Refused
        propagates and the mutation never happens."""
        from brainos.kernel.governance import governed
        governed(self.store, self.budgets, self.auth, "operator",
                 self.budget_id, kind="lifecycle", target=net_id,
                 operation=operation, cap=int(cost or 0),
                 do=lambda: None)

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
        from brainos.kernel.contracts import Refused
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
        mem = getattr(self, "devmem", None)
        if mem is not None:
            # latent trace (doc 91): what it served, how well, and why
            # it left; restorable by a later creation for that campaign
            served = sorted({best_campaign} if best_campaign else set())
            rt = getattr(self, "router", None)
            if rt is not None:
                served = sorted(set(served) | {r for r, o in rt.owners.items()
                                               if net_id in o})
            mem.archive_unit(net_id, rec["snap"], served, f.cycle,
                             reason=dest, profile=per)
        if dest == "suspend":
            self.devops.suspended.append(rec)
            if getattr(self, "runtime", None) is not None:
                sync_runtime(self.runtime, f, statuses=self.net_status)
                try:
                    dorm_cell(self.runtime, net_id)
                except Refused:
                    pass
        else:
            self.devops.archive.append(rec)
            self.devops.last_pruned_campaign = best_campaign
        # remove_net maintains every registry (population, routing,
        # discovery, edges) and journals cell-removed.
        f.remove_net(net_id)
        if getattr(self, "runtime", None) is not None:
            sync_runtime(self.runtime, f, statuses=self.net_status)
        if getattr(self, "division", None) is not None:
            self.division.note_id(net_id)   # ids are never reused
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
        from brainos.ecology.nets import TinyNet
        from brainos.kernel.contracts import Refused
        child = TinyNet(net_id, 4, self.hidden, 7000 + f.cycle)
        try:
            self.division.register_child(f, child, None, f.cycle,
                                         "reactivated", {})
        except Refused as exc:
            with self.store.transaction():
                self.store.event("structure-refused", cycle=f.cycle,
                                 operation="add-cell", cell=net_id,
                                 reason=str(exc))
            return False
        child.restore(rec["snap"])
        self.devops.suspended.remove(rec)
        if getattr(self, "runtime", None) is not None:
            wake_cell(self.runtime, child, f)
            sync_runtime(self.runtime, f, statuses=self.net_status)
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
        from brainos.ecology.nets import TinyNet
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
                from brainos.ecology.edges import EdgeAdapter
                from brainos.ecology.topology import edge_seed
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
                if getattr(self, "runtime", None) is not None:
                    retire_cell(self.runtime, op["node"])
        elif kind in ("teach", "specialize"):
            self._train_created_child(op["node"], op["campaign"])
        elif kind == "cooperate":
            from brainos.ecology.edges import EdgeAdapter
            from brainos.ecology.topology import edge_seed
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
        from brainos.kernel.contracts import Refused
        f = self.forest
        child = f.by_id.get(child_id)
        if child is None:
            return
        mem = getattr(self, "devmem", None)
        if mem is not None:
            # Recall before relearning (doc 91): a latent trace that
            # served this campaign seeds the child instead of blank
            # weights (inherit); the child still trains below.
            t = mem.recall([campaign], f.cycle)
            snap = t.get("payload") if t else None
            if snap and len(snap.get("w2", [])) == child.n_hidden \
                    and len((snap.get("w1") or [[]])[0]) == child.n_in:
                flops, exp = child.flops, child.experience
                child.restore(snap)
                child.flops, child.experience = flops, exp
                with self.store.transaction():
                    self.store.event("memory-recall", cycle=f.cycle,
                                     child=child_id, trace=t["id"],
                                     source=t.get("unit"),
                                     campaign=campaign)
        try:
            train, _ = f.seasons.train_block(
                campaign, self.seed_start + f.cycle,
                salt=f._regime_counts.get(campaign, 0))
            from brainos.kernel.governance import governed
            cost = int(3 * len(train) * child.n_params())
            governed(self.store, self.budgets, self.auth, "operator",
                     self.budget_id, kind="effect", target="cyber-task",
                     operation="train-created-child", cap=cost,
                     do=lambda: child.train(train, epochs=3, lr=f.lr),
                     journal=lambda loss, a: (
                         "creation-training",
                         {"cycle": f.cycle, "child": child_id,
                          "campaign": campaign, "loss": loss}))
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
        from brainos.kernel.contracts import Refused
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
            from brainos.kernel.governance import governed
            result = governed(
                self.store, self.budgets, self.auth, "operator",
                self.budget_id, kind="effect", target="cyber-task",
                operation=task_id, cap=int(spec["flops"]),
                do=lambda: self.task_connector.execute(
                    task_id, regime, det, salt=f.cycle),
                journal=lambda r, a: (
                    "task-executed",
                    {"cycle": f.cycle, "task": task_id, "ok": r["ok"],
                     "regime": regime}))
            reward = self.task_learner.observe(
                task_id, result, spec["flops"])
            rec.update({"ok": result["ok"],
                        "latency_ms": result["latency_ms"],
                        "reward": round(reward, 3), "detail": result["detail"]})
        except (Refused, TSK.ConnectorRefused) as exc:
            self.task_learner.record_blocked()
            rec.update({"blocked": True, "ok": False, "detail": str(exc)})
            with self.store.transaction():
                self.store.event("task-blocked", cycle=f.cycle,
                                 task=task_id, regime=regime,
                                 reason=str(exc)[:120])
        self.task_learner.history.append(rec)
        del self.task_learner.history[:-200]
