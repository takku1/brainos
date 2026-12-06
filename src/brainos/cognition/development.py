"""Developmental loop: measured pressures -> catalogue operations -> trials.

Doc 80. Domain-free. Joins three pieces:
- ecology.organization: WHAT can change (the operation catalogue and
  its transactional `trial`);
- cognition.regulation: diagnosis of disagreement (doc 77);
- this module: the other measurable PRESSURES and the loop that turns
  each into cheapest-first candidate operations, trials them, and
  keeps only what pays.

Pressures (all measured from the organization and caller data):
  interference  a cell's responsibilities hurt each other
                (lookahead transfer < 0)          -> bud, split
  redundancy    two cells give near-identical outputs on each
                other's work                       -> absorb, merge
  low-value     removing a cell (heirs take over) costs little
                                                   -> dormant, retire
  saturation    a single-responsibility cell plateaus above target
                                                   -> grow, mutate
  divergence    non-finite or exploding error      -> quarantine
  disagreement  (ensembles) doc 77 diagnosis       -> reweight,
                specialize, spawn-blank

Every structural change is a trial: before/after on held-out data,
kept only past its margin, rolled back otherwise, compute spent
either way. Growth needs persistence (`persist` consecutive windows
of the same pressure on the same target) and a cap on population.
"""
import math

from ..ecology.complement import lookahead_affinity
from ..ecology.organization import CATALOGUE
from ..ecology.valuation import candidate
from ..kernel.contracts import digest

__all__ = ["PRESSURES", "DevelopmentLoop"]

PRESSURES = {
    "interference": ("bud", "split"),
    "redundancy": ("absorb", "merge"),
    "low-value": ("dormant", "retire"),
    "saturation": ("grow", "mutate"),
    "divergence": ("quarantine",),
    "disagreement": ("reweight", "specialize", "spawn-blank"),
}


def _sym_transfer(tr, a, b):
    v = [tr[k] for k in ((a, b), (b, a)) if k in tr]
    return sum(v) / len(v) if v else 0.0


