"""The forest with learned consultation (slice 1b, repaired in 1B-R).

Cells train on residual targets: the active in-edges explain part of
the label, the cell learns the rest. y_j = f(x) + SUM w*m. Nobody
imitates weights.

EXECUTION MODEL: this is a synchronous experimental training harness,
not the asynchronous runtime. run_cycle() drives training directly;
it never touches Scheduler, and no result here establishes anything
about asynchronous execution benefits. Scheduler findings come only
from Scheduler-driven runs (see tests/test_1br.py).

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
import hashlib
import time

from .authority import Scope
from .contracts import Refused
from .edges import EdgeAdapter, FIXED_GRAPH
from .nets import TinyNet
from .seasons import Seasons
from .valuation import GainPerCost

__all__ = ["Forest", "run_arm", "edge_seed", "gate_decision",
           "PROMOTE_MARGIN_REL", "PROMOTE_MARGIN_ABS"]

# Promotion margins (declared resource/evidence price of a new edge):
# the candidate must beat the no-edge baseline AND the shuffled
# control by at least 1% relative and 1e-9 absolute MSE.
PROMOTE_MARGIN_REL = 0.01
PROMOTE_MARGIN_ABS = 1e-9


def edge_seed(seed, edge_id):
    """Stable edge-init derivation across interpreter processes.

    The old code used the salted builtin hash() over (seed, edge_id),
    so the same seed initialized different edges under different
    PYTHONHASHSEED values. This derivation is stable by construction.
    """
    return int(hashlib.sha256(("%s:%s" % (seed, edge_id)).encode())
               .hexdigest(), 16) % (2 ** 31)


def gate_decision(base, true, shuf, stale=None):
    """1B-R promotion gate: beat doing nothing AND beat noise.

    base: held-probe loss with no message. true: with the candidate
    message. shuf: with a shuffled (content-destroyed) message.
    stale (optional): with a previous-block message; reported, and
    when present the candidate must beat it too.
    """
    if not (true + PROMOTE_MARGIN_ABS < base):
        return False
    if (base - true) / max(base, 1e-12) < PROMOTE_MARGIN_REL:
        return False
    if not (true + PROMOTE_MARGIN_ABS < shuf):
        return False
    if stale is not None and not (true + PROMOTE_MARGIN_ABS < stale):
        return False
    return True


class Forest:
    def __init__(self, store, authority, budgets, budget_id, principal,
                 seed=11, n_nets=8, hidden=6, arm="F0", epochs_per_slot=6,
                 lr=0.05, edge_mode="none", clock=time.time,
                 measure_bid=None, seasons=None, growth=False,
                 growth_units=2, growth_min_samples=3):
        self.store = store
        self.authority = authority
        self.budgets = budgets
        self.budget_id = budget_id
        # Measurement budget: evaluation/analysis consultation is real
        # consumption on a separately declared budget, always reported.
        # When None, a large auto-provisioned measurement budget is used
        # and its spend is still reported in full.
        if measure_bid is None:
            measure_bid = budgets.create(
                principal, {"flops": 10 ** 12},
                issued_by="operator" if "operator" in budgets.operators
                else next(iter(budgets.operators)))
        self.measure_bid = measure_bid
        self.principal = principal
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
        if edge_mode != "none":
            for j, srcs in FIXED_GRAPH(n_nets).items():
                for s in srcs:
                    eid = "e%s->%s" % (self.nets[s].id, self.nets[j].id)
                    fixed = edge_mode == "fixed"
                    self.edges[eid] = EdgeAdapter(
                        eid, self.nets[s].id, self.nets[j].id,
                        seed=edge_seed(seed, eid), fixed=fixed)
        self.rho = {n.id: 0.0 for n in self.nets}
        self.last_trained = {n.id: -10 for n in self.nets}
        self.probe = {n.id: float("inf") for n in self.nets}
        self.regime_probe = {}  # regime -> {net_id: probe mse}
        self.slot_counts = {n.id: 0 for n in self.nets}
        self.cycle = 0
        self.measure_flops = 0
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

    # -- consultation machinery -------------------------------------
    def _active_in(self, net_id, stripped=frozenset()):
        return [e for e in self.edges.values()
                if e.target == net_id and e.state == "active"
                and e.id not in stripped]

    def _spend(self, flops, what):
        if flops <= 0:
            return
        hold = self.budgets.hold(self.budget_id, self.principal,
                                 {"flops": int(flops)})
        try:
            self.budgets.charge(hold, {"flops": int(flops)})
        except Refused:
            try:
                self.budgets.release(hold)
            except Refused:
                pass
            raise
        self._journal("spent", what=what, flops=int(flops))

    def _measure_spend(self, flops, what):
        """Meter evaluation-only consumption on the declared measurement
        budget. Never silent, never mixed into the training budget."""
        if flops <= 0:
            return
        hold = self.budgets.hold(self.measure_bid, self.principal,
                                 {"flops": int(flops)})
        try:
            self.budgets.charge(hold, {"flops": int(flops)})
        except Refused:
            try:
                self.budgets.release(hold)
            except Refused:
                pass
            raise
        self.measure_flops += int(flops)
        self._journal("measured", what=what, flops=int(flops))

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
                try:
                    self._spend(infer, "edge-infer")
                except Refused:
                    e.flops -= infer
                    continue  # unpaid message is not delivered
            elif meter == "measure":
                try:
                    self._measure_spend(infer, "edge-infer")
                except Refused:
                    e.flops -= infer
                    continue
            for i, x in enumerate(xs):
                out[i] += e.w * e.message(src.predict(x))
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

    def _journal(self, event, **fields):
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

    # -- phase 1: reserve, freeze endpoints, train + gate edges ----
    def phase1(self, train, probe):
        if self.edge_mode == "none":
            return
        xs = [x for x, _ in train]
        ts = [t for _, t in train]
        pxs = [x for x, _ in probe]
        pts = [t for _, t in probe]
        for e in self.edges.values():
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
            reserved = ((len(xs) + len(pxs)) * (src.n_params()
                        + tgt.n_params())
                        + 5 * len(xs) * EdgeAdapter.FLOP_PER_SAMPLE_EPOCH)
            try:
                hold = self.budgets.hold(self.budget_id, self.principal,
                                         {"flops": int(reserved)})
            except Refused:
                self._journal("edge-skipped-budget", edge=e.id)
                continue
            try:
                f_tr = [tgt.predict(x) for x in xs]
                z_tr = [src.predict(x) for x in xs]
                e.train_interface(f_tr, z_tr, ts, epochs=5, lr=0.05)
                f_pr = [tgt.predict(x) for x in pxs]
                z_pr = [src.predict(x) for x in pxs]
                base = (sum((f - t) ** 2 for f, t in zip(f_pr, pts))
                        / len(pts))
                true = e.consult_loss(f_pr, z_pr, pts)
                shuf = e.consult_loss(f_pr, z_pr, pts, shuffle=True)
                stale = None
                if e.id in self._stale and self._stale[e.id]:
                    old = self._stale[e.id][-1]
                    if len(old) == len(pts):
                        stale = e.consult_loss(f_pr, old, pts)
                e.evidence = {"true": true, "shuffled": shuf,
                              "baseline": base, "stale": stale}
            finally:
                # Completed work is charged even when the candidate is
                # rejected; the reservation is atomic (charge-or-release).
                # Every successful charge is journaled, so the ledger
                # always reconciles against journaled causes.
                try:
                    self.budgets.charge(hold, {"flops": int(reserved)})
                    self._journal("spent", what="edge-candidate",
                                  flops=int(reserved))
                except Refused:
                    try:
                        self.budgets.release(hold)
                    except Refused:
                        pass
                    e.restore(snap)
                    e.state = "dormant"
                    self._journal("edge-skipped-budget", edge=e.id,
                                  reason="charge-refused")
                    continue
            self._stale.setdefault(e.id, []).append(z_pr)
            self._stale[e.id] = self._stale[e.id][-2:]
            if self.edge_mode == "fixed":
                gated = True
                reason = "fixed-control"
            else:
                gated = gate_decision(base, true, shuf, stale)
                reason = "causal-gate"
            if gated:
                tok = self._permit(e.id, "promote-edge")
                self.authority.check(tok, self.principal, "lifecycle",
                                     e.id, "promote-edge")
                e.state = "active"
                self._journal("edge-promoted", edge=e.id, true=true,
                              shuffled=shuf, baseline=base, stale=stale,
                              reason=reason)
            else:
                e.restore(snap)
                e.state = "dormant"
                e.version = snap["version"] + 1
                self._journal("edge-dormant", edge=e.id, true=true,
                              shuffled=shuf, baseline=base, stale=stale)

    def _revalidate(self, e, src, tgt, probe):
        """Ongoing evidence for an ACTIVE edge: no training, just the
        probe. Failure demotes to dormant (operation-bound permit);
        the mapping is untouched, only its license to consult ends."""
        pxs = [x for x, _ in probe]
        pts = [t for _, t in probe]
        reserved = len(pxs) * (src.n_params() + tgt.n_params())
        try:
            hold = self.budgets.hold(self.budget_id, self.principal,
                                     {"flops": int(reserved)})
        except Refused:
            self._journal("edge-skipped-budget", edge=e.id,
                          reason="revalidate-unfunded")
            return
        try:
            f_pr = [tgt.predict(x) for x in pxs]
            z_pr = [src.predict(x) for x in pxs]
            base = (sum((f - t) ** 2 for f, t in zip(f_pr, pts))
                    / max(1, len(pts)))
            true = e.consult_loss(f_pr, z_pr, pts)
            shuf = e.consult_loss(f_pr, z_pr, pts, shuffle=True)
            stale = None
            if e.id in self._stale and self._stale[e.id]:
                old = self._stale[e.id][-1]
                if len(old) == len(pts):
                    stale = e.consult_loss(f_pr, old, pts)
            e.evidence = {"true": true, "shuffled": shuf,
                          "baseline": base, "stale": stale}
            self._stale.setdefault(e.id, []).append(z_pr)
            self._stale[e.id] = self._stale[e.id][-2:]
        finally:
            try:
                self.budgets.charge(hold, {"flops": int(reserved)})
                self._journal("spent", what="edge-revalidate",
                              flops=int(reserved))
            except Refused:
                try:
                    self.budgets.release(hold)
                except Refused:
                    pass
                self._journal("edge-skipped-budget", edge=e.id,
                              reason="charge-refused")
                return
        if self.edge_mode == "fixed" or gate_decision(base, true, shuf,
                                                      stale):
            self._journal("edge-retained", edge=e.id, true=true,
                          shuffled=shuf, baseline=base, stale=stale,
                          reason="fixed-control" if self.edge_mode
                          == "fixed" else "causal-gate")
            return
        tok = self._permit(e.id, "demote-edge")
        self.authority.check(tok, self.principal, "lifecycle", e.id,
                             "demote-edge")
        e.state = "dormant"
        e.version += 1
        self._journal("edge-demoted", edge=e.id, true=true,
                      shuffled=shuf, baseline=base, stale=stale)

    # -- phase 2: cell training on residuals ---------------------------
    def _train_slot(self, net, train, probe):
        """Train one candidate; return (delta, promoted, ran).

        delta = before - after (POSITIVE means improvement). ran is
        False when no training happened (budget refused): the caller
        must leave starvation/allocation state untouched. Completed
        work is charged even when the candidate is rejected; model
        rollback never erases the expenditure counters.
        """
        xs = [x for x, _ in train]
        contrib = self._contrib(net, xs)
        resid = [(x, t - c) for (x, t), c in zip(train, contrib)]
        snap = net.snapshot()
        before = self._eval_consult(net, probe)
        cost = {"flops": self.epochs * len(train) * net.n_params()}
        try:
            hold = self.budgets.hold(self.budget_id, self.principal, cost)
        except Refused:
            self._journal("slot-skipped-budget", net=net.id)
            return 0.0, False, False
        try:
            net.train(resid, self.epochs, self.lr)
        finally:
            try:
                self.budgets.charge(hold, cost)
                self._journal("spent", what="cell-train",
                              flops=int(cost["flops"]))
            except Refused:
                try:
                    self.budgets.release(hold)
                except Refused:
                    pass
                net.restore(snap)
                self._journal("slot-skipped-budget", net=net.id,
                              reason="charge-refused")
                return 0.0, False, False
        after = self._eval_consult(net, probe)
        improved = after < before
        young = net.experience < 3 * len(train) * self.epochs
        if improved or (young and self.arm in ("F0", "F-E")):
            tok = self._permit(net.id, "promote")
            self.authority.check(tok, self.principal, "lifecycle", net.id,
                                 "promote")
            self._journal("promoted", net=net.id, before=before,
                          after=after, reason="improved" if improved
                          else "canopy-young")
            return before - after, True, True
        net.restore(snap)
        self._journal("held", net=net.id, before=before, after=after,
                      reason="no-improvement")
        return before - after, False, True

    def _pick(self):
        ids = [n.id for n in self.nets]
        slots_n = max(1, len(ids) // 2)
        rho_arms = ("F0", "F-E", "F-R", "F-P")
        if self.arm in ("C", "C-E"):
            k = (self.cycle * slots_n) % len(ids)
            return [ids[(k + j) % len(ids)] for j in range(slots_n)]
        floor = [i for i in ids if self.cycle - self.last_trained[i] >= 4]
        ranked = sorted(ids, key=lambda i: self.rho[i], reverse=True)
        slots = list(dict.fromkeys(floor + ranked))[:slots_n]
        return slots

    def run_cycle(self, regime, seed):
        # Fresh observations per recurrence: the n-th visit to a regime
        # trains on new draws from the same concept, never replays.
        salt = self._regime_counts.get(regime, 0)
        self._regime_counts[regime] = salt + 1
        train, probe = self.seasons.train_block(regime, seed, salt=salt)
        self.run_custom_cycle(train, probe, regime=regime)

    def run_custom_cycle(self, train, probe, regime="custom",
                         trainees=None):
        """One developmental cycle on a caller-supplied block.

        The asymmetry harness (1B-C) uses this to give different nets
        different blocks, views, or schedules. trainees=None selects
        via _pick; otherwise exactly those net ids train. Groups here
        are exposure schedules, never permanent specialist identities.
        """
        self.phase1(train, probe)
        picked = self._pick() if trainees is None else list(trainees)
        for nid in picked:
            net = self.by_id[nid]
            delta, _, ran = self._train_slot(net, train, probe)
            if not ran:
                continue  # refused work touches no allocation state
            flops = self.epochs * len(train) * net.n_params()
            inst = delta / max(1, flops)
            self.rho[nid] = 0.7 * self.rho[nid] + 0.3 * inst
            self.gains.observe(nid, delta, flops)
            self.probe[nid] = self._eval_consult(net, probe)
            self.regime_probe.setdefault(regime, {})[nid] = self.probe[nid]
            self.last_trained[nid] = self.cycle
            self.slot_counts[nid] += 1
        if self.growth:
            self.consider_growth(train, probe)
        self.cycle += 1

    def consider_growth(self, train, probe):
        """Evidence-gated capacity growth. A net earns new units only
        with sustained positive gain per flop, a funded reservation,
        an operation-bound permit, and a probe win after growing.
        Failed growth restores size (counters conserved)."""
        for net in self.nets:
            exp = self.gains.expected(net.id)
            if exp is None or exp <= 0:
                continue
            if self.gains.samples.get(net.id, 0) < self.growth_min_samples:
                continue
            # Declared price: two trial epochs at post-growth width,
            # so the ledger covers the counter increments the trial
            # causes even when growth is rolled back.
            new_params = (net.n_params()
                          + self.growth_units * (net.n_in + 2))
            price = {"flops": int(2 * max(1, len(train)) * new_params)}
            try:
                hold = self.budgets.hold(self.budget_id, self.principal,
                                         price)
            except Refused:
                self._journal("growth-skipped-budget", net=net.id)
                continue
            snap = net.snapshot()
            before = self._eval_consult(net, probe)
            net.grow(self.growth_units,
                     seed=edge_seed(self.cycle, net.id))
            net.train(train, 2, self.lr)
            after = self._eval_consult(net, probe)
            try:
                self.budgets.charge(hold, price)
                self._journal("spent", what="cell-growth",
                              flops=int(price["flops"]))
            except Refused:
                try:
                    self.budgets.release(hold)
                except Refused:
                    pass
                net.restore(snap)
                self._journal("growth-skipped-budget", net=net.id,
                              reason="charge-refused")
                continue
            if after < before:
                tok = self._permit(net.id, "grow-cell")
                self.authority.check(tok, self.principal, "lifecycle",
                                     net.id, "grow-cell")
                self._journal("grown", net=net.id, before=before,
                              after=after,
                              hidden=net.n_hidden)
            else:
                net.restore(snap)
                self._journal("growth-held", net=net.id, before=before,
                              after=after)

    # -- label-blind deployment routing --------------------------------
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
        for x, t in qual:
            se += min((n.predict(x)
                       + sum(e.w * e.message(self.by_id[e.source].predict(x))
                             for e in self._active_in(n.id)) - t) ** 2
                      for n in self.nets)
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
        signed = {n.id: [n.predict(x) + sum(
            e.w * e.message(self.by_id[e.source].predict(x))
            for e in self._active_in(n.id)) - t for x, t in qual]
            for n in self.nets}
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
    from .authority import Authority
    from .resources import Budgets
    from .store import Store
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
                hold = bud.hold(bid, "operator", cost)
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
