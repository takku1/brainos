"""Developmental operations (demo-only): create, divide, prune,
replace, compete — competing responses to demonstrated evidence,
never unconditional growth. One operation per evaluation window;
each is journaled by the server and reversible where stated.

  create   blank child for a researched, quorum-agreed need
           (creation.py; child trained on the deficiency)
  divide   an existing strong-but-strained node copies itself
           (division.py; specialization pressure on a capable parent)
  prune    remove a node with no demonstrated marginal value:
           over the evaluation window it is never the best on any
           campaign and is >= PRUNE_MARGIN worse than the median.
           Weights are archived (restorable record), incident
           edges removed. Founder and the last node are protected.
  replace  after a prune, if the pruned node's territory is still
           deficient, create a blank replacement for it (create
           with the pruned node's best campaign as curriculum)
  compete  when two formed nodes overlap (same best campaign) and
           one dominates, run a bounded head-to-head trial over
           COMPETE_WINDOW evaluations, then prune the loser.
           Competition resolves through prune, with the trial —
           not a snapshot — as the evidence.

Which operation fires is itself evidence-chosen: prune/compete
resolution first (stop paying for useless structure), then create
when nobody can cover a need, else divide a capable strained
parent. Value unknown is not treated as value negative: nodes
with too little measurement are never pruned or out-competed.
"""
import statistics

from brainos.cognition.control import EvidenceTrial

from brainos.kernel.contracts import Refused

MAX_POP = 8
PRUNE_MARGIN = 1.5       # avg MSE >= 1.5x population median
PRUNE_MIN_SLOTS = 5
WINDOW = 5               # evaluations of evidence per decision
COMPETE_WINDOW = 5
COMPETE_MARGIN = 1.25    # loser >= 1.25x winner over the trial

# The full ecosystem repertoire — not a fixed keyword list. Every
# operation is a candidate response to a demonstrated condition;
# the catalogue states its trigger, whether n-node agreement is
# required, and whether it is reversible. New operation classes
# register here without changing the evaluation loop's shape.
OPERATIONS = {
    "create": {"trigger": "median-node deficiency on a campaign",
               "quorum": True, "reversible": "via prune",
               "does": "spawn blank child, train on deficiency"},
    "divide": {"trigger": "capable parent under specialization strain",
               "quorum": False, "reversible": "via prune",
               "does": "parent copies itself (weights inherited)"},
    "prune": {"trigger": "no unique-best campaign, >=1.5x median MSE",
              "quorum": False, "reversible": "archived weights",
              "does": "remove node + incident edges"},
    "replace": {"trigger": "pruned territory still deficient",
                "quorum": True, "reversible": "via prune",
                "does": "create blank replacement for pruned campaign"},
    "compete": {"trigger": "two formed nodes share a best campaign",
                "quorum": False, "reversible": "kept-both outcome",
                "does": "bounded head-to-head trial, loser pruned"},
    "merge": {"trigger": "near-duplicate nodes (same focus+best, close MSE)",
              "quorum": False, "reversible": "archived weights",
              "does": "consolidation trial (doc 59): candidate built "
                      "while originals preserved, promoted only on "
                      "held-out evidence. Outcomes: absorption / "
                      "fusion / factorization / rejection (default)"},
    "suspend": {"trigger": "historically useful, currently idle+costly",
                "quorum": False, "reversible": "reactivate",
                "does": "park node out of the active population"},
    "reactivate": {"trigger": "suspended node's campaign deficient again",
                   "quorum": False, "reversible": "suspend",
                   "does": "restore parked node with its weights"},
    "retire": {"trigger": "suspended long and never re-needed",
               "quorum": False, "reversible": "no (permanent)",
               "does": "permanently archive a suspended node"},
    "teach": {"trigger": "strong node and weak node overlap in territory",
              "quorum": False, "reversible": "n/a (training)",
              "does": "governed training of weak node on strong territory"},
    "cooperate": {"trigger": "deficient node lacks link to best node",
                  "quorum": False, "reversible": "edge retirement",
                  "does": "candidate intel link deficient -> best"},
    "acquire-information": {
        "trigger": "need suspected but evidence too thin to decide",
        "quorum": False, "reversible": "n/a",
        "does": "extra governed measurement on the suspect campaign"},
    "expand": {"trigger": "capable node, high gain focus, capacity-bound",
               "quorum": False, "reversible": "no (growth kept if gated)",
               "does": "widen hidden units (src TinyNet.grow)"},
    "specialize": {"trigger": "node best on a campaign, not yet focused",
                   "quorum": False, "reversible": "n/a (training)",
                   "does": "curriculum training on its best campaign"},
    "reorganize": {"trigger": "dormant/retired edges vs uncovered pairs",
                   "quorum": False, "reversible": "edge lifecycle",
                   "does": "propose/retire relationship candidates"},
    "defer": {"trigger": "need present but value unknown/unaffordable",
              "quorum": False, "reversible": "re-evaluated next window",
              "does": "explicitly do nothing, with the reason recorded"},
}


