"""The forest with learned consultation (slice 1b).

Cells train on residual targets: the active in-edges explain part of
the label, the cell learns the rest. y_j = f(x) + SUM w*m. Nobody
imitates weights.

Per block, phase 1 freezes both endpoints and trains each proposed
edge's (a, b, w); promotion needs the causal gate (true message beats
shuffled message on held probe) plus an authority permit. Phase 2 is
ordinary cell training with active edges consulting. Messages are
computed fresh each slot and metered as sender inference flops —
communication is a resource, charged to the same budget. Budget
exhaustion skips the slot (journaled), never crashes the run.

Arm behavior: C/F0 ignore edges; C-E/F-E learn them; F-R uses fixed
random projections (interface w still learns); F-P has no edges but
wider nets as the capacity control.
"""
import time

from .authority import Scope
from .contracts import Refused
from .edges import EdgeAdapter, FIXED_GRAPH
from .nets import TinyNet
from .seasons import Seasons

__all__ = ["Forest", "run_arm"]


class Forest:
    def __init__(self, store, authority, budgets, budget_id, principal,
                 seed=11, n_nets=8, hidden=6, arm="F0", epochs_per_slot=6,
                 lr=0.05, edge_mode="none", clock=time.time):
        self.store = store
        self.authority = authority
        self.budgets = budgets
        self.budget_id = budget_id
        self.principal = principal
        self.arm = arm
        self.epochs = epochs_per_slot
        self.lr = lr
        self.clock = clock
        self.edge_mode = edge_mode
        self.seasons = Seasons()
        self.nets = [TinyNet("n%d" % i, 4, hidden, seed * 100 + i)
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
                        seed=hash((seed, eid)) % (2 ** 31), fixed=fixed)
        self.rho = {n.id: 0.0 for n in self.nets}
        self.last_trained = {n.id: -10 for n in self.nets}
        self.probe = {n.id: float("inf") for n in self.nets}
        self.slot_counts = {n.id: 0 for n in self.nets}
        self.cycle = 0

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
            raise
        self._journal("spent", what=what, flops=int(flops))

    def _contrib(self, net, xs, stripped=frozenset(), meter=True):
        """SUM w*m over active in-edges. Sender inference is metered
        communication cost."""
        out = [0.0] * len(xs)
        for e in self._active_in(net.id, stripped):
            src = self.by_id[e.source]
            if meter:
                try:
                    self._spend(len(xs) * src.n_params(), "edge-infer")
                except Refused:
                    continue  # unpaid message is not delivered
            for i, x in enumerate(xs):
                out[i] += e.w * e.message(src.predict(x))
            e.sends += len(xs)
        return out

    def _eval_consult(self, net, data, stripped=frozenset()):
        xs = [x for x, _ in data]
        c = self._contrib(net, xs, stripped, meter=False)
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

    # -- phase 1: freeze endpoints, train + gate edges ----------------
    def phase1(self, train, probe):
        if self.edge_mode == "none":
            return
        xs = [x for x, _ in train]
        ts = [t for _, t in train]
        pxs = [x for x, _ in probe]
        pts = [t for _, t in probe]
        for e in self.edges.values():
            if e.state not in ("proposed", "dormant"):
                continue
            snap = e.snapshot()
            src, tgt = self.by_id[e.source], self.by_id[e.target]
            try:
                self._spend((len(xs) + len(pxs)) * (src.n_params()
                             + tgt.n_params()), "edge-probe-infer")
            except Refused:
                self._journal("edge-skipped-budget", edge=e.id)
                continue
            f_tr = [tgt.predict(x) for x in xs]
            z_tr = [src.predict(x) for x in xs]
            e.train_interface(f_tr, z_tr, ts, epochs=5, lr=0.05)
            try:
                self._spend(e.flops - snap["flops"], "edge-train")
            except Refused:
                pass
            f_pr = [tgt.predict(x) for x in pxs]
            z_pr = [src.predict(x) for x in pxs]
            base = sum((f - t) ** 2 for f, t in zip(f_pr, pts)) / len(pts)
            true = e.consult_loss(f_pr, z_pr, pts)
            shuf = e.consult_loss(f_pr, z_pr, pts, shuffle=True)
            e.evidence = {"true": true, "shuffled": shuf, "baseline": base}
            if self.edge_mode == "fixed" or true < shuf:
                tok = self._permit(e.id, "promote-edge")
                self.authority.check(tok, self.principal, "lifecycle", e.id)
                e.state = "active"
                self._journal("edge-promoted", edge=e.id, true=true,
                              shuffled=shuf, baseline=base,
                              reason="fixed-control" if self.edge_mode
                              == "fixed" else "causal-gate")
            else:
                e.restore(snap)
                e.state = "dormant"
                e.version = snap["version"] + 1
                self._journal("edge-dormant", edge=e.id, true=true,
                              shuffled=shuf, baseline=base)

    # -- phase 2: cell training on residuals ---------------------------
    def _train_slot(self, net, train, probe):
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
            return 0.0, False
        try:
            net.train(resid, self.epochs, self.lr)
        finally:
            self.budgets.charge(hold, cost)
        after = self._eval_consult(net, probe)
        improved = after < before
        young = net.experience < 3 * len(train) * self.epochs
        if improved or (young and self.arm in ("F0", "F-E")):
            tok = self._permit(net.id, "promote")
            self.authority.check(tok, self.principal, "lifecycle", net.id)
            self._journal("promoted", net=net.id, before=before,
                          after=after, reason="improved" if improved
                          else "canopy-young")
            return after - before, True
        net.restore(snap)
        self._journal("held", net=net.id, before=before, after=after,
                      reason="no-improvement")
        return after - before, False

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
        train, probe = self.seasons.train_block(regime, seed)
        self.phase1(train, probe)
        for nid in self._pick():
            net = self.by_id[nid]
            delta, _ = self._train_slot(net, train, probe)
            flops = self.epochs * len(train) * net.n_params()
            inst = delta / max(1, flops)
            self.rho[nid] = 0.7 * self.rho[nid] + 0.3 * inst
            self.probe[nid] = self._eval_consult(net, probe)
            self.last_trained[nid] = self.cycle
            self.slot_counts[nid] += 1
        self.cycle += 1

    def emergence(self, qual):
        masks = {n.id: n.gains() for n in self.nets}
        per_net = {n.id: self._eval_consult(n, qual) for n in self.nets}
        best = min(per_net.values())
        se = 0.0
        for x, t in qual:
            se += min((n.predict(x)
                       + sum(e.w * e.message(self.by_id[e.source].predict(x))
                             for e in self._active_in(n.id)) - t) ** 2
                      for n in self.nets)
        return {"masks": masks, "per_net_mse": per_net,
                "best_solo": best, "routed_ensemble": se / len(qual),
                "total_flops": sum(n.flops for n in self.nets)
                + sum(e.flops for e in self.edges.values()),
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
