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
import math

from ..cognition.development import DevelopmentLoop
from ..kernel.contracts import Refused, digest
from . import structure
from .nets import TinyNet
from .organization import Organization
from .population_state import snapshot as _registries, restore as _restore_registries

__all__ = ["ForestDevelopment", "WindowExhausted"]


class WindowExhausted(Refused):
    """The window's reserve cannot pay for the next operation."""


class ArmExhausted(Refused):
    """A candidate cannot start its next operation under its common ceiling."""


class _Meter:
    """Compute performed inside one development window, with admission.

    admit(cost) is called before an operation runs and refuses one the
    remaining reserve cannot cover. Increments that were not admitted
    (a cell type whose work this module cannot price in advance) are still
    counted, and crossing the cap stops the window at that operation."""

    def __init__(self, cap=None):
        self.total = 0
        self.cap = cap
        self.arm_end = None
        self.predictions = False

    def admit(self, cost):
        if self.arm_end is not None and self.total + int(cost) > self.arm_end:
            raise ArmExhausted("candidate compute ceiling exhausted")
        if self.cap is not None and self.total + int(cost) > self.cap:
            raise WindowExhausted(
                "development reserve exhausted: %d spent, %d needed, cap %d"
                % (self.total, int(cost), self.cap))

    def add(self, amount):
        self.total += amount
        if self.arm_end is not None and self.total > self.arm_end:
            raise WindowExhausted("unadmitted candidate work exceeded its ceiling")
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

    def predict(self, x):
        if not self._meter.predictions or self._quiet:
            return super().predict(x)
        return self._priced(self.n_params(), super().predict, x)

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
        per = (t.n_params() if self._meter.predictions or getattr(t, "dense", None) is not None or getattr(t, "blocks", [])
               else t.n_in * t.n_hidden + 2 * t.n_hidden + 1)
        inputs = [x for k in keys for x, _ in self.data(k, tag, n)]
        cost = len(inputs) * per
        self._meter.admit(cost)
        self._meter.add(cost)
        self.flops += cost
        quiet = t._quiet
        t._quiet = True  # teacher inference was admitted above, once
        try:
            return [(x, t.predict(x)) for x in inputs]
        finally:
            t._quiet = quiet


