"""Measured-pressure development of a live Forest (docs 80, 99).

Domain-free. Joins the general DevelopmentLoop/Organization (which decide
and trial structural change) to a running Forest (which owns the live
cells). Each development window:

1. Mirror: copy every live forest cell into an Organization, with the
   caller's responsibilities (key -> owner cells).
2. Develop: one DevelopmentLoop.step. Pressures are measured, the cheapest
   operation for the most urgent pressure is trialled budget-matched, and
   at most one change is kept. Rejected trials roll back.
3. Commit: accepted outcomes reach the forest only through the governed
   structural API (structure.spawn_cell / retire_cell); surviving cells
   take the trained weights; responsibilities are returned to the caller.

Compute is reserved before the window and charged after it, kept or
rejected (attempted development is expenditure). A window whose reserve is
refused does not run. Cell ids are identities and never reused.

The caller supplies, never this module:
- ``data(key, tag, n, window)`` -> [(x, y)] learner-visible data for one
  responsibility. It must be deterministic per (key, tag, window) so trial
  before/after comparisons see the same evidence, and must never return
  sealed evaluation data;
- the responsibilities ``owners`` (key -> [cell ids]) at each window.
"""
import copy

from ..cognition.development import DevelopmentLoop
from ..kernel.contracts import Refused
from . import structure
from .nets import TinyNet
from .organization import Organization

__all__ = ["ForestDevelopment"]


class _Meter:
    """Compute actually performed inside one development window."""

    def __init__(self):
        self.total = 0


class _MeteredCell:
    """Mixin for mirror cells: every real flop increment (training,
    evaluation) is reported to the window meter. Construction and
    restore() (copying a parent or rolling back a trial) move the
    counter without doing work, so they are silent."""

    def __init__(self, meter, *args, **kwargs):
        self._meter, self._quiet, self._flops = meter, True, 0
        try:
            super().__init__(*args, **kwargs)
        finally:
            self._quiet = False

    @property
    def flops(self):
        return self._flops

    @flops.setter
    def flops(self, value):
        if not self._quiet and value > self._flops:
            self._meter.total += value - self._flops
        self._flops = value

    def restore(self, snap):
        self._quiet = True
        try:
            super().restore(snap)
        finally:
            self._quiet = False


