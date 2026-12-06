"""The forest with learned consultation (slice 1b, repaired in 1B-R).

Cells train on residual targets: the active in-edges explain part of
the label, the cell learns the rest. y_j = f(x) + SUM w*m. Nobody
imitates weights.

EXECUTION MODEL: this is a cycle-driven training harness, not the
asynchronous runtime. run_cycle() drives training directly;
it never touches Scheduler, and no result here establishes anything
about asynchronous execution benefits. Scheduler findings come only
from Scheduler-driven runs (see tests/test_1br.py).

Sequential training is the experimental default. Live adapters may opt
into bounded private-copy worker waves (training_wave.py), with frozen
peer messages and owner-only settlement. This remains a cycle barrier,
not Scheduler-driven neural learning or a CPU speedup claim.

Per block, phase 1 reserves budget FIRST, then freezes both endpoints
and trains each proposed edge's (a, b, w); promotion needs the 1B-R
causal gate (candidate beats BOTH the no-edge baseline and the
shuffled-message control by a declared margin on held probe, with a
stale-message control reported) plus an operation-bound authority
permit. Refused funding rolls the candidate back and journals the
skip. Phase 2 is ordinary cell training with active edges consulting.
Sender inference is metered in every path: training consultation is
charged to the training budget, evaluation/measurement consultation to
a separately declared measurement budget that is always reported --
never silently omitted. Budget exhaustion skips the slot (journaled,
deadlines and starvation state untouched), never crashes the run.

Allocation sign convention (1B-R fix): delta = before - after, so a
POSITIVE delta is an improvement, and _pick() ranks rho descending.

Arm behavior: C/F0 ignore edges; C-E/F-E learn them; F-R uses fixed
random projections (interface w still learns); F-P has no edges but
wider nets as the capacity control.
"""
from copy import deepcopy
import math
import re
import time

from ..kernel.authority import Scope
from ..kernel.contracts import Refused
from ..kernel.development import spending
from .edges import EdgeAdapter, FIXED_GRAPH
from .gating import (PROMOTE_MARGIN_ABS, PROMOTE_MARGIN_REL, _diverged,
                     _safe_mse, gate_decision, gate_verdict)
from .nets import TinyNet
from .seasons import Seasons
from .topology import (DISCOVERY_PER_CYCLE, RETIRE_STREAK, edge_seed)
from .valuation import GainPerCost

__all__ = ["Forest", "run_arm", "edge_seed", "gate_decision",
           "PROMOTE_MARGIN_REL", "PROMOTE_MARGIN_ABS",
           "DISCOVERY_PER_CYCLE", "RETIRE_STREAK"]


