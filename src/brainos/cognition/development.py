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
                 memory=None):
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

    # ---------------- measurement ----------------
    def _probe(self, keys, tag="dev-probe"):
        return {k: self.org.data(k, tag, self.probe_n) for k in keys}

    def measure(self, window):
        """All pressures present now: [(pressure, target, detail)]."""
        org, out = self.org, []
        for cid in sorted(org.cells):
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
        live = [c for c in sorted(org.cells) if org.keys_of(c)
                and c not in org.quarantined]
        for i, a in enumerate(live):
            for b in live[i + 1:]:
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
                heir = self._best_heir(cid, live)
                ks = org.keys_of(cid)
                base = self.evaluate(org, ks)
                st = org.state()
                org.retire(cid, {k: heir for k in ks})
                after = self.evaluate(org, ks)
                org.restore_state(st)
                if after <= base * (1 + self.low_value_rel):
                    out.append(("low-value", cid, {"heir": heir,
                                                   "base": base,
                                                   "without": after}))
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
            return None   # needs a reuse model; retire covers no-reuse
        if op == "retire":
            heir = detail["heir"]
            return lambda o: o.retire(
                target, {k: heir for k in o.keys_of(target)})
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
        pressures = self.measure(window)
        if self.enabled is not None:
            pressures = [r for r in pressures if r[0] in self.enabled]
        seen = set()
        for p, target, _ in pressures:
            seen.add((p, str(target)))
        for k in list(self.streak):
            if k not in seen:
                self.streak[k] = 0
        for k in seen:
            self.streak[k] = self.streak.get(k, 0) + 1
        entry = {"window": window, "pressures": [(p, str(t))
                                                 for p, t, _ in pressures],
                 "tried": [], "kept": None}
        order = ["divergence", "interference", "redundancy", "low-value",
                 "saturation"]
        pressures.sort(key=lambda r: order.index(r[0])
                       if r[0] in order else 99)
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
            for op in PRESSURES[p]:
                spec = CATALOGUE[op]
                if spec["growth"] and (not persistent or
                                       len(org.cells) >= self.max_cells):
                    entry["tried"].append((op, str(target), "blocked: "
                                           "not persistent or at cap"))
                    continue
                fn = self._apply_fn(op, target, detail)
                if fn is None:
                    continue
                tg = target if isinstance(target, tuple) else (target,)
                keys = sorted({k for c in tg for k in org.keys_of(c)})
                hk = (op, str(target))
                hist = self.trial_rel.setdefault(hk, [])
                if (self.backoff_k and len(hist) >= self.backoff_k
                        and all(h > -self.seq_min
                                for h in hist[-self.backoff_k:])):
                    entry["tried"].append((op, str(target),
                                           "backed off: no gain in %d "
                                           "attempts" % self.backoff_k))
                    continue
                attempt_id = "development:%r" % ((window, op, str(target)),)
                if self.memory is not None and self.memory.should_skip(
                        op, keys, window, attempt_id=attempt_id):
                    if self._trial_cost:
                        self.memory.credit_avoid(op, keys, self._trial_cost)
                    entry["tried"].append((op, str(target),
                                           "skipped: negative memory"))
                    continue
                m = self.margin if spec["growth"] else -0.02
                accept = None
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
                r = org.trial(fn, lambda o, ks=keys: self.evaluate(o, ks),
                              margin=m, train=self.retrain, accept=accept)
                if accept is None:
                    hist.append((r["after"] - r["before"]) / r["before"]
                                if r["before"] else 0.0)
                cost = org.flops - flops0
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
        self.log.append(entry)
        return entry