class ForestDevelopment:
    SPAWN_COST = 250
    RETIRE_COST = 250

    def __init__(self, forest, runtime, data, *, budget_fraction=0.05,
                 max_window_flops=2_000_000, train_n=40, train_epochs=2,
                 factory=None, prefix="n", comparative=False, arm_flops=40_000,
                 cost_weight=.01, execution_horizon=100, maintenance_weight=1.0,
                 **loop_kwargs):
        if not 0 < budget_fraction <= 1:
            raise ValueError("budget fraction must be in (0, 1]")
        if type(arm_flops) is not int or arm_flops < 1:
            raise ValueError("arm_flops must be a positive integer")
        if any(not math.isfinite(v) or v < 0 for v in
               (cost_weight, execution_horizon, maintenance_weight)):
            raise ValueError("comparison cost policy must be finite and nonnegative")
        self.comparative = bool(comparative)
        self.arm_flops = arm_flops
        self.cost_weight = cost_weight
        self.execution_horizon = execution_horizon
        self.maintenance_weight = maintenance_weight
        self.saved_delegations = {}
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
        if self.comparative:
            self.loop.compare = self._compare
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
        org.delegations = {k: copy.deepcopy(v) for k, v in self.saved_delegations.items()
                           if k in org.resp and self._valid_responsibility(v[0], org.cells)}
        org.expire_delegations(self.window)
        self.loop.org = org
        if self.loop.memory is not None:
            org.memory = self.loop.memory
        return org

    @staticmethod
    def _valid_responsibility(record, cells):
        return Organization._record_owners(record) <= set(cells)

    def comparison_policy(self):
        return dict(enabled=self.comparative, arm_flops=self.arm_flops,
                    cost_weight=self.cost_weight, execution_horizon=self.execution_horizon,
                    maintenance_weight=self.maintenance_weight,
                    topology="bottleneck" in self.loop.responses["saturation"],
                    unit="native parameter-sample compute", lifetime_qualified=False)

    def _restore_comparison_policy(self, policy):
        if (type(policy.get("arm_flops")) is not int or policy["arm_flops"] < 1
                or any(not isinstance(policy.get(k), (int, float))
                       or not math.isfinite(policy[k]) or policy[k] < 0 for k in
                       ("cost_weight", "execution_horizon", "maintenance_weight"))):
            raise Refused("invalid comparison policy in checkpoint")
        self.comparative = bool(policy["enabled"])
        for key in ("arm_flops", "cost_weight", "execution_horizon", "maintenance_weight"):
            setattr(self, key, policy[key])
        from ..cognition.development import PRESSURES
        self.loop.responses = dict(PRESSURES)
        if policy.get("topology"):
            self.loop.responses["saturation"] = (
                "grow", "bottleneck", "deepen", "branch", "flatten", "shrink", "mutate")
        self.loop.compare = self._compare if self.comparative else None

    def expire_delegations(self, window, owners):
        """Restore prior valid owners even when new development cannot be funded."""
        expired = {k: rec for k, rec in self.saved_delegations.items() if window >= rec[1]}
        if not expired:
            return owners
        updated = copy.deepcopy(owners)
        with self.runtime.store.transaction():
            for key, (previous, _) in expired.items():
                if key in updated and self._valid_responsibility(previous, self.forest.by_id):
                    token = self.forest._permit(key, "expire-delegation")
                    self.runtime.authority.check(token, self.runtime.principal,
                                                 "lifecycle", key, "expire-delegation")
                    updated[key] = sorted(Organization._record_owners(previous))
                    self.runtime.store.event("responsibility-delegation-expired", key=key,
                                             window=window, owners=updated[key], permit=token)
                    self.runtime.authority.revoke(token)
        self.saved_delegations = {k: v for k, v in self.saved_delegations.items() if k not in expired}
        return updated

    def _projection(self, org, keys, original_ids):
        inference = sum(sum(org.cells[c].n_params() for c in org.owners(k))
                        + 16 * max(0, len(org.owners(k))-1) for k in keys) / max(1, len(keys))
        parameters = sum(n.n_params() for n in org.cells.values())
        structural = (self.SPAWN_COST * len(set(org.cells)-original_ids)
                      + self.RETIRE_COST * len(original_ids-set(org.cells)))
        return dict(execution_flops=self.execution_horizon * inference,
                    maintenance_units=self.maintenance_weight * parameters,
                    promotion_flops=structural)

    def _score(self, org, keys, tag, n):
        # Communication has a declared small per-query price in addition to peer inference.
        overhead = sum(16 * max(0, len(org.owners(k))-1)
                       * len(self._window_data(k, tag, n)) for k in keys)
        org._meter.admit(overhead)
        org._meter.add(overhead)
        samples = {k: self._window_data(k, tag, n) for k in keys}
        if any(not block for block in samples.values()):
            raise Refused("nonempty comparison probes required")
        self._last_score_by_key = {k: org.error(k, block) for k, block in samples.items()}
        return sum(self._last_score_by_key.values()) / len(keys)

    def _score_cost(self, org, keys, tag, n):
        return sum((sum(org.cells[c].n_params() for c in org.owners(k))
                    + 16 * max(0, len(org.owners(k))-1))
                   * len(self._window_data(k, tag, n)) for k in keys)

    def _fit_envelope(self, org, keys, score_cost):
        meter = org._meter
        work = [(cid, sample) for k in keys for cid in sorted(org.owners(k))
                for sample in self._window_data(k, "dev-train", self.train_n)]
        if not work:
            return
        index = 0
        while True:
            cid, sample = work[index % len(work)]
            if meter.total + org.cells[cid].n_params() + score_cost > meter.arm_end:
                break
            org._train(cid, [sample], 1, self.loop.lr)
            index += 1

    def _compare(self, entry, pressures, window):
        loop, org = self.loop, self.loop.org
        need = next(((p, t, d) for p, t, d in pressures
                     if p in ("saturation", "interference")
                     and loop.streak.get((p, str(t)), 0) >= loop.persist), None)
        if need is None:
            return False
        pressure, target, detail = need
        keys = org.keys_of(target)
        original, original_ids = org.state(), set(org.cells)
        alternatives = [("continue", lambda o: None, None)]
        if "bottleneck" in loop.responses["saturation"]:
            for op in ("grow", "bottleneck", "deepen", "branch", "shrink", "flatten"):
                fn = loop._apply_fn(op, target, detail)
                alternatives.append((op, fn, None if fn else "topology not applicable"))
        peers = sorted(c for c in org.cells if c != target and c not in org.quarantined)
        # Rotate a bounded peer panel without inspecting held-out evidence for free.
        peers = (peers[window % len(peers):] + peers[:window % len(peers)])[:2] if peers else []
        if not peers:
            alternatives += [("consult", None, "no available external peer"),
                             ("delegate", None, "no available external peer")]
        for peer in peers:
            def consult(o, peer=peer):
                for key in keys:
                    o.reweight(key, {target: 1., peer: 1.})
            def delegate(o, peer=peer):
                for key in keys:
                    o.delegate(key, peer, until=window+1)
            alternatives += [("consult:" + peer, consult, None),
                             ("delegate:" + peer, delegate, None)]
        if len(keys) >= 2 and len(org.cells)+1 <= loop.max_cells:
            alternatives.append(("split", lambda o: o.split(target, [keys[:1], keys[1:]],
                                                           reason="comparative-interference"), None))
        else:
            alternatives.append(("split", None, "division needs multiple responsibilities and a population slot"))
        deferred, admitted = set(), 0
        for index, (name, fn, reason) in enumerate(alternatives):
            if fn is None or name == "continue":
                continue
            history = loop.trial_rel.get((name, str(target)), [])
            attempt_id = "comparison:%r" % ((window, name, str(target)),)
            if loop.max_trials is not None and admitted >= loop.max_trials:
                reason = "trial allowance exhausted"
            elif (loop.backoff_k and len(history) >= loop.backoff_k
                  and all(v > -loop.seq_min for v in history[-loop.backoff_k:])):
                reason = "no confirmed gain in recent attempts"
            elif loop.memory is not None and loop.memory.should_skip(
                    name, keys, window, attempt_id=attempt_id):
                reason = "contextual negative evidence"
            else:
                admitted += 1
                continue
            alternatives[index] = (name, None, reason)
            deferred.add(name)
        meter = org._meter
        count = sum(fn is not None for _, fn, _ in alternatives)
        remaining = (meter.cap - meter.total) if meter.cap is not None else self.arm_flops*(count+2)
        ceiling = min(self.arm_flops, max(0, int(remaining // (count+2))))
        entry["comparison"] = dict(ceiling_flops=ceiling, policy=self.comparison_policy(),
                                   reference="continue", selected=None, confirmation=None)
        records, states = [], {}
        for name, fn, reason in alternatives:
            record = loop._opportunity(entry, pressure, target, name)
            # Non-integrated callers still receive the full bounded comparison record.
            if not record:
                record = dict(operation=name, target=target)
                entry.setdefault("opportunities", []).append(record)
            record.update(status=("deferred" if name in deferred else "unsupported") if fn is None else "evaluating", reason=reason,
                          ceiling_flops=ceiling, actual_flops=0)
            records.append(record)
            if fn is None:
                continue
            org.restore_state(original)
            start = meter.total
            meter.arm_end = start + ceiling
            try:
                if name in ("grow", "deepen", "branch"):
                    net = org.cells[target]
                    width = len(net.w2)
                    future_params = (net.growth_params(4) if name == "grow" else
                                     net.n_params() + (2 if name == "branch" else 1)
                                     * (width*width+width))
                    samples = sum(len(self._window_data(k, "dev-select", min(8, loop.probe_n)))
                                  for k in keys)
                    current = self._score_cost(org, keys, "dev-select", min(8, loop.probe_n))
                    # Refuse a visibly unaffordable topology before allocating its matrices.
                    meter.admit(current + samples*(future_params-net.n_params()))
                if name == "bottleneck":
                    net = org.cells[target]
                    widths = (min(net.n_hidden, 32), min(net.n_hidden, 16))
                    org.bottleneck(target, widths, seed=window, n=4, epochs=1, lr=loop.lr)
                else:
                    fn(org)
                cost = self._score_cost(org, keys, "dev-select", min(8, loop.probe_n))
                meter.admit(cost)
                self._fit_envelope(org, keys, cost)
                loss = self._score(org, keys, "dev-select", min(8, loop.probe_n))
                projected = self._projection(org, keys, original_ids)
                actual = meter.total-start
                score = loss + self.cost_weight * (actual+sum(projected.values())) / max(1, ceiling)
                record.update(status="screened" if math.isfinite(score) else "rejected",
                              selection_loss=loss if math.isfinite(loss) else None,
                              selection_score=score if math.isfinite(score) else None,
                              cost_now=actual, cost_future=projected,
                              reason=None if math.isfinite(score) else "nonfinite candidate")
                if math.isfinite(score):
                    states[name] = org.state()
            except ArmExhausted as exc:
                record.update(status="blocked", reason=str(exc))
            finally:
                record["actual_flops"] = meter.total-start
                meter.arm_end = None
            entry["tried"].append((name, str(target), record["status"]))
        org.restore_state(original)
        baseline = next(r for r in records if r["operation"] == "continue")
        if "continue" not in states:
            entry["comparison"]["reason"] = "trained continuation could not fit envelope"
            return True
        eligible = [r for r in records if r["operation"] in states]
        winner = min(eligible, key=lambda r: (r["selection_score"], r["operation"] != "continue"))
        selected = winner["operation"]
        entry["comparison"]["selected"] = selected
        # Confirmation has its own bounded reserve, disjoint from all screening samples.
        org.restore_state(states["continue"])
        control_cost = self._score_cost(org, keys, "dev-eval", loop.probe_n)
        org.restore_state(states[selected])
        candidate_cost = self._score_cost(org, keys, "dev-eval", loop.probe_n)
        if meter.cap is not None and meter.total + control_cost + candidate_cost > meter.cap:
            org.restore_state(states["continue"])
            winner.update(status="confirmation-blocked", reason="no confirmation reserve")
            entry["comparison"]["reason"] = "no confirmation reserve"
            return True
        org.restore_state(states["continue"])
        before = self._score(org, keys, "dev-eval", loop.probe_n)
        control_per_key = dict(getattr(self, "_last_score_by_key", {}))
        continuation = org.state()
        org.restore_state(states[selected])
        after = self._score(org, keys, "dev-eval", loop.probe_n)
        candidate_per_key = dict(getattr(self, "_last_score_by_key", {}))
        preserved = all(candidate_per_key.get(k, float("inf")) <= loss
                        for k, loss in control_per_key.items())
        # Acquisition includes the entire search, including rejected/blocked attempts
        # and confirmation, rather than making the winner's discovery appear free.
        search_overhead = meter.total - baseline["actual_flops"]
        delta_cost = (search_overhead + sum(winner["cost_future"].values())
                      - sum(baseline["cost_future"].values()))
        penalty = self.cost_weight * delta_cost / max(1, ceiling)
        net_improvement = before - after - penalty
        accepted = (selected != "continue" and math.isfinite(before) and math.isfinite(after)
                    and preserved and after <= before and net_improvement > 0
                    and (after < before * (1-loop.margin) or delta_cost < 0))
        entry["comparison"]["confirmation"] = dict(control_loss=before, candidate_loss=after,
            cost_penalty=penalty, accepted=accepted, tag="dev-eval", selection_tag="dev-select",
            search_overhead_flops=search_overhead, net_improvement=net_improvement,
            control_per_key=control_per_key, candidate_per_key=candidate_per_key,
            competence_preserved=preserved)
        if selected != "continue":
            identity = "comparison:%r" % ((window, selected, str(target)),)
            relative = (after-before)/before if before else 0.
            loop.trial_rel.setdefault((selected, str(target)), []).append(relative)
            loop.trial_costs[(selected, str(target))] = meter.total
            loop._trial_cost = meter.total
            if loop.memory is not None:
                if accepted:
                    loop.memory.record_success(selected, keys, window, relative, attempt_id=identity)
                else:
                    loop.memory.record_failure(selected, keys, window, relative, evidence_id=identity)
        for record in records:
            if record["status"] == "screened":
                record["status"] = "rejected" if record is winner else "not-selected"
        if accepted:
            winner.update(status="trial-accepted", reason=None)
            entry["kept"] = (selected, str(target))
            loop.streak[(pressure, str(target))] = 0
        else:
            org.restore_state(continuation)
            baseline.update(status="trial-accepted", reason="trained continuation retained")
            entry["kept"] = ("continue", str(target))
        return True

    # -- one window --------------------------------------------------
    def step(self, window, owners):
        """Run one governed development window. Returns a report."""
        f, rt = self.forest, self.runtime
        self.window = window
        owners = self.expire_delegations(window, owners)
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
        meter.predictions = self.comparative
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
                        before_arch = net.architecture() if hasattr(net, "architecture") else None
                        after_arch = cell.architecture() if hasattr(cell, "architecture") else None
                        token = None
                        if before_arch != after_arch:
                            token = f._permit(cid, "adapt-cell")
                            rt.authority.check(token, rt.principal, "lifecycle", cid, "adapt-cell")
                        net.restore(snap)
                        if token is not None:
                            rt.store.event("cell-architecture-transition", cell=cid,
                                window=report["window"], before=before_arch, after=after_arch,
                                competence_version=net.competence_version(), permit=token)
                            rt.authority.revoke(token)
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
        self.saved_delegations = copy.deepcopy(org.delegations)

    # -- persistence -------------------------------------------------
    def snapshot_state(self):
        loop = self.loop
        return copy.deepcopy({
            "version": 1, "highwater": self.highwater,
            "comparison_policy": self.comparison_policy(),
            "delegations": self.saved_delegations,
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
        policy = state.get("comparison_policy")
        if policy is not None:
            self._restore_comparison_policy(policy)
        self.saved_delegations = copy.deepcopy(state.get("delegations", {}))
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