class _ForestOrganization(Organization):
    """Organization whose new cells take forest-style, never-reused ids
    and whose teacher inference during distillation is metered."""

    def __init__(self, allocate, meter, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._allocate, self._meter = allocate, meter

    def _id(self):
        return self._allocate()

    def _distill_set(self, teacher_id, keys, n, tag):
        before = self.flops
        out = super()._distill_set(teacher_id, keys, n, tag)
        self._meter.total += self.flops - before
        return out


class ForestDevelopment:
    SPAWN_COST = 250
    RETIRE_COST = 250

    def __init__(self, forest, runtime, data, *, budget_fraction=0.05,
                 max_window_flops=2_000_000, train_n=40, train_epochs=2,
                 factory=None, prefix="n", **loop_kwargs):
        if not 0 < budget_fraction <= 1:
            raise ValueError("budget fraction must be in (0, 1]")
        self.forest, self.runtime = forest, runtime
        self._data = data
        self.budget_fraction = budget_fraction
        self.max_window_flops = int(max_window_flops)
        self.train_n, self.train_epochs = train_n, train_epochs
        self.factory = factory or (lambda cid, n_in, h, seed:
                                   TinyNet(cid, n_in, h, seed))
        self.prefix = prefix
        self.highwater = -1
        self.window = None
        loop_kwargs.setdefault("retrain", self._retrain)
        self.loop = DevelopmentLoop(None, self._evaluate, **loop_kwargs)
        self.history = []
        self.flops_charged = 0
        self.flops_unfunded = 0

    # -- identities --------------------------------------------------
    def note_ids(self, ids):
        """Raise the id high-water mark past every id ever used."""
        for cid in ids:
            if isinstance(cid, str) and cid.startswith(self.prefix) \
                    and cid[len(self.prefix):].isdigit():
                self.highwater = max(self.highwater, int(cid[len(self.prefix):]))

    def _allocate(self):
        self.note_ids(n.id for n in self.forest.nets)
        self.highwater += 1
        return "%s%d" % (self.prefix, self.highwater)

    # -- caller data and evaluation ----------------------------------
    def _window_data(self, key, tag, n):
        return self._data(key, tag, n, self.window)

    def _evaluate(self, org, keys=None):
        keys = [k for k in (keys if keys is not None else org.resp)
                if k in org.resp]
        if not keys:
            return 0.0
        return sum(org.error(k, self._window_data(k, "dev-eval", self.loop.probe_n))
                   for k in keys) / len(keys)

    def _retrain(self, org):
        for key in sorted(org.resp):
            batch = self._window_data(key, "dev-train", self.train_n)
            for cid in sorted(org.owners(key)):
                org._train(cid, batch, self.train_epochs, self.loop.lr)

    # -- mirror ------------------------------------------------------
    def _mirror(self, owners, meter):
        f = self.forest
        n_in = f.nets[0].n_in
        base = type(self.factory(f.nets[0].id, n_in, 1, 0))
        metered = type("Metered" + base.__name__, (_MeteredCell, base), {})

        def factory(cid, n_in, n_hidden, seed):
            return metered(meter, cid, n_in, n_hidden, seed)

        org = _ForestOrganization(self._allocate, meter, factory,
                                  self._window_data, n_in)
        for net in f.nets:
            cell = factory(net.id, net.n_in, net.n_hidden, 0)
            cell.restore(net.snapshot())
            org.cells[net.id] = cell
        for key, cells in sorted((owners or {}).items()):
            live = sorted(c for c in cells if c in org.cells)
            if len(live) == 1:
                org._set_resp(key, {"cell": live[0]})
            elif live:
                org._set_resp(key, {"weights": {c: 1.0 for c in live}})
        self.loop.org = org
        if self.loop.memory is not None:
            org.memory = self.loop.memory
        return org

    # -- one window --------------------------------------------------
    def step(self, window, owners):
        """Run one governed development window. Returns a report."""
        f, rt = self.forest, self.runtime
        self.window = window
        report = {"window": window, "ran": False, "entry": None,
                  "spawned": [], "retired": [], "updated": [],
                  "owners": copy.deepcopy(owners), "flops": 0,
                  "refused": None}
        available = int(rt.store.get("budget", f.budget_id)
                        .get("available", {}).get("flops", 0))
        cap = min(self.max_window_flops, int(available * self.budget_fraction))
        if cap <= 0 or len(f.nets) == 0:
            report["refused"] = "no development reserve"
            self.history.append(report)
            return report
        try:
            hold = rt.budgets.hold(f.budget_id, rt.principal, {"flops": cap})
        except Refused as exc:
            report["refused"] = str(exc)
            self.history.append(report)
            return report
        meter = _Meter()
        org = self._mirror(owners, meter)
        try:
            entry = self.loop.step(window)
        except BaseException:
            # Attempted development is expenditure: charge what was
            # measurably consumed, release the rest, and propagate.
            spent = min(meter.total, cap)
            try:
                rt.budgets.charge(hold, {"flops": spent})
            finally:
                try:
                    rt.budgets.release(hold)
                except Refused:
                    pass
            raise
        compute = int(meter.total)
        paid = min(compute, cap)
        rt.budgets.charge(hold, {"flops": paid})
        try:
            rt.budgets.release(hold)
        except Refused:
            pass
        f._journal("spent", what="development", flops=paid)
        report["ran"] = True
        report["entry"] = entry
        report["flops"] = compute
        self.flops_charged += paid
        if compute > cap:
            # Work cannot be pre-empted mid-trial. Charge the excess when
            # the budget allows; otherwise record it as unfunded, and in
            # both cases shrink the next window's probe effort.
            excess = compute - cap
            try:
                extra = rt.budgets.hold(f.budget_id, rt.principal, {"flops": excess})
                rt.budgets.charge(extra, {"flops": excess})
                f._journal("spent", what="development", flops=excess)
                self.flops_charged += excess
            except Refused:
                self.flops_unfunded += excess
                report["refused"] = "overrun unfunded"
            f._journal("development-overrun", window=window,
                       compute=compute, reserved=cap)
            self.loop.probe_n = max(10, self.loop.probe_n // 2)
        self._commit(org, report)
        self.history.append(report)
        del self.history[:-50]
        return report

    def _commit(self, org, report):
        f, rt = self.forest, self.runtime
        cycle = f.cycle
        parents = {r["child"]: r.get("parent") for r in org.lineage}
        reasons = {r["child"]: r.get("op", "development") for r in org.lineage}
        for cid in sorted(set(org.cells) - set(f.by_id)):
            child = self.factory(cid, org.cells[cid].n_in,
                                 org.cells[cid].n_hidden, 0)
            child.restore(org.cells[cid].snapshot())
            parent = parents.get(cid)
            structure.spawn_cell(
                rt.store, rt.budgets, rt.authority, rt.principal, f.budget_id,
                f, child, parent if parent in f.by_id else None, cycle,
                "development:" + reasons.get(cid, "spawn"), cost=self.SPAWN_COST)
            report["spawned"].append(cid)
        for cid in sorted(set(f.by_id) - set(org.cells)):
            if len(f.nets) <= 1:
                break
            structure.retire_cell(
                rt.store, rt.budgets, rt.authority, rt.principal, f.budget_id,
                f, cid, "development:" + str((report["entry"] or {}).get("kept")),
                cost=self.RETIRE_COST)
            report["retired"].append(cid)
        for cid, cell in org.cells.items():
            net = f.by_id.get(cid)
            if net is None or cid in report["spawned"]:
                continue
            snap = cell.snapshot()
            if snap != net.snapshot():
                net.restore(snap)
                report["updated"].append(cid)
        report["owners"] = {k: sorted(org.owners(k)) for k in sorted(org.resp)
                            if org.owners(k) <= set(f.by_id)}
        self.note_ids(org.cells)

    # -- persistence -------------------------------------------------
    def snapshot_state(self):
        loop = self.loop
        return copy.deepcopy({
            "version": 1, "highwater": self.highwater,
            "streak": [[list(k), v] for k, v in loop.streak.items()],
            "trial_rel": [[list(k), v] for k, v in loop.trial_rel.items()],
            "last_err": loop.last_err, "probe_n": loop.probe_n,
            "flops_charged": self.flops_charged,
            "flops_unfunded": self.flops_unfunded,
            "history": self.history[-20:]})

    def restore_state(self, state):
        if state.get("version") != 1:
            raise Refused("unsupported forest development state")
        loop = self.loop
        self.highwater = int(state["highwater"])
        loop.streak = {tuple(k): v for k, v in state["streak"]}
        loop.trial_rel = {tuple(k): v for k, v in state["trial_rel"]}
        loop.last_err = dict(state["last_err"])
        loop.probe_n = int(state["probe_n"])
        self.flops_charged = int(state["flops_charged"])
        self.flops_unfunded = int(state["flops_unfunded"])
        self.history = copy.deepcopy(state["history"])