class Forest:
    def __init__(self, store, authority, budgets, budget_id, principal,
                 seed=11, n_nets=8, hidden=6, arm="F0", epochs_per_slot=6,
                 lr=0.05, edge_mode="none", clock=time.time,
                 measure_bid=None, seasons=None, growth=False,
                 growth_units=2, growth_min_samples=3,
                 require_explicit_measure=False):
        self.store = store
        self.authority = authority
        self.budgets = budgets
        self.budget_id = budget_id
        # Measurement budget: evaluation/analysis consultation is real
        # consumption on a separately declared budget, always reported.
        # When None, a large auto-provisioned measurement budget is used
        # and its spend is still reported in full.
        if measure_bid is None:
            if require_explicit_measure:
                raise Refused("measurement budget must be declared "
                              "(finite-pool discipline, Rev2 S16)")
            measure_bid = budgets.create(
                principal, {"flops": 10 ** 12},
                issued_by="operator" if "operator" in budgets.operators
                else next(iter(budgets.operators)))
            with store.transaction():
                store.event("measure-budget-autoprovisioned",
                            budget=measure_bid)
        self.measure_bid = measure_bid
        self.principal = principal
        # Experimental/frozen callers retain sequential semantics. Live
        # adapters explicitly opt into bounded private-copy training waves.
        self.training_workers = 1
        self.arm = arm
        self.epochs = epochs_per_slot
        self.lr = lr
        self.clock = clock
        self.edge_mode = edge_mode
        self.seasons = seasons if seasons is not None else Seasons()
        if isinstance(hidden, (list, tuple)):
            if len(hidden) != n_nets:
                raise ValueError("hidden list must match n_nets")
            hiddens = list(hidden)
        else:
            hiddens = [hidden] * n_nets
        self.nets = [TinyNet("n%d" % i, 4, hiddens[i], seed * 100 + i)
                     for i in range(n_nets)]
        self.by_id = {n.id: n for n in self.nets}
        self.edges = {}
        self._in_index = {}
        self._edge_dirty = True
        # FIXED_GRAPH is an experimental baseline, not an architectural
        # restriction: "dynamic" mode starts empty and discovers pairs.
        self._retired = set()
        self._discovery = []
        if edge_mode == "dynamic":
            ids = [n.id for n in self.nets]
            self._discovery = sorted(
                "e%s->%s" % (a, b) for a in ids for b in ids if a != b)
        elif edge_mode != "none":
            for j, srcs in FIXED_GRAPH(n_nets).items():
                for s in srcs:
                    eid = "e%s->%s" % (self.nets[s].id, self.nets[j].id)
                    fixed = edge_mode == "fixed"
                    self.edges[eid] = EdgeAdapter(
                        eid, self.nets[s].id, self.nets[j].id,
                        seed=edge_seed(seed, eid), fixed=fixed,
                        joint=(edge_mode == "compose"))
                    self._edge_dirty = True
        self.rho = {n.id: 0.0 for n in self.nets}
        self.last_trained = {n.id: -10 for n in self.nets}
        self.probe = {n.id: float("inf") for n in self.nets}
        self.regime_probe = {}  # regime -> {net_id: probe mse}
        self.slot_counts = {n.id: 0 for n in self.nets}
        self.cycle = 0
        self.measure_flops = 0
        # Optional per-cycle communication cap on the TRAINING budget
        # (flops). None (default) = unlimited, the historical behaviour
        # every frozen experiment ran under. When set, consultation
        # messages beyond the cap in a cycle are not delivered (same
        # semantics as an unpaid message), so communication cannot
        # crowd out training, which runs after phase 1 each cycle.
        self.comm_cap = None
        self.comm_spent_cycle = 0
        self.comm_skipped = 0
        # Optional per-cycle cap on phase-1 EVIDENCE work (active-edge
        # revalidation + candidate training/gating) on the training
        # budget. None (default) = unlimited, the historical behaviour.
        # When set, edge work past the cap is deferred to a later cycle
        # (no hold, no charge, edge state untouched) and the visit
        # order rotates each cycle so deferral is shared, not always
        # the same edges. Without it a large edge population can spend
        # the whole cycle's income before any cell trains.
        self.evidence_cap = None
        self.evidence_spent_cycle = 0
        self.evidence_deferred = 0
        # Training-budget flops actually charged, by journal category
        # ("cell-train", "edge-infer", "edge-revalidate", ...). Tallied
        # where the charge commits, so it is ledger truth: unlike the
        # per-edge flop counters it never includes measurement-budget
        # inference and always includes revalidation.
        self.charged = {}
        self.gains = GainPerCost()  # diagnostic magnitude-per-cost ledger
        # Evidence-gated growth (E5, experimental, default OFF): a net
        # that demonstrates sustained positive gain per flop may earn
        # capacity. Growth is a licensed structural change, never a
        # reward for complexity: failed growth rolls back.
        self.growth = growth
        self.growth_units = growth_units
        self.growth_min_samples = growth_min_samples
        self._regime_counts = {}  # regime -> occurrences (freshness salt)
        self._stale = {}  # edge id -> previous-block probe sender outputs

    # -- population membership (core lifecycle for nets) ------------
    # The population is NOT fixed at construction. Membership changes
    # go through these two operations ONLY, so every registry stays
    # consistent by construction: nets/by_id, rho, last_trained,
    # probe, slot_counts, regime_probe, discovery queue, and edges.
    # (Demo code once maintained these by hand and produced ghost
    # endpoints that crashed phase1; that class of bug is now
    # structurally impossible for callers of this API.)
    def add_net(self, net, sponsor_id=None):
        """Register a new net. In dynamic mode its candidate pairs
        enter the FRONT of the discovery queue (a newborn must be
        able to connect before established pairs re-propose). In
        other modes topology is the caller's stated policy; pass
        sponsor_id to seed the two candidate lineage links."""
        if net.id in self.by_id:
            raise Refused("net already registered: %s" % net.id)
        if net.generation == 0:
            # First registration: allocate a lineage. The counter is
            # monotone and outside rollback registries, so it never
            # reissues an allocation inside this owner's lifetime.
            self.lineages_issued = getattr(self, "lineages_issued", 0) + 1
            net.incarnate(self.lineages_issued)
        net.made_available()
        self.nets.append(net)
        self.by_id[net.id] = net
        self.rho[net.id] = 0.0
        self.last_trained[net.id] = self.cycle
        self.probe[net.id] = float("inf")
        self.slot_counts[net.id] = 0
        if self.edge_mode == "dynamic":
            pairs = []
            for other in self.nets:
                if other.id == net.id:
                    continue
                for eid in ("e%s->%s" % (net.id, other.id),
                            "e%s->%s" % (other.id, net.id)):
                    if eid not in self.edges \
                            and eid not in self._discovery \
                            and eid not in self._retired:
                        pairs.append(eid)
            self._discovery[:] = pairs + list(self._discovery)
        elif sponsor_id is not None and sponsor_id in self.by_id:
            for src, tgt in ((sponsor_id, net.id), (net.id, sponsor_id)):
                eid = "e%s->%s" % (src, tgt)
                if eid not in self.edges:
                    self.edges[eid] = EdgeAdapter(
                        eid, src, tgt, seed=edge_seed(self.cycle, eid),
                        born_cycle=self.cycle)
                    self._edge_dirty = True
        self._journal("cell-added", net=net.id, sponsor=sponsor_id)
        return net

    def remove_net(self, net_id):
        """Deregister a net completely: population list, routing
        tables (probe/regime_probe), scheduler-facing counters,
        pending discovery pairs, and incident edges. Refuses
        unknown nets and removal of the last remaining net."""
        net = self.by_id.get(net_id)
        if net is None:
            raise Refused("no such net: %s" % net_id)
        if len(self.nets) <= 1:
            raise Refused("cannot remove the last net")
        net.made_available()
        self.nets.remove(net)
        del self.by_id[net_id]
        for reg in (self.rho, self.last_trained, self.probe,
                    self.slot_counts):
            reg.pop(net_id, None)
        for per in self.regime_probe.values():
            per.pop(net_id, None)
        self._discovery[:] = [eid for eid in self._discovery
                              if net_id not in eid[1:].split("->")]
        for eid in [e.id for e in self.edges.values()
                    if e.source == net_id or e.target == net_id]:
            del self.edges[eid]
        # Stale-probe buffers belong to the deleted edges; kept, they grew
        # without bound (4,726 of 4,752 live entries named removed cells).
        for eid in [eid for eid in self._stale
                    if net_id in eid[1:].split("->")]:
            del self._stale[eid]
        self._edge_dirty = True
        self._journal("cell-removed", net=net_id)
        return net

    # -- consultation machinery -------------------------------------
    def _index_edges(self):
        index = {}
        for e in self.edges.values():
            index.setdefault(e.target, []).append(e)
        self._in_index = index
        self._edge_dirty = False

    def _active_in(self, net_id, stripped=frozenset()):
        if self._edge_dirty:
            self._index_edges()
        return [e for e in self._in_index.get(net_id, ())
                if e.state == "active" and e.id not in stripped]

    def _spend(self, flops, what):
        if flops <= 0:
            return
        hold = self.budgets.hold(self.budget_id, self.principal,
                                 {"flops": int(flops)})
        with spending(self.budgets, hold, {"flops": int(flops)},
                      lambda: self._journal("spent", what=what,
                                            flops=int(flops))):
            pass

    def _measure_spend(self, flops, what):
        """Meter evaluation-only consumption on the declared measurement
        budget. Never silent, never mixed into the training budget."""
        if flops <= 0:
            return
        hold = self.budgets.hold(self.measure_bid, self.principal,
                                 {"flops": int(flops)})
        with spending(self.budgets, hold, {"flops": int(flops)},
                      lambda: self._journal("measured", what=what,
                                            flops=int(flops))):
            pass
        self.measure_flops += int(flops)

    def _contrib(self, net, xs, stripped=frozenset(), meter="train"):
        """SUM w*m over active in-edges. Sender inference is metered
        communication cost in every mode: 'train' charges the training
        budget (an unpaid message is not delivered); 'measure' charges
        the separately declared measurement budget; None skips the
        charge but still records the inference flops on the edge
        counter, so no path consumes silently."""
        out = [0.0] * len(xs)
        for e in self._active_in(net.id, stripped):
            src = self.by_id[e.source]
            infer = len(xs) * src.n_params()
            e.flops += infer
            if meter == "train":
                if (self.comm_cap is not None
                        and self.comm_spent_cycle + infer > self.comm_cap):
                    e.flops -= infer
                    self.comm_skipped += 1
                    continue  # over the cycle's communication cap
                try:
                    self._spend(infer, "edge-infer")
                except Refused:
                    e.flops -= infer
                    continue  # unpaid message is not delivered
                self.comm_spent_cycle += infer
            elif meter == "measure":
                try:
                    self._measure_spend(infer, "edge-infer")
                except Refused:
                    e.flops -= infer
                    continue
            for i, x in enumerate(xs):
                m = e.message(src.predict(x))
                out[i] += e.contribute(x, m)
            e.sends += len(xs)
        return out

    def _eval_consult(self, net, data, stripped=frozenset()):
        xs = [x for x, _ in data]
        c = self._contrib(net, xs, stripped, meter="measure")
        se = 0.0
        for (x, t), ci in zip(data, c):
            e = net.predict(x) + ci - t
            se += e * e
        return se / max(1, len(data))

    # -- permits and journal -----------------------------------------
    def _permit(self, target, op):
        return self.authority.issue(
            Scope("lifecycle", target, self.principal, op), ttl=600)

    # -- topology state machine (E2) --------------------------------
    def _to_active(self, e):
        e.state = "active"
        e.dormant_streak = 0

    def _to_dormant(self, e, snap=None):
        if snap is not None:
            e.restore(snap)
        e.state = "dormant"
        e.version += 1
        e.dormant_streak += 1
        if (self.edge_mode == "dynamic"
                and e.dormant_streak >= RETIRE_STREAK
                and e.id not in self._retired):
            e.state = "retired"
            self._retired.add(e.id)
            self._journal("edge-retired", edge=e.id,
                          streak=e.dormant_streak)
            return "retired"
        return "dormant"

    def _propose_new(self):
        """Propose up to DISCOVERY_PER_CYCLE untried pairs (E2).

        This is cascade stage 0: structural dedupe costs nothing and
        runs before any reservation. Redirect is retire-then-propose,
        not a separate operation: retired ids are never re-proposed.
        Each surviving candidate pays the standard reserve-then-charge
        price in the loop below. One summary event per cycle keeps the
        funnel auditable without journal spam.
        """
        made = skipped = 0
        while self._discovery and made < DISCOVERY_PER_CYCLE:
            eid = self._discovery.pop(0)
            if eid in self.edges or eid in self._retired:
                skipped += 1
                continue
            m = re.match(r"e(.+)->(.+)", eid)
            src, tgt = m.group(1), m.group(2)
            self.edges[eid] = EdgeAdapter(
                eid, src, tgt, seed=edge_seed(self.cycle, eid),
                born_cycle=self.cycle)
            self._edge_dirty = True
            made += 1
        if made or skipped:
            self._journal("edge-discovery", proposed=made,
                          skipped=skipped,
                          remaining=len(self._discovery))

    def _journal(self, event, **fields):
        if event == "spent":
            what = fields.get("what", "")
            self.charged[what] = (self.charged.get(what, 0)
                                  + int(fields.get("flops", 0)))
        with self.store.transaction():
            for n in self.nets:
                self.store.put("cell", n.id, {"id": n.id,
                                              "flops": n.flops,
                                              "mask": n.gains()})
            for e in self.edges.values():
                self.store.put("edge", e.id, dict(e.snapshot(),
                                                  source=e.source,
                                                  target=e.target))
            self.store.event(event, cycle=self.cycle, **fields)

    def _evidence_room(self, cost):
        """Admit one phase-1 evidence unit under evidence_cap. True
        books the cost against this cycle's cap (callers then hold and
        charge as before; a later refusal only over-books the cap, which
        is conservative). False defers the unit: nothing held, charged
        or mutated, counted in evidence_deferred."""
        if self.evidence_cap is None:
            return True
        if self.evidence_spent_cycle + cost > self.evidence_cap:
            self.evidence_deferred += 1
            return False
        self.evidence_spent_cycle += cost
        return True

    # -- phase 1: reserve, freeze endpoints, train + gate edges ----
    def phase1(self, train, probe):
        if self.edge_mode == "none":
            return
        if self.edge_mode == "dynamic":
            self._propose_new()
        xs = [x for x, _ in train]
        ts = [t for _, t in train]
        pxs = [x for x, _ in probe]
        pts = [t for _, t in probe]
        order = list(self.edges.values())
        if self.evidence_cap is not None and order:
            k = self.cycle % len(order)
            order = order[k:] + order[:k]
        for e in order:
            src, tgt = self.by_id[e.source], self.by_id[e.target]
            if e.state == "active":
                self._revalidate(e, src, tgt, probe)
                continue
            if e.state not in ("proposed", "dormant"):
                continue
            snap = e.snapshot()
            # Reserve the WHOLE candidate cost before computing: probe
            # inference plus interface training. No reservation, no
            # training -- unfunded work must not mutate the candidate.
            # Joint interfaces price their real parameter count.
            reserved = ((len(xs) + len(pxs)) * (src.n_params()
                        + tgt.n_params())
                        + 5 * len(xs) * 2 * e.interface_params())
            if not self._evidence_room(reserved):
                continue
            try:
                hold = self.budgets.hold(self.budget_id, self.principal,
                                         {"flops": int(reserved)})
            except Refused:
                self._journal("edge-skipped-budget", edge=e.id)
                continue
            try:
                with spending(self.budgets, hold,
                              {"flops": int(reserved)},
                              lambda: self._journal(
                                  "spent", what="edge-candidate",
                                  flops=int(reserved)),
                              fail_cost={"flops": int(reserved)}):
                    f_tr = [tgt.predict(x) for x in xs]
                    z_tr = [src.predict(x) for x in xs]
                    jxs = xs if e.joint else None
                    jpx = pxs if e.joint else None
                    e.train_interface(f_tr, z_tr, ts, epochs=5, lr=0.05,
                                      xs=jxs)
                    f_pr = [tgt.predict(x) for x in pxs]
                    z_pr = [src.predict(x) for x in pxs]
                    base = _safe_mse(f_pr, pts)
                    true = e.consult_loss(f_pr, z_pr, pts, xs=jpx)
                    shuf = e.consult_loss(f_pr, z_pr, pts, shuffle=True,
                                          xs=jpx)
                    stale = None
                    if e.id in self._stale and self._stale[e.id]:
                        old = self._stale[e.id][-1]
                        if len(old) == len(pts):
                            stale = e.consult_loss(f_pr, old, pts,
                                                   xs=jpx)
                    e.evidence = {"true": true, "shuffled": shuf,
                                  "baseline": base, "stale": stale}
                    if _diverged(base, true, shuf, stale):
                        # The interface fit blew up: non-finite
                        # held-probe evidence. Roll the candidate back,
                        # keep it dormant, and journal a finite
                        # divergent verdict -- never the raw inf/nan,
                        # never a promotion on unmeasurable evidence.
                        # Exiting the block still charges: the reserved
                        # work really ran, and the cycle advances
                        # instead of crash-looping on the same data.
                        self._to_dormant(e, snap)
                        # Evidence itself diverged: replace it with a
                        # finite marker so no later journal snapshot can
                        # carry non-finite values into the strict-JSON
                        # store.
                        e.evidence = {"diverged": True}
                        self._journal("edge-divergent", edge=e.id,
                                      reason="non-finite-held-probe-loss",
                                      flops=int(reserved))
                        continue
            except Refused:
                self._to_dormant(e, snap)
                self._journal("edge-skipped-budget", edge=e.id,
                              reason="charge-refused")
                continue
            self._stale.setdefault(e.id, []).append(z_pr)
            self._stale[e.id] = self._stale[e.id][-2:]
            if self.edge_mode == "fixed":
                gated, verdict = True, "fixed-control"
            else:
                gated, verdict = gate_verdict(base, true, shuf, stale)
                verdict = "causal-gate:" + verdict if gated else verdict
            # Every verdict carries the diagnostic triad: which gate
            # condition decided, candidate age in cycles, and cumulative
            # training spend on this candidate so far.
            diag = {"verdict": verdict,
                    "age": self.cycle - e.born_cycle,
                    "flops": e.flops}
            if gated:
                tok = self._permit(e.id, "promote-edge")
                self.authority.check(tok, self.principal, "lifecycle",
                                     e.id, "promote-edge")
                self._to_active(e)
                self._journal("edge-promoted", edge=e.id, true=true,
                              shuffled=shuf, baseline=base, stale=stale,
                              reason="causal-gate" if self.edge_mode !=
                              "fixed" else "fixed-control", **diag)
            else:
                self._to_dormant(e, snap)
                self._journal("edge-dormant", edge=e.id, true=true,
                              shuffled=shuf, baseline=base, stale=stale,
                              **diag)

    def _revalidate(self, e, src, tgt, probe):
        """Ongoing evidence for an ACTIVE edge: no training, just the
        probe. Failure demotes to dormant (operation-bound permit);
        the mapping is untouched, only its license to consult ends."""
        pxs = [x for x, _ in probe]
        pts = [t for _, t in probe]
        reserved = len(pxs) * (src.n_params() + tgt.n_params())
        if not self._evidence_room(reserved):
            return
        try:
            hold = self.budgets.hold(self.budget_id, self.principal,
                                     {"flops": int(reserved)})
        except Refused:
            self._journal("edge-skipped-budget", edge=e.id,
                          reason="revalidate-unfunded")
            return
        try:
            with spending(self.budgets, hold, {"flops": int(reserved)},
                           lambda: self._journal(
                               "spent", what="edge-revalidate",
                               flops=int(reserved))):
                f_pr = [tgt.predict(x) for x in pxs]
                z_pr = [src.predict(x) for x in pxs]
                jpx = pxs if e.joint else None
                base = _safe_mse(f_pr, pts)
                true = e.consult_loss(f_pr, z_pr, pts, xs=jpx)
                shuf = e.consult_loss(f_pr, z_pr, pts, shuffle=True,
                                      xs=jpx)
                stale = None
                if e.id in self._stale and self._stale[e.id]:
                    old = self._stale[e.id][-1]
                    if len(old) == len(pts):
                        stale = e.consult_loss(f_pr, old, pts, xs=jpx)
                e.evidence = {"true": true, "shuffled": shuf,
                              "baseline": base, "stale": stale}
                if _diverged(base, true, shuf, stale):
                    # Revalidation hit non-finite evidence: end the
                    # license to consult (same demote path as a failed
                    # gate) and say so with a finite verdict. No
                    # training happened, so there is nothing to roll
                    # back. The return still charges: the probe work
                    # really ran.
                    tok = self._permit(e.id, "demote-edge")
                    self.authority.check(tok, self.principal,
                                         "lifecycle", e.id, "demote-edge")
                    self._to_dormant(e)
                    e.evidence = {"diverged": True}
                    self._journal("edge-divergent", edge=e.id,
                                  reason="non-finite-revalidation-loss",
                                  flops=int(reserved))
                    return
                self._stale.setdefault(e.id, []).append(z_pr)
                self._stale[e.id] = self._stale[e.id][-2:]
        except Refused:
            self._journal("edge-skipped-budget", edge=e.id,
                          reason="charge-refused")
            return
        if self.edge_mode == "fixed":
            gated, verdict = True, "fixed-control"
        else:
            gated, verdict = gate_verdict(base, true, shuf, stale)
            verdict = "causal-gate:" + verdict if gated else verdict
        diag = {"verdict": verdict,
                "age": self.cycle - e.born_cycle,
                "flops": e.flops}
        if gated:
            self._to_active(e)
            self._journal("edge-retained", edge=e.id, true=true,
                          shuffled=shuf, baseline=base, stale=stale,
                          reason="causal-gate" if self.edge_mode !=
                          "fixed" else "fixed-control", **diag)
            return
        tok = self._permit(e.id, "demote-edge")
        self.authority.check(tok, self.principal, "lifecycle", e.id,
                             "demote-edge")
        self._to_dormant(e)
        self._journal("edge-demoted", edge=e.id, true=true,
                      shuffled=shuf, baseline=base, stale=stale,
                      **diag)

    # -- phase 2: cell training on residuals ---------------------------
    def _train_slot(self, net, train, probe):
        """Train one candidate; return (delta, promoted, ran).

        delta = before - after (POSITIVE means improvement). ran is
        False when no training happened (budget refused): the caller
        must leave starvation/allocation state untouched. Completed
        work is charged even when the candidate is rejected; model
        rollback never erases the expenditure counters. A candidate
        whose held-probe evidence is non-finite is rolled back and
        reported with zero delta: the work ran and stays charged, but
        nothing usable was learned from it.
        """
        if self.store.db.in_transaction:
            raise Refused('serial training requires durable admission outside a caller transaction')
        xs = [x for x, _ in train]
        contrib = self._contrib(net, xs)
        resid = [(x, t - c) for (x, t), c in zip(train, contrib)]
        snap = net.snapshot()
        base = net.competence_version()
        before = self._eval_consult(net, probe)
        cost = {"flops": self.epochs * len(train) * net.n_params()}
        try:
            hold = self.budgets.hold(self.budget_id, self.principal, cost)
        except Refused:
            self._journal("slot-skipped-budget", net=net.id)
            return 0.0, False, False
        candidate = None
        try:
            with spending(self.budgets, hold, cost,
                           lambda: self._journal(
                               "spent", what="cell-train",
                               flops=int(cost["flops"])),
                           fail_cost=cost):
                candidate = deepcopy(net)
                candidate.train(resid, self.epochs, self.lr)
        except Refused:
            self._journal("slot-skipped-budget", net=net.id,
                          reason="charge-refused")
            return 0.0, False, False
        except BaseException:
            # Failed computation keeps its expenditure (fail_cost
            # charged by spending) but never keeps its weights.
            self._journal("slot-failed", net=net.id,
                          flops=int(cost["flops"]))
            raise
        finally:
            if candidate is not None:
                net.experience = max(net.experience, candidate.experience)
                net.flops = max(net.flops, candidate.flops)
        after = self._eval_consult(candidate, probe)
        if (not isinstance(before, float) or not isinstance(after, float)
                or not math.isfinite(before) or not math.isfinite(after)):
            # Non-finite probe evidence (diverged weights or targets):
            # roll the candidate back. Nothing usable was learned, so
            # allocation state stays untouched; the work stays charged.
            self._journal("slot-divergent", net=net.id,
                          reason="non-finite-held-probe-loss",
                          flops=int(cost["flops"]))
            return 0.0, False, True
        improved = after < before
        young = net.experience < 3 * len(train) * self.epochs
        if improved or (young and self.arm in ("F0", "F-E")):
            if net.competence_version() != base:
                # The live net moved since the candidate's base: publishing
                # would erase that change. The work stays charged.
                self._journal("slot-stale-base", net=net.id,
                              flops=int(cost["flops"]))
                return 0.0, False, True
            published = False
            try:
                with self.store.transaction():
                    tok = self._permit(net.id, "promote")
                    self.authority.check(tok, self.principal, "lifecycle", net.id,
                                         "promote")
                    net.restore(candidate.snapshot())
                    published = True
                    self._journal("promoted", net=net.id, before=before,
                                  after=after, reason="improved" if improved
                                  else "canopy-young")
            except Refused:
                if published:
                    net.restore(snap)
                self._journal('slot-promotion-refused', net=net.id)
                return 0.0, False, True
            except BaseException:
                if published:
                    net.restore(snap)
                raise
            return before - after, True, True
        self._journal("held", net=net.id, before=before, after=after,
                      reason="no-improvement")
        return before - after, False, True

    def _pick(self):
        ids = [n.id for n in self.nets]
        slots_n = max(1, len(ids) // 2)
        if self.arm in ("C", "C-E"):
            k = (self.cycle * slots_n) % len(ids)
            return [ids[(k + j) % len(ids)] for j in range(slots_n)]
        floor = [i for i in ids if self.cycle - self.last_trained[i] >= 4]
        ranked = sorted(ids, key=lambda i: self.rho[i], reverse=True)
        slots = list(dict.fromkeys(floor + ranked))[:slots_n]
        return slots

    def next_salt(self, regime):
        """Salt the next visit to ``regime`` will draw with."""
        return self._regime_counts.get(regime, 0)

    def run_cycle(self, regime, seed, trainees=None):
        """One cycle on a fresh block of ``regime``; returns its salt.

        Fresh observations per recurrence: the n-th visit to a regime
        trains on new draws from the same concept, never replays.
        ``trainees`` routes training to exactly those nets (responsibility
        routing); None selects via _pick. Callers rebuild the same block
        with ``seasons.train_block(regime, seed, salt=<returned salt>)``.
        """
        salt = self._regime_counts.get(regime, 0)
        self._regime_counts[regime] = salt + 1
        train, probe = self.seasons.train_block(regime, seed, salt=salt)
        self.run_custom_cycle(train, probe, regime=regime, trainees=trainees)
        return salt

    def run_custom_cycle(self, train, probe, regime="custom",
                         trainees=None):
        """One developmental cycle on a caller-supplied block.

        The asymmetry harness (1B-C) uses this to give different nets
        different blocks, views, or schedules. trainees=None selects
        via _pick; otherwise exactly those net ids train. Groups here
        are exposure schedules, never permanent specialist identities.
        """
        self.comm_spent_cycle = 0
        self.evidence_spent_cycle = 0
        picked = self._pick() if trainees is None else list(trainees)
        if len(picked) != len(set(picked)) or any(nid not in self.by_id for nid in picked):
            raise ValueError("unique live trainees required")
        if type(self.training_workers) is not int or not 1 <= self.training_workers <= 32:
            raise ValueError("training_workers must be an integer in 1..32")
        self.phase1(train, probe)
        if self.training_workers > 1:
            from .training_wave import train_wave
            for start in range(0, len(picked), self.training_workers):
                for nid, delta, ran in train_wave(
                        self, picked[start:start + self.training_workers], train, probe):
                    if ran:
                        self._record_training(nid, delta, train, probe, regime)
        else:
            self._train_sequential(picked, train, probe, regime)
        if self.growth:
            self.consider_growth(train, probe)
        self.cycle += 1

    def _train_sequential(self, picked, train, probe, regime):
        for nid in picked:
            net = self.by_id[nid]
            # Admission/started evidence must commit before computation;
            # no enclosing transaction may refund a failed attempt.
            delta, _, ran = self._train_slot(net, train, probe)
            if not ran:
                continue  # refused work touches no allocation state
            self._record_training(nid, delta, train, probe, regime)

    def _record_training(self, nid, delta, train, probe, regime):
        net = self.by_id[nid]
        flops = self.epochs * len(train) * net.n_params()
        inst = delta / max(1, flops)
        self.rho[nid] = 0.7 * self.rho[nid] + 0.3 * inst
        self.gains.observe(nid, delta, flops)
        self.probe[nid] = self._eval_consult(net, probe)
        self.regime_probe.setdefault(regime, {})[nid] = self.probe[nid]
        self.last_trained[nid] = self.cycle
        self.slot_counts[nid] += 1

    def consider_growth(self, train, probe):
        """Evidence-gated capacity growth with a matched train-only
        control. A net earns new units only with sustained positive
        gain per flop, a funded reservation, an operation-bound
        permit, AND a probe win over BOTH the pre-growth weights and
        a train-only control that received the same flop allowance
        (extra epochs at unchanged width). Additional training alone
        must never justify capacity. Failed growth restores size
        (counters conserved); a winning control keeps its weights.
        """
        for net in self.nets:
            exp = self.gains.expected(net.id)
            if exp is None or exp <= 0:
                continue
            if self.gains.samples.get(net.id, 0) < self.growth_min_samples:
                continue
            old_params = net.n_params()
            new_params = (net.growth_params(self.growth_units)
                          if hasattr(net, "growth_params") else
                          old_params + self.growth_units * (net.n_in + 2))
            ctrl_epochs = max(1, round(2 * new_params / old_params))
            price = {"flops": int(
                (2 * new_params + ctrl_epochs * old_params)
                * max(1, len(train)))}
            try:
                hold = self.budgets.hold(self.budget_id, self.principal,
                                         price)
            except Refused:
                self._journal("growth-skipped-budget", net=net.id)
                continue
            snap0 = net.snapshot()
            before = self._eval_consult(net, probe)
            try:
                with spending(self.budgets, hold, price,
                               lambda: self._journal(
                                   "spent", what="cell-growth",
                                   flops=int(price["flops"])),
                               fail_cost=price):
                    # Candidate A: grow, then train the expanded net.
                    net.grow(self.growth_units,
                             seed=edge_seed(self.cycle, net.id))
                    net.train(train, 2, self.lr)
                    after_grow = self._eval_consult(net, probe)
                    snap_grown = net.snapshot()
                    # Candidate B: equal-compute train-only control.
                    net.restore(snap0)
                    net.train(train, ctrl_epochs, self.lr)
                    after_ctrl = self._eval_consult(net, probe)
            except Refused:
                net.restore(snap0)
                self._journal("growth-skipped-budget", net=net.id,
                              reason="charge-refused")
                continue
            except BaseException:
                net.restore(snap0)
                self._journal("growth-failed", net=net.id,
                              flops=int(price["flops"]))
                raise
            if after_grow < before and after_grow < after_ctrl:
                net.restore(snap_grown)
                tok = self._permit(net.id, "grow-cell")
                self.authority.check(tok, self.principal, "lifecycle",
                                     net.id, "grow-cell")
                self._journal("grown", net=net.id, before=before,
                              after=after_grow, control=after_ctrl,
                              hidden_before=snap0["n_hidden"],
                              hidden=net.n_hidden)
            elif after_ctrl < before:
                self._journal("growth-control-kept", net=net.id,
                              before=before, after=after_ctrl,
                              grown=after_grow)
            else:
                net.restore(snap0)
                self._journal("growth-held", net=net.id, before=before,
                              grown=after_grow, control=after_ctrl)

    # -- peer teaching (E4, experimental) ------------------------------
    def teach(self, student_id, train, probe, teacher_id=None,
              alpha=0.5, epochs=4):
        """One peer-teaching trial by distillation with a matched
        self-training control. The teacher's predictions are blended
        into targets; the student trains on the blend (candidate A)
        and, from the same start, on true targets alone for equal
        flops (candidate B). Teaching wins only if A beats BOTH the
        pre-teaching weights and the control: transfer must add
        something extra training alone cannot. Runner-invoked only;
        never automatic. Returns the verdict string.
        """
        student = self.by_id[student_id]
        if teacher_id is None:
            cands = [n for n in self.nets if n.id != student_id]
            teacher = min(cands,
                          key=lambda n: self.probe.get(n.id, float("inf")))
        else:
            teacher = self.by_id[teacher_id]
        if teacher.id == student_id:
            raise Refused("a cell cannot teach itself")
        infer = len(train) * teacher.n_params()
        work = 2 * epochs * len(train) * student.n_params()
        price = {"flops": int(infer + work)}
        try:
            hold = self.budgets.hold(self.budget_id, self.principal,
                                     price)
        except Refused:
            self._journal("teach-skipped-budget", student=student_id,
                          teacher=teacher.id)
            return "skipped"
        snap0 = student.snapshot()
        before = self._eval_consult(student, probe)
        try:
            with spending(self.budgets, hold, price,
                           lambda: self._journal(
                               "spent", what="cell-teach",
                               flops=int(price["flops"])),
                           fail_cost=price):
                blended = [(x, (1.0 - alpha) * t
                            + alpha * teacher.predict(x))
                           for x, t in train]
                student.train(blended, epochs, self.lr)
                after_taught = self._eval_consult(student, probe)
                snap_taught = student.snapshot()
                student.restore(snap0)
                student.train(train, epochs, self.lr)
                after_ctrl = self._eval_consult(student, probe)
        except Refused:
            student.restore(snap0)
            self._journal("teach-skipped-budget", student=student_id,
                          teacher=teacher.id, reason="charge-refused")
            return "refused"
        except BaseException:
            student.restore(snap0)
            self._journal("teach-failed", student=student_id,
                          teacher=teacher.id,
                          flops=int(price["flops"]))
            raise
        if after_taught < before and after_taught < after_ctrl:
            student.restore(snap_taught)
            tok = self._permit(student.id, "teach")
            try:
                self.authority.check(tok, self.principal, "lifecycle",
                                     student.id, "teach")
            except Refused:
                student.restore(snap0)
                self._journal("teach-refused", student=student_id,
                              teacher=teacher.id)
                raise
            self._journal("taught", student=student_id,
                          teacher=teacher.id, before=before,
                          after=after_taught, control=after_ctrl,
                          alpha=alpha)
            return "taught"
        if after_ctrl < before:
            self._journal("teach-control-kept", student=student_id,
                          teacher=teacher.id, before=before,
                          after=after_ctrl, taught=after_taught,
                          alpha=alpha)
            return "control"
        student.restore(snap0)
        self._journal("teach-held", student=student_id,
                      teacher=teacher.id, before=before,
                      taught=after_taught, control=after_ctrl,
                      alpha=alpha)
        return "held"

    # -- label-blind deployment routing --------------------------------
    def history_for(self, entity_id):
        """Evolutionary-archive accessor (X2): every journaled event
        mentioning this cell or edge id, in seq order. The journal
        already stores lineage, evidence, costs, and verdicts; this
        makes it readable without changing what is stored.
        """
        import json
        out = []
        rows = self.store.read_rows(
            "SELECT body FROM events ORDER BY seq")
        for (body,) in rows:
            try:
                rec = json.loads(body)
            except ValueError:
                continue
            if rec.get("edge") == entity_id or rec.get("net") == entity_id:
                out.append(rec)
        return out

    def deploy_choice(self, regime=None):
        """Pick ONE net using validation evidence only -- never targets.

        Global best held-probe loss, or best within `regime` when the
        deployment context names a regime (observable context, not the
        answer). This is the deployable router; the per-sample oracle
        in emergence()/analyze() is reported separately as an upper
        bound, not as performance.
        """
        if regime is not None and regime in self.regime_probe:
            pool = self.regime_probe[regime]
        else:
            pool = self.probe
        return min(pool, key=pool.get)

    def deploy_routed(self, data, regime=None):
        """MSE of the single label-blind choice on unseen data."""
        nid = self.deploy_choice(regime)
        return self._eval_consult(self.by_id[nid], data)

    def emergence(self, qual):
        from .complement import (complementarity_index, error_report,
                                 pearson)
        masks = {n.id: n.gains() for n in self.nets}
        per_net = {n.id: self._eval_consult(n, qual) for n in self.nets}
        best = min(per_net.values())
        # Oracle upper bound (uses the target to pick the winner):
        # diagnostic only, NEVER reported as deployable performance.
        # Its sender inference is metered on the measurement budget.
        se = 0.0
        oracle_infer = 0
        # Memoize per-net predictions once: same values, same summation
        # order as the inline loops below, without repeat inference.
        _pred = {(n.id, i): n.predict(x) for n in self.nets
                 for i, (x, _) in enumerate(qual)}
        for i, (x, t) in enumerate(qual):
            # Overflow-safe per-sample min: an unmeasurable candidate
            # contributes +inf and loses, instead of aborting emergence.
            best_err = float("inf")
            for n in self.nets:
                try:
                    d = _pred[(n.id, i)] - t
                    for e in self._active_in(n.id):
                        m = e.message(_pred[(e.source, i)])
                        d += e.contribute(x, m)
                    err = d * d
                except OverflowError:
                    err = float("inf")
                if err < best_err:
                    best_err = err
            se += best_err
        for e in self.edges.values():
            if e.state == "active":
                oracle_infer += (len(qual)
                                 * self.by_id[e.source].n_params())
                e.flops += len(qual) * self.by_id[e.source].n_params()
        if oracle_infer:
            try:
                self._measure_spend(oracle_infer, "oracle-infer")
            except Refused:
                pass
        oracle = se / len(qual)
        deploy = self.deploy_routed(qual)
        signed = {}
        for n in self.nets:
            res = []
            for i, (x, t) in enumerate(qual):
                tot = _pred[(n.id, i)] - t
                for e in self._active_in(n.id):
                    m = e.message(_pred[(e.source, i)])
                    tot += e.contribute(x, m)
                res.append(tot)
            signed[n.id] = res
        sq = {k: [v * v for v in vs] for k, vs in signed.items()}
        rep = error_report(signed)
        rep["sq_corr"] = {(a, b): pearson(sq[a], sq[b])
                          for a in sq for b in sq}
        return {"masks": masks, "per_net_mse": per_net,
                "best_solo": best,
                "oracle_bound": oracle,
                "routed_ensemble": oracle,  # legacy key: oracle, not deploy
                "deploy_global": deploy,
                "complementarity": complementarity_index(best, deploy,
                                                        oracle),
                "mean_signed_corr": rep["mean_signed_corr"],
                "mean_sq_corr": sum(v for (a, b), v in rep["sq_corr"].items()
                                    if a != b) / max(1, len(sq) * (len(sq)
                                                                  - 1)),
                "total_flops": sum(n.flops for n in self.nets)
                + sum(e.flops for e in self.edges.values()),
                "measure_flops": self.measure_flops,
                "active_edges": sum(1 for e in self.edges.values()
                                    if e.state == "active")}


def run_arm(arm, train_seeds=(11, 12, 13), tmpdir=None, capacity=2000000):
    """Standalone no-edge arm run used by tests."""
    import tempfile
    from pathlib import Path
    from ..kernel.authority import Authority
    from ..kernel.resources import Budgets
    from ..kernel.store import Store
    d = tmpdir or tempfile.mkdtemp()
    store = Store(str(Path(d) / ("forest-%s.db" % arm)))
    auth = Authority(store)
    bud = Budgets(store)
    if arm == "A":
        bid = bud.create("operator", {"flops": capacity})
        net = TinyNet("mono", 4, 48, 7)
        seasons = Seasons()
        for regime in seasons.schedule():
            for seed in train_seeds:
                train, probe = seasons.train_block(regime, seed)
                snap = net.snapshot()
                before = net.evaluate(probe)["mse"]
                cost = {"flops": 6 * len(train) * net.n_params()}
                hold = bud.hold(bid, "operator", cost, started=True)
                try:
                    net.train(train, 6, 0.05)
                finally:
                    bud.charge(hold, cost)
                if net.evaluate(probe)["mse"] >= before:
                    net.restore(snap)
        return {"nets": [net], "store": store, "flops": net.flops}
    bid = bud.create("operator", {"flops": capacity})
    forest = Forest(store, auth, bud, bid, "operator", arm=arm)
    for regime in forest.seasons.schedule():
        for seed in train_seeds:
            forest.run_cycle(regime, seed)
    return {"forest": forest, "store": store}
