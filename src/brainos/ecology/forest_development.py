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
refused does not run. Inside the window every metered operation is admitted
against the reserve BEFORE it runs (doc 128, item 0.1): an operation the
reserve cannot pay for is never started, the window stops, its trial rolls
back and nothing is promoted. Promotion itself is one transition (item
0.3): its whole structural cost is checked first, every registry write and
charge lands in one store transaction, and a failure part-way restores the
forest's in-memory registries and keeps the attempted cost.
Cell ids are identities and never reused.

The caller supplies, never this module:
- ``data(key, tag, n, window)`` -> [(x, y)] learner-visible data for one
  responsibility. It must be deterministic per (key, tag, window) so trial
  before/after comparisons see the same evidence, and must never return
  sealed evaluation data;
- the responsibilities ``owners`` (key -> [cell ids]) at each window.
"""
import copy

from ..cognition.development import DevelopmentLoop
from ..kernel.contracts import Refused, digest
from . import structure
from .nets import TinyNet
from .organization import Organization
from .population_state import snapshot as _registries, restore as _restore_registries

__all__ = ["ForestDevelopment", "WindowExhausted"]


class WindowExhausted(Refused):
    """The window's reserve cannot pay for the next operation."""


class _Meter:
    """Compute performed inside one development window, with admission.

    admit(cost) is called before an operation runs and refuses one the
    remaining reserve cannot cover. Increments that were not admitted
    (a cell type whose work this module cannot price in advance) are still
    counted, and crossing the cap stops the window at that operation."""

    def __init__(self, cap=None):
        self.total = 0
        self.cap = cap

    def admit(self, cost):
        if self.cap is not None and self.total + int(cost) > self.cap:
            raise WindowExhausted(
                "development reserve exhausted: %d spent, %d needed, cap %d"
                % (self.total, int(cost), self.cap))

    def add(self, amount):
        self.total += amount
        if self.cap is not None and self.total > self.cap:
            raise WindowExhausted(
                "development reserve overrun by unadmitted work: %d > %d"
                % (self.total, self.cap))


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
        grew = value - self._flops
        self._flops = value
        if not self._quiet and grew > 0:
            self._meter.add(grew)

    # Preflight admission for the work whose price is known in advance
    # (the same formulas TinyNet records afterwards).
    def train(self, data, epochs, lr, *args, **kwargs):
        return self._priced(epochs * len(data) * self.n_params(),
                            super().train, data, epochs, lr, *args, **kwargs)

    def loss_gradient(self, data):
        return self._priced(len(data) * self.n_params(), super().loss_gradient, data)

    def _priced(self, cost, operation, *args, **kwargs):
        if self._quiet:
            return operation(*args, **kwargs)
        self._meter.admit(cost)
        self._meter.add(cost)
        before = self._flops
        self._quiet = True
        try:
            return operation(*args, **kwargs)
        finally:
            self._quiet = False
            # A partial attempt may raise before TinyNet updates its counter.
            # Its admitted price remains paid; normal completion is not twice
            # counted when the learner reports the same native cost.
            self._flops = max(self._flops, before + cost)
            extra = self._flops - before - cost
            if extra > 0:
                self._meter.add(extra)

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
        t = self.cells[teacher_id]
        per = t.n_in * t.n_hidden + 2 * t.n_hidden + 1
        inputs = [x for k in keys for x, _ in self.data(k, tag, n)]
        cost = len(inputs) * per
        self._meter.admit(cost)
        self._meter.add(cost)
        self.flops += cost
        return [(x, t.predict(x)) for x in inputs]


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
        self.needs = []

    def note_need(self, target, context, cycle, *, source, evidence):
        """Bounded observation handoff, never a structural instruction."""
        if (target not in self.forest.by_id or type(cycle) is not int or cycle < 0
                or any(not isinstance(v, str) or not v or len(v) > 256
                       for v in (context, source)) or not isinstance(evidence, dict)):
            raise Refused('scoped developmental need observation required')
        identity = digest([target, context, source])
        digest(evidence)  # finite JSON data only; never executable evaluators
        previous = next((r for r in self.needs if r['id'] == identity), None)
        if previous is not None and cycle <= previous['cycle']:
            return copy.deepcopy(previous)
        record = dict(id=identity, target=target, context=context, cycle=cycle,
                      source=source, evidence=copy.deepcopy(evidence),
                      competence_version=self.forest.by_id[target].competence_version(),
                      status='awaiting-diagnosis', reason=None)
        self.needs = [r for r in self.needs if r['id'] != identity]
        self.needs.append(record)
        del self.needs[:-64]
        return copy.deepcopy(record)

    def _finish_needs(self, report):
        measured = ((report.get('entry') or {}).get('needs') or [])
        for observation in self.needs:
            if observation['status'] not in {'awaiting-diagnosis', 'blocked'}:
                continue
            if observation['target'] not in self.forest.by_id:
                observation.update(status='invalidated', reason='participant no longer live')
            else:
                diagnosis = (report.get('entry') or {}).get('diagnosis')
                if diagnosis and (diagnosis['kind'] != 'cell' or
                                  observation['target'] not in diagnosis['targets']):
                    continue
                if report['refused']:
                    observation.update(status='blocked', reason=report['refused'])
                    continue
                if not report.get('ran'):
                    continue
                reproduced = [n['id'] for n in measured
                              if n['target'] == observation['target']]
                if observation['source'].startswith('health:') and not reproduced:
                    observation.update(status='awaiting-diagnosis',
                                       reason='sampled diagnostic supplied no causal candidates')
                    continue
                observation.update(status='evaluated' if reproduced else 'not-reproduced',
                                   reason=None, measured_needs=reproduced)
        report['needs'] = copy.deepcopy(self.needs)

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
                  "refused": None, "stage": "admission"}
        available = int(rt.store.get("budget", f.budget_id)
                        .get("available", {}).get("flops", 0))
        cap = min(self.max_window_flops, int(available * self.budget_fraction))
        if cap <= 0 or len(f.nets) == 0:
            report["refused"] = "no development reserve"
            self._finish_needs(report)
            self.history.append(report)
            return report
        try:
            hold = rt.budgets.hold(f.budget_id, rt.principal, {"flops": cap},
                                  started=True)
        except Refused as exc:
            report["refused"] = str(exc)
            self._finish_needs(report)
            self.history.append(report)
            return report
        meter = _Meter(cap)
        self.loop.current_entry = None
        report['stage'] = 'diagnosis'
        try:
            org = self._mirror(owners, meter)
            entry = self.loop.step(window)
        except WindowExhausted as exc:
            # Stopped before (or, for unadmitted work, at) the operation
            # the reserve could not pay for. The trial in flight rolled
            # back inside Organization.trial; the mirror is discarded and
            # nothing is promoted.
            self._settle(hold, meter.total, cap, window)
            report.update(ran=True, flops=int(meter.total),
                          refused="development reserve exhausted")
            report["detail"] = str(exc)
            report['entry'] = copy.deepcopy(self.loop.current_entry)
            if report['entry']:
                report['stage'] = report['entry'].get('stage', 'diagnosis')
                report['entry']['kept'] = None
                diagnosis = report['entry'].get('diagnosis')
                if diagnosis and diagnosis['status'] == 'running':
                    diagnosis['status'] = 'interrupted'
            self._finish_needs(report)
            self.loop.probe_n = max(10, self.loop.probe_n // 2)
            self.history.append(report)
            del self.history[:-50]
            return report
        except BaseException:
            # Attempted development is expenditure: charge what was
            # measurably consumed, release the rest, and propagate.
            self._settle(hold, meter.total, cap, window)
            raise
        compute = int(meter.total)
        self._settle(hold, compute, cap, window)
        report["ran"] = True
        report["entry"] = entry
        report["flops"] = compute
        report['stage'] = 'promotion'
        self._commit(org, report)
        for opportunity in entry.get('opportunities', []):
            if opportunity['status'] == 'trial-accepted':
                opportunity.update(status='publication-blocked' if report['refused'] else 'adopted',
                                   reason=report['refused'])
        if report['refused'] and entry.get('kept'):
            entry['trial_kept'], entry['kept'] = entry['kept'], None
        report['stage'] = 'complete' if not report['refused'] else 'promotion'
        self._finish_needs(report)
        self.history.append(report)
        del self.history[:-50]
        return report

    def _settle(self, hold, compute, cap, window):
        """Charge the window's compute against its hold and release the
        rest. Admission keeps compute <= cap; anything above it can only
        come from unadmitted work, is recorded as unfunded, and the
        window that produced it has already stopped without promotion."""
        f, rt = self.forest, self.runtime
        compute = int(compute)
        paid = min(compute, cap)
        charged = 0
        charge_error = None
        try:
            if paid > 0:
                try:
                    rt.budgets.charge(hold, {"flops": paid})
                    charged = paid
                except BaseException as exc:
                    charge_error = exc
                    # A wrapper may throw either before or after charge
                    # commits. Inspect the existing holding before retrying
                    # only its missing amount; never charge twice blindly.
                    remaining = rt.store.get("holding", hold)["remaining"].get("flops", 0)
                    charged = min(paid, cap - remaining)
                    if charged < paid:
                        try:
                            rt.budgets.charge(hold, {"flops": paid - charged})
                        except BaseException as retry_error:
                            exc.add_note("Settlement retry: " + type(retry_error).__name__)
                        remaining = rt.store.get("holding", hold)["remaining"].get("flops", 0)
                        charged = min(paid, cap - remaining)
        finally:
            try:
                rt.budgets.release(hold)
            except Refused:
                pass
        self.flops_charged += charged
        if charged > 0:
            f._journal("spent", what="development", flops=charged)
        if compute > charged:
            self.flops_unfunded += compute - charged
            f._journal("development-overrun", window=window,
                       compute=compute, reserved=cap, charged=charged)
        if charge_error is not None:
            # Even a reconciled transient failure aborts promotion. Persistent
            # storage failure cannot be made paid by assertion: any known
            # shortfall remains explicit above and must not yield a commit.
            raise charge_error

    def _commit(self, org, report):
        """Promote the window's accepted organization as ONE transition.

        Preflight (no mutation): every spawn id is new, every retired id is
        registered, at least one cell survives, and the budget can pay the
        whole structural cost. Then all spawns and retirements, their
        charges and journal records run inside one store transaction while
        the forest's in-memory registries are snapshotted. If any step
        fails, the store rolls back as a unit, the registries are restored,
        and the attempted structural cost is charged separately: a refused
        or failed promotion changes no structure and still keeps its
        expenditure. Surviving weights move last, after every governed
        step has succeeded."""
        f, rt = self.forest, self.runtime
        cycle = f.cycle
        parents = {r["child"]: r.get("parent") for r in org.lineage}
        reasons = {r["child"]: r.get("op", "development") for r in org.lineage}
        spawns = sorted(set(org.cells) - set(f.by_id))
        retires = sorted(set(f.by_id) - set(org.cells))
        cost = self.SPAWN_COST * len(spawns) + self.RETIRE_COST * len(retires)
        problem = None
        if len(f.nets) + len(spawns) - len(retires) < 1:
            problem = "promotion would leave no cell"
        elif cost > 0:
            available = int(rt.store.get("budget", f.budget_id)
                            .get("available", {}).get("flops", 0))
            if available < cost:
                problem = "promotion cost %d exceeds available %d" % (
                    cost, available)
        if problem is not None:
            report["refused"] = "promotion refused: " + problem
            f._journal("development-promotion-refused", window=report["window"],
                       reason=problem, spawned=spawns, retired=retires)
            report["owners"] = {k: v for k, v in report["owners"].items()
                                if set(v) <= set(f.by_id)}
            return
        saved = _registries(f)
        # Reserve the whole plan before any mutation. The hold survives a
        # failed promotion transaction so attempted work can still be paid.
        try:
            plan_hold = (rt.budgets.hold(f.budget_id, rt.principal, {"flops": cost},
                                         started=True)
                         if cost else None)
        except Refused as exc:
            report["refused"] = "promotion refused: " + str(exc)
            return
        attempted = 0
        updated = []
        next_owners = None
        try:
            with rt.store.transaction():
                for cid in spawns:
                    child = self.factory(cid, org.cells[cid].n_in,
                                         org.cells[cid].n_hidden, 0)
                    child.restore(org.cells[cid].snapshot())
                    parent = parents.get(cid)
                    attempted += self.SPAWN_COST
                    structure.spawn_cell(
                        rt.store, rt.budgets, rt.authority, rt.principal,
                        f.budget_id, f, child,
                        parent if parent in f.by_id else None, cycle,
                        "development:" + reasons.get(cid, "spawn"),
                        cost=0)
                    rt.store.event("spent", what="cell-spawn", flops=self.SPAWN_COST)
                for cid in retires:
                    attempted += self.RETIRE_COST
                    structure.retire_cell(
                        rt.store, rt.budgets, rt.authority, rt.principal,
                        f.budget_id, f, cid, "development:"
                        + str((report["entry"] or {}).get("kept")),
                        cost=0)
                    rt.store.event("spent", what="cell-retire", flops=self.RETIRE_COST)
                # Weight and responsibility preparation belong to the same
                # promotion boundary as membership, not an unprotected tail.
                for cid, cell in org.cells.items():
                    net = f.by_id.get(cid)
                    if net is None or cid in spawns:
                        continue
                    snap = cell.snapshot()
                    if snap != net.snapshot():
                        net.restore(snap)
                        updated.append(cid)
                next_owners = {k: sorted(org.owners(k)) for k in sorted(org.resp)
                               if org.owners(k) <= set(f.by_id)}
                if plan_hold is not None:
                    rt.budgets.charge(plan_hold, {"flops": cost})
        except BaseException as exc:
            _restore_registries(f, saved)
            if plan_hold is not None:
                try:
                    if attempted:
                        rt.budgets.charge(plan_hold, {"flops": attempted})
                        f._journal("spent", what="development-promotion-aborted",
                                   flops=attempted)
                    f._journal("development-promotion-aborted", window=report["window"],
                               attempted=attempted, error=type(exc).__name__)
                finally:
                    try:
                        rt.budgets.release(plan_hold)
                    except Refused:
                        pass
            raise
        report["spawned"].extend(spawns)
        report["retired"].extend(retires)
        report["updated"].extend(updated)
        report["owners"] = next_owners
        self.note_ids(org.cells)

    # -- persistence -------------------------------------------------
    def snapshot_state(self):
        loop = self.loop
        return copy.deepcopy({
            "version": 1, "highwater": self.highwater,
            "streak": [[list(k), v] for k, v in loop.streak.items()],
            "trial_rel": [[list(k), v] for k, v in loop.trial_rel.items()],
            "last_err": loop.last_err, "probe_n": loop.probe_n,
            "diagnosis_cursor": loop.diagnosis_cursor,
            "flops_charged": self.flops_charged,
            "flops_unfunded": self.flops_unfunded,
            "needs": self.needs,
            "trial_costs": [[list(k), v] for k, v in loop.trial_costs.items()],
            "trial_cost": loop._trial_cost,
            "history": self.history[-20:]})

    def restore_state(self, state):
        if state.get("version") != 1:
            raise Refused("unsupported forest development state")
        loop = self.loop
        self.highwater = int(state["highwater"])
        loop.streak = {tuple(k): v for k, v in state["streak"]}
        loop.trial_rel = {tuple(k): v for k, v in state["trial_rel"]}
        loop.last_err = dict(state["last_err"])
        loop.diagnosis_cursor = int(state.get('diagnosis_cursor', 0))
        loop.probe_n = int(state["probe_n"])
        self.flops_charged = int(state["flops_charged"])
        self.flops_unfunded = int(state["flops_unfunded"])
        self.needs = copy.deepcopy(state.get('needs', []))[-64:]
        loop.trial_costs = {tuple(k): v for k, v in state.get('trial_costs', [])}
        loop._trial_cost = state.get('trial_cost')
        self.history = copy.deepcopy(state["history"])