class DevelopmentLoop:
    def __init__(self, org, evaluate, *, lr=0.05, probe_n=60,
                 interference_below=0.0, redundancy_rel=0.05,
                 low_value_rel=0.02, saturation_gain=0.01,
                 persist=2, max_cells=8, margin=0.05,
                 retrain=None, hidden=8, enabled=None,
                 seq_k=None, seq_min=0.01, backoff_k=None,
                 memory=None, select="fixed", max_trials=None, dormancy=False,
                 reuse_value=1.0, dormancy_holding_cost=0.1, reuse_horizon=4,
                 integrated=False, topology=False, compare=None):
        if select not in ("fixed", "value"):
            raise ValueError("select must be fixed or value")
        if max_trials is not None and (type(max_trials) is not int or max_trials < 1):
            raise ValueError("max_trials must be a positive integer")
        if any(not math.isfinite(v) or v < 0 for v in
               (reuse_value, dormancy_holding_cost, reuse_horizon)):
            raise ValueError("reuse assumptions must be finite and nonnegative")
        self.select, self.max_trials, self.dormancy = select, max_trials, dormancy
        self.integrated = integrated
        self.compare = compare
        self.responses = dict(PRESSURES)
        if topology:
            self.responses["saturation"] = ("grow", "bottleneck", "deepen", "branch", "flatten", "shrink", "mutate")
        self.reuse_value = reuse_value
        self.dormancy_holding_cost = dormancy_holding_cost
        self.reuse_horizon = reuse_horizon
        self.demand_history, self.demand_keys, self.demand_window = {}, set(), None
        self.trial_costs = {}
        self.org = org
        # evaluate(org, keys=None) -> loss over `keys` (None = all).
        # Trials are judged on the AFFECTED responsibilities (doc 67/75):
        # a change that helps three of ten keys must not be diluted
        # below its margin by the seven it never touched.
        self.evaluate = evaluate
        self.lr, self.probe_n = lr, probe_n
        self.interference_below = interference_below
        self.redundancy_rel = redundancy_rel
        self.low_value_rel = low_value_rel
        self.saturation_gain = saturation_gain
        self.persist, self.max_cells = persist, max_cells
        self.margin = margin
        self.retrain = retrain            # org -> None, trains after op
        self.hidden = hidden
        # Optional subset of PRESSURES to act on (ablation arms); None =
        # all. Measurement is unchanged: only the response is restricted.
        self.enabled = None if enabled is None else frozenset(enabled)
        self.streak = {}
        # Sequential acceptance (doc 87; off when seq_k is None, the
        # Development-1 behaviour): a change whose repeated trials on
        # the same target improved by >= seq_min in each of the last
        # seq_k attempts (this one included) is kept even if no single
        # trial cleared `margin`. Rationale (doc 86 diagnosis): stalled
        # seeds showed 2-4% gains eleven windows running, all rejected
        # by a one-shot 5% bar. Backoff: after backoff_k consecutive
        # attempts with no gain >= seq_min, stop retrying that target.
        self.seq_k, self.seq_min, self.backoff_k = seq_k, seq_min, backoff_k
        self.trial_rel = {}     # (op, target) -> [relative change, ...]
        # Contextual developmental memory (doc 91), optional: failed
        # trials become soft context-bound penalties; archived cells
        # (via the Organization) become latent traces.
        self.memory = memory
        if memory is not None:
            org.memory = memory
        self._trial_cost = None
        self.last_err = {}
        self.log = []
        self.current_entry = None
        self.diagnosis_cursor = 0

    def _growth_blocked(self, op, persistent):
        spec = CATALOGUE[op]
        return spec['growth'] and (not persistent or (
            (not self.integrated or spec['family'] != 'capacity')
            and len(self.org.cells) >= self.max_cells))

    def _stage(self, entry, value):
        if self.integrated:
            entry['stage'] = value

    def _needs(self, window, measurements):
        """Measurements identify needs; their causes remain competing hypotheses."""
        explanations = {
            'saturation': ['insufficient-training', 'capacity-limit',
                           'representation-mismatch', 'distribution-change'],
            'interference': ['shared-learning-interference', 'representation-mismatch'],
            'redundancy': ['duplicated-competence', 'insufficiently-distinct-observations'],
            'low-value': ['obsolete-demand', 'redundant-responsibility'],
            'divergence': ['numerical-instability', 'invalid-observations'],
        }
        def safe(value):
            if isinstance(value, dict):
                return {str(k): safe(v) for k, v in value.items()}
            if isinstance(value, (tuple, list)):
                return [safe(v) for v in value]
            if isinstance(value, float) and not math.isfinite(value):
                return str(value)
            return value
        return [dict(id=digest([window, p, str(target)]), kind=p, target=str(target),
                     window=window, evidence=safe(detail),
                     hypotheses=[dict(id=h, status='unresolved')
                                 for h in explanations.get(p, ['cause-unknown'])])
                for p, target, detail in measurements]

    def _opportunity(self, entry, pressure, target, operation):
        if not self.integrated:
            return {}  # historical control keeps its original record contract
        need = next(n for n in entry['needs']
                    if n['kind'] == pressure and n['target'] == str(target))
        record = candidate(operation, purpose=None, deficiency=need['id'],
            hypothesis=dict(alternatives=need['hypotheses'], cause_established=False),
            evidence=[dict(window=entry['window'], need=need['id'])],
            cost_now=None, cost_future=None, risk=None,
            evaluation=dict(metric='held-out-loss', reference='trained-continuation'
                            if self.retrain else 'unchanged-organization'),
            estimator='bounded comparative trial; lifetime net value unknown')
        record.update(target=str(target), status='proposed', reason=None,
                      outcome=None, net_value=None)
        entry['opportunities'].append(record)
        return record

    def note_demand(self, keys, window):
        """Explicit observed arrivals, never inferred from assigned responsibilities."""
        if self.demand_window is not None and window < self.demand_window:
            raise ValueError("demand windows must be monotone")
        if window != self.demand_window:
            self.demand_keys = set()
        self.demand_window = window
        self.demand_keys.update(keys)
        for key in self.demand_keys:
            hist = self.demand_history.setdefault(key, [])
            if not hist or hist[-1] != window:
                hist.append(window)
                del hist[:-32]

    def _reuse_net(self, target, window):
        keys = self.org.keys_of(target)
        if not self.dormancy or self.demand_window != window or not keys:
            return None
        if self.demand_keys.intersection(keys):
            return None
        intervals = []
        for key in keys:
            hist = self.demand_history.get(key, [])
            if len(hist) < 2:
                return None  # unknown, not evidence of nonrecurrence
            intervals.extend(b - a for a, b in zip(hist, hist[1:]))
        period = sum(intervals) / len(intervals)
        # An explicit finite-horizon empirical proxy, not a probability forecast.
        if period <= 0:
            return None
        return (self.reuse_value * min(1., self.reuse_horizon / period)
                - self.dormancy_holding_cost * self.reuse_horizon)

    def _pressure_value(self, pressure, target, detail):
        estimates = []
        persistent = self.streak.get((pressure, str(target)), 0) >= self.persist
        feasible = [op for op in self.responses[pressure]
                    if not self._growth_blocked(op, persistent)
                    and self._apply_fn(op, target, detail) is not None]
        if not feasible:
            return -math.inf, "no feasible catalogue operation"
        for op in feasible:
            hist = self.trial_rel.get((op, str(target)), [])
            if hist:
                cost = max(1., self.trial_costs.get((op, str(target)), 1.))
                reference = max(1., self._trial_cost or 1.)
                estimates.append((-sum(hist[-8:]) / len(hist[-8:])) * reference / cost)
        if estimates:
            return max(estimates), "empirical relative gain/normalized recorded FLOPs; lifetime value unknown"
        # Comparable dimensionless screening heuristics; downstream value unknown.
        if pressure == "low-value":
            base = abs(detail["base"])
            score = max(0., (detail["base"] - detail["without"]) / max(base, 1e-12))
        elif pressure == "interference":
            score = max(0., -detail["min_transfer"])
        elif pressure == "redundancy":
            score = max(0., 1. - detail["rel_difference"])
        else:
            score = max(0., detail.get("error", 0.))
        return score, "pressure heuristic; downstream value and cost unknown"

    # ---------------- measurement ----------------
    def _probe(self, keys, tag="dev-probe"):
        return {k: self.org.data(k, tag, self.probe_n) for k in keys}

    def measure(self, window):
        """Fresh diagnostic evidence; integrated operation samples one unit.

        Never carry model conclusions across windows: only the scan position
        survives. Historical controls retain their exhaustive measurement.
        """
        org, out = self.org, []
        live = [c for c in sorted(org.cells) if org.keys_of(c)
                and c not in org.quarantined]
        selected = None
        diagnosis = None
        if self.integrated:
            # Interleave local, pair and removal investigations so expensive
            # units cannot repeatedly starve all later diagnoses. Advance
            # before execution, including on resource interruption.
            units = []
            for i, cid in enumerate(live):
                units.append(('cell', (cid,)))
                units.extend(('pair', (cid, b)) for b in live[i + 1:])
                if len(live) >= 2:
                    units.append(('removal', (cid,)))
            if units:
                selected = units[self.diagnosis_cursor % len(units)]
                self.diagnosis_cursor += 1
            diagnosis = dict(kind=selected[0] if selected else None,
                             targets=list(selected[1]) if selected else [],
                             status='running', population_complete=False,
                             units=len(units), cursor=self.diagnosis_cursor,
                             window=window)
            if self.current_entry is not None:
                self.current_entry['diagnosis'] = diagnosis
        for cid in sorted(org.cells):
            if self.integrated and selected != ('cell', (cid,)):
                continue
            if cid in org.quarantined:
                continue
            keys = org.keys_of(cid)
            if not keys:
                continue
            pr = self._probe(keys)
            errs = {k: org.cells[cid].evaluate(pr[k])["mse"] for k in keys}
            if any(not math.isfinite(e) or e > 1e6 for e in errs.values()):
                out.append(("divergence", cid, {"errors": errs}))
                continue
            if len(keys) >= 2:
                aff = lookahead_affinity(org.cells[cid], pr, self.lr)
                mt = aff["min_transfer"]
                if mt is not None and mt < self.interference_below:
                    out.append(("interference", cid,
                                {"min_transfer": mt,
                                 "transfer": aff["transfer"]}))
            elif len(keys) == 1:
                e = errs[keys[0]]
                prev = self.last_err.get(cid)
                self.last_err[cid] = e
                if prev is not None and prev > 0 and \
                        (prev - e) / prev < self.saturation_gain and \
                        e > 0.05:
                    out.append(("saturation", cid, {"error": e,
                                                    "prev": prev}))
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                if self.integrated and selected != ('pair', (a, b)):
                    continue
                keys = org.keys_of(a) + org.keys_of(b)
                pr = self._probe(keys)
                xs = [x for k in keys for x, _ in pr[k]]
                ys = [y for k in keys for _, y in pr[k]]
                spread = (sum((y - sum(ys) / len(ys)) ** 2 for y in ys)
                          / len(ys)) or 1e-12
                diff = sum((org.cells[a].predict(x)
                            - org.cells[b].predict(x)) ** 2
                           for x in xs) / len(xs)
                if diff / spread < self.redundancy_rel:
                    out.append(("redundancy", (a, b),
                                {"rel_difference": diff / spread}))
        if len(live) >= 2:
            for cid in live:
                if self.integrated and selected != ('removal', (cid,)):
                    continue
                heir = self._best_heir(cid, live)
                ks = org.keys_of(cid)
                base = self.evaluate(org, ks)
                st = org.state()
                try:
                    org.retire(cid, {k: heir for k in ks})
                    after = self.evaluate(org, ks)
                finally:
                    org.restore_state(st)
                if after <= base * (1 + self.low_value_rel):
                    out.append(("low-value", cid, {"heir": heir,
                                                   "base": base,
                                                   "without": after}))
        if diagnosis is not None:
            diagnosis['status'] = 'complete'
        return out

    def _best_heir(self, cid, live):
        keys = self.org.keys_of(cid)
        pr = self._probe(keys)
        others = [c for c in live if c != cid]
        return min(others, key=lambda c: sum(
            self.org.cells[c].evaluate(pr[k])["mse"] for k in keys))

    # ---------------- candidate construction ----------------
    def _apply_fn(self, op, target, detail):
        org = self.org
        if op == "split":
            keys = org.keys_of(target)
            tr = detail["transfer"]
            pairs = [(a, b) for i, a in enumerate(keys) for b in keys[i + 1:]]
            sa, sb = min(pairs, key=lambda p: _sym_transfer(tr, *p))
            ga, gb = [sa], [sb]
            for k in keys:
                if k not in (sa, sb):
                    (ga if _sym_transfer(tr, k, sa)
                     >= _sym_transfer(tr, k, sb) else gb).append(k)
            return lambda o: o.split(target, [ga, gb],
                                     reason="interference")
        if op == "bud":
            keys = org.keys_of(target)
            tr = detail["transfer"]
            worst = min(keys, key=lambda k: sum(
                _sym_transfer(tr, k, j) for j in keys if j != k))
            return lambda o: o.bud(target, [worst], reason="interference")
        if op == "absorb":
            a, b = target
            keep, gone = sorted((a, b), key=lambda c: -org.cells[c].n_hidden)
            return lambda o: o.absorb(keep, gone, epochs=10, lr=self.lr)
        if op == "merge":
            a, b = target
            return lambda o: o.merge(a, b, epochs=10, lr=self.lr)
        if op == "dormant":
            value = self._reuse_net(target, org.memory_time)
            if value is None or value <= 0:
                return None
            heir = detail["heir"]
            if heir == target or heir not in org.cells or heir in org.quarantined:
                return None
            def sleep(o):
                keys = o.keys_of(target)
                rec = o.dormant(target)
                for key in keys:
                    o._set_resp(key, {"cell": heir})
                return rec
            return sleep
        if op == "retire":
            heir = detail["heir"]
            return lambda o: o.retire(
                target, {k: heir for k in o.keys_of(target)})
        if op == "bottleneck":
            net = org.cells[target]
            if not hasattr(net, "reconfigure"):
                return None
            widths = (min(net.n_hidden, 32), min(net.n_hidden, 16))
            if net.architecture()["widths"][1:-1] == list(widths) and not net.blocks:
                return None
            return lambda o: o.bottleneck(target, widths, seed=len(o.ops), lr=self.lr)
        if op == "branch":
            if not hasattr(org.cells[target], "branch"):
                return None
            return lambda o: o.branch(target, seed=len(o.ops))
        if op == "deepen":
            if not hasattr(org.cells[target], "deepen"):
                return None
            return lambda o: o.deepen(target)
        if op == "flatten":
            if not getattr(org.cells[target], "blocks", []):
                return None
            return lambda o: o.flatten(target)
        if op == "shrink":
            if org.cells[target].n_hidden <= 1:
                return None
            return lambda o: o.shrink(target, 4)
        if op == "grow":
            return lambda o: o.grow(target, 4, seed=len(o.ops))
        if op == "mutate":
            def m(o):
                rec = o.mutate(target, seed=len(o.ops))
                o.reassign(o.keys_of(target)[0], rec["cell"])
                return rec
            return m
        if op == "quarantine":
            return None   # applied directly below (safety, no trial)
        return None

    # ---------------- the loop ----------------
    def step(self, window):
        """One developmental window: measure, then try the cheapest
        operation for the most urgent pressure; at most one structural
        change kept per window. Returns the log entry."""
        org = self.org
        org.memory_time = window
        entry = {"window": window, "pressures": [], "tried": [], "kept": None}
        if self.integrated:
            entry.update(needs=[], opportunities=[], stage='diagnosis')
        self.current_entry = entry
        pressures = self.measure(window)
        if self.enabled is not None:
            pressures = [r for r in pressures if r[0] in self.enabled]
        seen = set()
        for p, target, _ in pressures:
            seen.add((p, str(target)))
        for k in list(self.streak):
            diagnosis = entry.get('diagnosis')
            scope = (None if diagnosis is None else {
                'cell': {'divergence', 'interference', 'saturation'},
                'pair': {'redundancy'}, 'removal': {'low-value'},
            }.get(diagnosis['kind'], set()))
            target = (str(tuple(diagnosis['targets'])) if diagnosis and
                      diagnosis['kind'] == 'pair' else
                      str(diagnosis['targets'][0]) if diagnosis and diagnosis['targets'] else None)
            examined = scope is None or (k[0] in scope and k[1] == target)
            if examined and k not in seen:
                self.streak[k] = 0
        for k in seen:
            self.streak[k] = self.streak.get(k, 0) + 1
        entry['pressures'] = [(p, str(t)) for p, t, _ in pressures]
        if self.integrated:
            entry['needs'] = self._needs(window, pressures)
        self._stage(entry, 'comparative-evaluation')
        order = ["divergence", "interference", "redundancy", "low-value",
                 "saturation"]
        pressures.sort(key=lambda r: order.index(r[0])
                       if r[0] in order else 99)
        if self.select == "value":
            values = [(self._pressure_value(p, t, d) if p != "divergence"
                       else (math.inf, "mandatory safety")) for p, t, d in pressures]
            entry["value_candidates"] = [
                {"pressure": p, "target": str(t),
                 "score": v if math.isfinite(v) else None, "basis": basis}
                for (p, t, _), (v, basis) in zip(pressures, values)]
            pressures = [r for r, _ in sorted(zip(pressures, values),
                         key=lambda pair: -pair[1][0])]
        if self.compare is not None and not any(p == "divergence" for p, _, _ in pressures):
            if self.compare(entry, pressures, window):
                self._stage(entry, 'complete')
                self.log.append(entry)
                return entry
        trials = 0
        # Wake only after checking current divergence; count against the same cap.
        if self.dormancy and self.demand_window == window and not any(
                p == "divergence" for p, _, _ in pressures):
            for cid, archived in sorted(org.archive.items()):
                if archived["state"] != "dormant" or not self.demand_keys.intersection(archived["resp"]):
                    continue
                if self.max_trials is not None and trials >= self.max_trials:
                    break
                keys = list(archived["resp"])
                r = org.trial(lambda o, c=cid: o.wake(c),
                              lambda o: self.evaluate(o, keys),
                              accept=lambda before, after: math.isfinite(after) and after <= before)
                trials += 1
                entry["tried"].append(("wake", cid, r["accepted"]))
                if r["accepted"]:
                    entry["kept"] = ("wake", cid)
                    self._stage(entry, 'complete')
                    self.log.append(entry)
                    return entry
        for p, target, detail in pressures:
            if p == "divergence":
                heirs = {}
                live = [c for c in org.cells if c != target
                        and c not in org.quarantined]
                if live:
                    for k in org.keys_of(target):
                        heirs[k] = live[0]
                    org.quarantine(target, heirs)
                    entry["kept"] = ("quarantine", target)
                    break
                continue
            persistent = self.streak.get((p, str(target)), 0) >= self.persist
            operations = list(self.responses[p])
            if self.select == "value":
                def operation_score(op):
                    hist = self.trial_rel.get((op, str(target)), [])
                    if not hist:
                        return 0.  # unknown: catalogue order breaks ties
                    cost = max(1., self.trial_costs.get((op, str(target)), 1.))
                    return (-sum(hist[-8:]) / len(hist[-8:])
                            * max(1., self._trial_cost or 1.) / cost)
                operations.sort(key=operation_score, reverse=True)
            for op in operations:
                spec = CATALOGUE[op]
                opportunity = self._opportunity(entry, p, target, op)
                if self._growth_blocked(op, persistent):
                    opportunity.update(status='blocked', reason='not persistent or at population cap')
                    entry["tried"].append((op, str(target), "blocked: "
                                           "not persistent or at cap"))
                    continue
                fn = self._apply_fn(op, target, detail)
                if fn is None:
                    opportunity.update(status='unsupported', reason='no applicable operation')
                    continue
                tg = target if isinstance(target, tuple) else (target,)
                keys = sorted({k for c in tg for k in org.keys_of(c)})
                hk = (op, str(target))
                hist = self.trial_rel.setdefault(hk, [])
                if (self.backoff_k and len(hist) >= self.backoff_k
                        and all(h > -self.seq_min
                                for h in hist[-self.backoff_k:])):
                    opportunity.update(status='deferred', reason='no measured gain in recent attempts')
                    entry["tried"].append((op, str(target),
                                           "backed off: no gain in %d "
                                           "attempts" % self.backoff_k))
                    continue
                attempt_id = "development:%r" % ((window, op, str(target)),)
                if self.memory is not None and self.memory.should_skip(
                        op, keys, window, attempt_id=attempt_id):
                    opportunity.update(status='deferred', reason='contextual negative evidence')
                    if self._trial_cost:
                        self.memory.credit_avoid(op, keys, self._trial_cost)
                    entry["tried"].append((op, str(target),
                                           "skipped: negative memory"))
                    continue
                m = self.margin if spec["growth"] else (0.0 if op in ("flatten", "shrink") else -0.02)
                accept = (lambda before, after: math.isfinite(after) and after <= before
                          ) if op == "dormant" else None
                flops0 = org.flops
                if self.seq_k and spec["growth"]:
                    def accept(before, after, hist=hist, m=m):
                        rel = (after - before) / before if before else 0.0
                        hist.append(rel)
                        if after < before * (1.0 - m):
                            return True
                        recent = hist[-self.seq_k:]
                        return (len(recent) == self.seq_k and
                                all(x <= -self.seq_min for x in recent))
                if self.max_trials is not None and trials >= self.max_trials:
                    opportunity.update(status='deferred', reason='trial allowance exhausted')
                    self._stage(entry, 'complete')
                    self.log.append(entry)
                    return entry
                trials += 1
                opportunity['status'] = 'evaluating'
                try:
                    r = org.trial(fn, lambda o, ks=keys: self.evaluate(o, ks),
                                  margin=m, train=self.retrain, accept=accept)
                except BaseException as exc:
                    opportunity.update(status='aborted', reason=type(exc).__name__,
                                       outcome=dict(compute_flops=org.flops - flops0))
                    raise
                if not (self.seq_k and spec["growth"]):
                    hist.append((r["after"] - r["before"]) / r["before"]
                                if r["before"] else 0.0)
                cost = org.flops - flops0
                opportunity.update(status='trial-accepted' if r['accepted'] else 'rejected',
                    outcome=dict(control_loss=r['before'], candidate_loss=r['after'],
                                 loss_delta=r['before'] - r['after'], compute_flops=cost,
                                 value_scope='diagnostic loss; full-cost lifetime value unqualified'))
                self.trial_costs[hk] = cost
                self._trial_cost = (cost if self._trial_cost is None
                                    else 0.7 * self._trial_cost + 0.3 * cost)
                if self.memory is not None:
                    rel = ((r["after"] - r["before"]) / r["before"]
                           if r["before"] else 0.0)
                    if r["accepted"]:
                        self.memory.record_success(op, keys, window, rel,
                                                   attempt_id=attempt_id)
                    else:
                        self.memory.record_failure(op, keys, window, rel,
                                                   evidence_id=attempt_id)
                entry["tried"].append((op, str(target), r["accepted"]))
                if r["accepted"]:
                    entry["kept"] = (op, str(target))
                    self.streak[(p, str(target))] = 0
                    break
            if entry["kept"]:
                break
        self._stage(entry, 'complete')
        self.log.append(entry)
        return entry