class DevOps:
    def __init__(self, creation, division, *, trial_horizon=None):
        self.creation = creation
        self.division = division
        self.trial_horizon = trial_horizon
        self.history = []        # competence snapshots (bounded)
        self.trial = None        # {a, b, campaign, samples: {id: []}}
        self.archive = []        # pruned node records (weights in ckpt)
        self.suspended = []      # parked nodes (reactivatable)
        self.retired = []        # permanently archived node ids
        self.last_pruned_campaign = None
        self.ops = []            # every operation decided, in order
        self._op_last = {}       # (op, node, campaign) -> cycle
        self.merge_rejected = set()  # frozenset pairs: do not retry

    # ---- evidence helpers ----------------------------------------
    def _record(self, competence):
        self.history.append(competence or {})
        del self.history[:-WINDOW]

    def _unique_best(self, nid):
        """Campaigns (latest eval) where this node alone is best."""
        if not self.history:
            return []
        latest = self.history[-1]
        camps = {c for per in latest.values() for c in (per or {})}
        out = []
        for camp in camps:
            vals = {n: (per or {}).get(camp)
                    for n, per in latest.items()}
            vals = {n: v for n, v in vals.items() if v is not None}
            if vals and min(vals, key=vals.get) == nid:
                out.append(camp)
        return out

    def _avg_mse(self, nid):
        xs = []
        for snap in self.history:
            per = (snap or {}).get(nid) or {}
            xs += [v for v in per.values() if v is not None]
        return statistics.mean(xs) if xs else None

    def _prune_candidate(self, forest):
        if len(forest.nets) <= 1 or len(self.history) < WINDOW:
            return None
        avgs = {n.id: self._avg_mse(n.id) for n in forest.nets}
        known = [v for v in avgs.values() if v is not None]
        if len(known) < 2:
            return None
        med = statistics.median(known)
        for net in forest.nets:
            if net.id == "n0":           # founder protected
                continue
            if forest.slot_counts.get(net.id, 0) < PRUNE_MIN_SLOTS:
                continue                 # too little evidence
            avg = avgs[net.id]
            if avg is not None and avg >= PRUNE_MARGIN * med \
                    and not self._unique_best(net.id):
                return {"op": "prune", "node": net.id,
                        "evidence": {"avg_mse": round(avg, 4),
                                     "pop_median": round(med, 4),
                                     "unique_best": []}}
        return None

    def _created_for(self, nid):
        """Campaign this node was created to address, if any —
        from lineage (created-for-need:<campaign>)."""
        for rec in reversed((self.division.lineage
                             if self.division else [])):
            if rec.get("child") == nid:
                reason = rec.get("reason") or ""
                if reason.startswith("created-for-need:"):
                    return reason.split(":", 1)[1]
                return None
        return None

    def _compete_candidate(self, forest, competence):
        latest = competence or {}
        live = {n.id for n in forest.nets}
        best_by = {}
        for nid, per in latest.items():
            if nid not in live:
                continue
            per = {c: v for c, v in (per or {}).items() if v is not None}
            if per:
                best_by[nid] = min(per, key=per.get)
        ids = list(best_by)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if best_by[a] == best_by[b]:
                    # Retention must judge a created node on the
                    # need it was created for, not on the founder's
                    # home campaign (live failure: insider children
                    # competed on baseline, lost, pruned — the need
                    # was never retested).
                    campaign = (self._created_for(b)
                                or self._created_for(a)
                                or best_by[a])
                    return {"op": "compete-start", "a": a, "b": b,
                            "campaign": campaign,
                            "evidence": {"shared_best_campaign":
                                         best_by[a],
                                         "trial_campaign": campaign}}
        return None

    def _best_node(self, competence, campaign):
        vals = {n: (per or {}).get(campaign)
                for n, per in (competence or {}).items()}
        vals = {n: v for n, v in vals.items() if v is not None}
        return min(vals, key=vals.get) if vals else None

    def _merge_candidate(self, forest, competence):
        ids = [n.id for n in forest.nets]
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                pa = {c: v for c, v in
                      ((competence or {}).get(a) or {}).items()
                      if v is not None}
                pb = {c: v for c, v in
                      ((competence or {}).get(b) or {}).items()
                      if v is not None}
                shared = [c for c in pa if c in pb
                          and pa[c] is not None and pb[c] is not None]
                if len(shared) < 2:
                    continue
                close = all(abs(pa[c] - pb[c]) <= 0.25 * max(pa[c], pb[c])
                            for c in shared)
                besta = min(pa, key=pa.get) if pa else None
                bestb = min(pb, key=pb.get) if pb else None
                if close and besta == bestb and besta is not None:
                    if frozenset((a, b)) in self.merge_rejected:
                        continue  # consolidation already rejected
                    keep, drop = (a, b) if self._avg_mse(a) <= \
                        self._avg_mse(b) else (b, a)
                    return {"op": "consolidate", "node": drop,
                            "keep": keep, "a": a, "b": b,
                            "evidence": {"shared_campaigns": shared,
                                         "best_campaign": besta}}
        return None

    def _suspend_candidate(self, forest):
        # Historically useful (has a unique-best in window history)
        # but currently idle and expensive: park, don't destroy.
        for net in forest.nets:
            if net.id == "n0" or len(forest.nets) <= 2:
                continue
            idle = forest.cycle - forest.last_trained.get(net.id, 0)
            if idle >= 8 and self._unique_best(net.id):
                return {"op": "suspend", "node": net.id,
                        "evidence": {"idle_cycles": idle,
                                     "unique_best": self._unique_best(
                                         net.id)}}
        return None

    def _teach_or_specialize(self, forest, competence):
        # Weak node overlapping a strong node's territory: teach it.
        # A node already best on a campaign but unfocused: specialize.
        latest = competence or {}
        for nid, per in latest.items():
            per = {c: v for c, v in (per or {}).items() if v is not None}
            if not per:
                continue
            worst = max(per, key=per.get)
            teacher = self._best_node(latest, worst)
            if teacher and teacher != nid and per[worst] > 0.25:
                return {"op": "teach", "node": nid, "teacher": teacher,
                        "campaign": worst,
                        "evidence": {"weak_mse": round(per[worst], 4),
                                     "teacher": teacher}}
            best = min(per, key=per.get)
            if per[best] < 0.08:
                return {"op": "specialize", "node": nid,
                        "campaign": best,
                        "evidence": {"best_mse": round(per[best], 4)}}
        return None

    def _cooperate_candidate(self, forest, competence):
        latest = competence or {}
        for nid, per in latest.items():
            per = {c: v for c, v in (per or {}).items() if v is not None}
            if not per:
                continue
            worst = max(per, key=per.get)
            best = self._best_node(latest, worst)
            if best and best != nid and per[worst] > 0.25:
                eid = "e%s->%s" % (nid, best)
                if eid not in forest.edges:
                    return {"op": "cooperate", "node": nid,
                            "target": best, "campaign": worst,
                            "evidence": {"weak_mse":
                                         round(per[worst], 4),
                                         "requests_from": best}}
        return None

    # ---- main evaluation ------------------------------------------
    def evaluate(self, forest, competence, allow_growth=True, *, evidence_id=None):
        """Decide ONE developmental operation, or None. Pure
        decision except create/divide/prune execution helpers on
        the registry controllers; the server journals + trains.
        When allow_growth is False (e.g. OrganismRegulator defer-growth
        under reserve depletion), new cell spawns/reactivations are held
        while cost-reducing ops (merge/prune/suspend/reorganize) run."""
        self._record(competence)
        # 0. Resolve an active competition trial first.
        if self.trial:
            t = self.trial
            cycle = forest.cycle
            measurement_id = (evidence_id.get(t["campaign"])
                              if isinstance(evidence_id, dict) else evidence_id)
            if not t.get("progress") and "evidence_origin" not in t:
                t["evidence_origin"] = measurement_id
            progress = (EvidenceTrial.restore(t["progress"]) if t.get("progress")
                        else EvidenceTrial([t["a"], t["b"]], started=cycle,
                                           required=COMPETE_WINDOW,
                                           deadline=(cycle + self.trial_horizon
                                                     if self.trial_horizon is not None
                                                     else None)))
            status = progress.advance(
                cycle=cycle, live=[n.id for n in forest.nets],
                evidence={nid: ((competence or {}).get(nid) or {}).get(t["campaign"])
                          for nid in progress.participants},
                evidence_id=(measurement_id if measurement_id != t.get("evidence_origin")
                             else None))
            t["progress"] = progress.snapshot()
            t["samples"] = progress.samples
            if status in ("invalidated", "cancelled", "failed"):
                self.trial = None
                op = {"op": "compete-cancelled", "evidence": {
                    "participants": progress.participants, "reason": progress.reason,
                    "status": status, "campaign": t["campaign"]}}
                self.ops.append(op)
                return op
            if status == "completed":
                ma = statistics.mean(t["samples"][t["a"]])
                mb = statistics.mean(t["samples"][t["b"]])
                loser = t["a"] if ma > mb else t["b"]
                ratio = max(ma, mb) / max(1e-9, min(ma, mb))
                self.trial = None
                # Unique-best guard: a node that is still the best
                # somewhere is never competition-pruned on one
                # campaign's trial (marginal value, not duel record).
                if ratio >= COMPETE_MARGIN and len(forest.nets) > 1 \
                        and loser != "n0" \
                        and not self._unique_best(loser):
                    op = {"op": "prune", "node": loser,
                          "via": "compete",
                          "evidence": {"trial_means": {t["a"]: round(ma, 4),
                                                       t["b"]: round(mb, 4)},
                                       "campaign": t["campaign"]}}
                    self.ops.append(op)
                    return op
                op = {"op": "compete-kept-both",
                      "evidence": {"trial_means": {t["a"]: round(ma, 4),
                                                   t["b"]: round(mb, 4)}}}
                self.ops.append(op)
                return op
            return None  # trial running: no other op this window
        # 0b. Reactivate a parked node whose territory is deficient
        # again; retire one parked long and never re-needed.
        for rec in list(self.suspended):
            camp = rec.get("best_campaign")
            vals = [((competence or {}).get(n.id) or {}).get(camp)
                    for n in forest.nets]
            vals = sorted(v for v in vals if v is not None)
            deficient = vals and vals[len(vals) // 2] > 0.15
            if allow_growth and camp and deficient:
                op = {"op": "reactivate", "node": rec["id"],
                      "campaign": camp,
                      "evidence": {"median_mse_now": vals[len(vals) // 2]}}
                self.ops.append(op)
                return op
            if forest.cycle - rec.get("cycle", 0) > 30 and not deficient:
                op = {"op": "retire", "node": rec["id"],
                      "evidence": {"suspended_since": rec.get("cycle")}}
                self.ops.append(op)
                return op
        # 1. Merge near-duplicates, then prune demonstrated waste.
        op = self._merge_candidate(forest, competence)
        if op:
            self.ops.append(op)
            return op
        op = self._prune_candidate(forest)
        if op:
            self.ops.append(op)
            return op
        op = self._suspend_candidate(forest)
        if op:
            self.ops.append(op)
            return op
        # 2. Replace: pruned territory still deficient -> create.
        if allow_growth and self.last_pruned_campaign and self.creation:
            need = self.creation.research(forest, competence)
            if need and need["campaign"] == self.last_pruned_campaign:
                prop = self.creation.attempt(forest, competence)
                if prop:
                    op = {"op": "replace" if prop["spawned"] else
                          "replace-rejected",
                          "proposal": prop,
                          "outcome": ("deferred" if prop.get("refused")
                                      else None),
                          "refused": prop.get("refused"),
                          "evidence": {"replaces_campaign":
                                       self.last_pruned_campaign}}
                    self.last_pruned_campaign = None
                    self.ops.append(op)
                    return op
        # 3. Create for a researched, agreed need.
        if allow_growth and self.creation:
            prop = self.creation.attempt(forest, competence)
            if prop:
                op = {"op": "create" if prop["spawned"] else
                      "create-rejected", "proposal": prop,
                      "outcome": ("deferred" if prop.get("refused")
                                  else None),
                      "refused": prop.get("refused"),
                      "evidence": prop["need"]}
                self.ops.append(op)
                return op
        # 4. Start a competition between overlapping formed nodes.
        op = self._compete_candidate(forest, competence)
        if op:
            self.trial = {"a": op["a"], "b": op["b"],
                          "campaign": op["campaign"],
                          "evidence_origin": (evidence_id.get(op["campaign"])
                                              if isinstance(evidence_id, dict)
                                              else evidence_id),
                          "samples": {op["a"]: [], op["b"]: []}}
            self.ops.append(op)
            return op
        # 5. Cooperate / teach / specialize: use what exists before
        # growing anything new.
        op = self._cooperate_candidate(forest, competence)
        if op:
            self.ops.append(op)
            return op
        op = self._teach_or_specialize(forest, competence)
        if op:
            # No repeat training ops on the same node+campaign
            # every cycle (live failure: specialize n0 baseline
            # fired on consecutive evaluations, charging each time
            # for the same lesson).
            key = (op["op"], op.get("node"), op.get("campaign"))
            if forest.cycle - self._op_last.get(key, -10 ** 9) < 10:
                op = None
            else:
                self._op_last[key] = forest.cycle
                self.ops.append(op)
                return op
        # 6. Acquire information when a campaign is mostly unmeasured
        # (value unknown — measure, don't guess or grow).
        latest = competence or {}
        unmeasured = {}
        for per in latest.values():
            for camp, v in (per or {}).items():
                unmeasured.setdefault(camp, 0)
                if v is None:
                    unmeasured[camp] += 1
        if unmeasured:
            camp, n_none = max(unmeasured.items(), key=lambda kv: kv[1])
            if n_none >= max(2, len(latest) // 2):
                op = {"op": "acquire-information", "campaign": camp,
                      "evidence": {"unmeasured_nodes": n_none}}
                self.ops.append(op)
                return op
        # 7. Expand a capable node that appears capacity-bound.
        for net in forest.nets:
            avg = self._avg_mse(net.id)
            if avg is not None and avg < 0.08 \
                    and forest.slot_counts.get(net.id, 0) >= 10:
                op = {"op": "expand", "node": net.id,
                      "evidence": {"avg_mse": round(avg, 4),
                                   "slots": forest.slot_counts[net.id]}}
                self.ops.append(op)
                return op
        # 8. Reorganize relationships: dormant edges are costing
        # evaluation; retire them explicitly.
        dormant = [e.id for e in forest.edges.values()
                   if e.state == "dormant"]
        if dormant:
            op = {"op": "reorganize", "evidence": {"dormant_edges": dormant}}
            self.ops.append(op)
            return op
        # 9. Divide a capable, strained parent.
        if allow_growth and self.division:
            try:
                rec = self.division.maybe_divide(forest, competence)
            except Refused as exc:
                op = {"op": "divide-rejected", "outcome": "deferred",
                      "refused": str(exc),
                      "evidence": {"reason": str(exc)}}
                self.ops.append(op)
                return op
            if rec:
                op = {"op": "divide", "lineage": rec,
                      "evidence": rec.get("evidence") or {}}
                self.ops.append(op)
                return op
        # 10. Deferral was already recorded via create-rejected ops;
        # nothing else demonstrated. Ordinary operation wins.
        return None
