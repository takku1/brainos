"""Expertise directory: knowing WHO can answer, learned from outcomes.

Communication Rev2 Section 11 (transactive memory: directory updating,
allocation, retrieval; Yan et al.; Peltokorpi & Hood 2019). Gate G5 in
doc 103. Domain-free: contexts and cell ids are opaque strings.

Selection is discounted UCB for a switching world (Garivier & Moulines,
"On upper-confidence bound policies for switching bandit problems",
ALT 2011): every outcome in a context first discounts all of that
context's evidence by `gamma`, so stale rankings lose weight and their
uncertainty bonus grows back. That is how the directory notices that a
cell's competence changed.

Rules this enforces:
- Competence is discovered from VERIFIED outcomes only (record()); an
  answer nobody checked teaches nothing, and self-reports are not input.
- Unknown is not zero: an unmeasured (context, cell) pair reports the
  prior error, never a perfect score. For CHOICE it is tried first
  (optimism under uncertainty), which is exploration, not belief.
- Availability is the caller's: choose() ranks only the candidates
  passed in (live, generation-checked cells), so a retired cell is
  never selected and its record is kept for recall, not used.

The directory decides nothing on its own authority: choose() is a
proposal the caller may ignore; it grants no permission or budget.

Organizational knowledge (doc 141, Gate 3; ports doc 138 H2/H2b/H4).
All of it is opt-in: a caller that only uses record/choose/estimate sees
the behaviour above unchanged.

- Three levels of competence, kept apart: individual (context, cell),
  relationship (context, consumer, provider: the consumer's VERIFIED
  error when it consulted the provider) and coalition (context, cells).
  Benefit of a relationship = consumer's individual error minus its
  error when consulting; receipt or agreement is never evidence.
- Transfer (H2b: transfer explains the null and compositional gains):
  a context may carry opaque features; outcomes also credit
  (feature, cell), giving a pooled estimate for unmeasured contexts
  that choose(..., transfer=True) uses instead of blind exploration.
- Lifecycle: qualify(cell, version) down-weights evidence recorded
  under an older competence version (stale_weight) and logs it; it
  never deletes. retire(cell) removes a cell from signals; its history
  stays for recall.
- signals() reports developmental evidence for the EXISTING
  developmental mechanisms: demand, provider load, useful,
  internalized and unreliable relationships, complementary coalitions
  and redundant cells. It decides nothing.
- Provenance: an outcome may carry an outcome_id (a duplicate id is
  ignored, so retried or replayed feedback never counts twice) and the
  competence versions it was produced with. A delayed outcome whose
  stated version is no longer a cell's current version counts at
  stale_weight: it is history, not current confidence.
- Attribution: a coalition outcome credits the coalition only, never
  each member equally; member competence comes from members' own
  verified outcomes.
- Cost: every evidence entry touched is counted. charged() runs an
  update inside governed execution: the declared cap is RESERVED before
  any evidence changes, the counted work is charged after, a refused
  reservation changes nothing, and attempted work stays spent.

OrganizationalRecall (below) is H4's calibrated contextual recall on
top of a Directory, with snapshots kept in DevelopmentalMemory.
"""
import math
import random
from collections import deque

__all__ = ["Directory", "OrganizationalRecall"]


class Directory:
    def __init__(self, *, prior_error=0.5, gamma=0.95, explore=0.5,
                 seed=0, stale_weight=0.25):
        if not (0 < gamma <= 1):
            raise ValueError("gamma must be in (0, 1]")
        if not (0 <= stale_weight <= 1):
            raise ValueError("stale_weight must be in [0, 1]")
        self.prior_error = float(prior_error)
        self.gamma = float(gamma)
        self.explore = float(explore)
        self.stale_weight = float(stale_weight)
        self.rng = random.Random(seed)
        self._w = {}          # (context, cell) -> [discounted n, discounted sum]
        self._rel = {}        # (context, consumer, provider) -> [n, sum]
        self._coal = {}       # (context, (cells...)) -> [n, sum]
        self._feat = {}       # (feature, cell) -> [n, sum]
        self._features = {}   # context -> tuple of features
        self._peak = {}       # relationship key -> [benefit, with_err] at peak
        self._version = {}    # cell -> current competence version
        self._retired = set()
        self.history = []     # qualification log (never pruned evidence)
        self.ops = 0          # evidence entries touched since drain_ops()
        self._seen = {}       # outcome_id -> True (insertion ordered, bounded)
        self.max_outcome_ids = 100000

    def _admit(self, outcome_id, versions):
        """Weight for one outcome: None for a duplicate id, stale_weight
        when a stated competence version is outdated, else 1."""
        if outcome_id is not None:
            if outcome_id in self._seen:
                return None
            self._seen[outcome_id] = True
            while len(self._seen) > self.max_outcome_ids:
                del self._seen[next(iter(self._seen))]
        for cell, ver in (versions or {}).items():
            cur = self._version.get(cell)
            if cur is not None and ver != cur:
                return self.stale_weight
        return 1.0

    @staticmethod
    def _check(error):
        if not (isinstance(error, (int, float)) and not isinstance(error, bool)
                and math.isfinite(error) and error >= 0):
            raise ValueError("verified error must be finite and >= 0")
        return float(error)

    def _discount(self, table, context):
        for key, v in table.items():
            if key[0] == context:
                v[0] *= self.gamma
                v[1] *= self.gamma
                self.ops += 1

    def record(self, context, cell, error, *, features=None,
               outcome_id=None, versions=None):
        """One verified outcome: |answer - truth| (or any loss >= 0).
        Optional `features` (opaque strings) describe the context once;
        they enable transfer to unmeasured contexts that share them.
        Returns False when the outcome_id was already recorded."""
        error = self._check(error)
        w = self._admit(outcome_id, versions)
        if w is None:
            return False
        if features is not None:
            self._features[context] = tuple(sorted(set(features)))
        self._discount(self._w, context)
        v = self._w.setdefault((context, cell), [0.0, 0.0])
        v[0] += w
        v[1] += w * error
        for f in self._features.get(context, ()):
            self._discount(self._feat, f)
            fv = self._feat.setdefault((f, cell), [0.0, 0.0])
            fv[0] += w
            fv[1] += w * error
        self.ops += 1
        return True

    def estimate(self, context, cell):
        """(expected error, effective samples). Unmeasured -> (prior, 0)."""
        n, s = self._w.get((context, cell), (0.0, 0.0))
        return (s / n if n > 1e-12 else self.prior_error), n

    def _total(self, context):
        return sum(v[0] for k, v in self._w.items() if k[0] == context)

    def score(self, context, cell):
        """Optimistic error (lower is better). Untried -> -inf."""
        m, n = self.estimate(context, cell)
        if n <= 1e-12:
            return -math.inf
        return m - self.explore * math.sqrt(
            math.log(1.0 + self._total(context)) / n)

    def transfer_estimate(self, context, cell):
        """Pooled (error, n) over the context's features; (prior, 0) when
        the context has no features or none was measured for `cell`."""
        n = s = 0.0
        for f in self._features.get(context, ()):
            fn, fs = self._feat.get((f, cell), (0.0, 0.0))
            n += fn
            s += fs
        return (s / n if n > 1e-12 else self.prior_error), n

    def choose(self, context, candidates, *, transfer=False):
        """Pick one candidate (ties broken at random, reproducibly).
        transfer=True scores a cell unmeasured in this context by its
        pooled feature evidence (optimistic, discounted by n) instead of
        trying it first; with no pooled evidence it is still tried first."""
        cands = sorted(set(candidates))
        if not cands:
            return None
        scores = {c: self.score(context, c) for c in cands}
        if transfer:
            total = 1.0 + sum(self.transfer_estimate(context, c)[1]
                              for c in cands)
            for c in cands:
                if scores[c] == -math.inf:
                    m, n = self.transfer_estimate(context, c)
                    if n > 1e-12:
                        scores[c] = m - self.explore * math.sqrt(
                            math.log(total) / n)
        best = min(scores.values())
        tied = [c for c in cands if scores[c] <= best + 1e-12]
        return self.rng.choice(tied)

    def expert(self, context, candidates):
        """Current best guess without exploration (for reporting)."""
        cands = sorted(set(candidates))
        return min(cands, key=lambda c: (self.estimate(context, c)[0], c)) \
            if cands else None

    def snapshot(self):
        return {"%s|%s" % k: {"n": round(v[0], 4),
                              "error": (v[1] / v[0] if v[0] > 1e-12
                                        else None)}
                for k, v in sorted(self._w.items())}

    # ------------------------------------------- organizational knowledge
    def record_consultation(self, context, consumer, provider, error, *,
                            outcome_id=None, versions=None):
        """The consumer consulted the provider; `error` is the consumer's
        VERIFIED error on the outcome it produced with that help.
        `versions` names the competence versions actually used."""
        error = self._check(error)
        if consumer == provider:
            raise ValueError("a cell cannot consult itself")
        w = self._admit(outcome_id, versions)
        if w is None:
            return False
        self._discount(self._rel, context)
        key = (context, consumer, provider)
        v = self._rel.setdefault(key, [0.0, 0.0])
        v[0] += w
        v[1] += w * error
        self.ops += 1
        b = self.benefit(context, consumer, provider)
        if b is not None:
            peak = self._peak.get(key)
            if peak is None or b[0] > peak[0]:
                self._peak[key] = [b[0], v[1] / v[0]]
        return True

    def record_coalition(self, context, cells, error, *, outcome_id=None,
                         versions=None):
        """A coalition (two or more distinct cells) produced an outcome
        jointly; `error` is its verified error. Credits the coalition
        only, never its members individually."""
        error = self._check(error)
        cells = tuple(sorted(set(cells)))
        if len(cells) < 2:
            raise ValueError("a coalition needs at least two cells")
        w = self._admit(outcome_id, versions)
        if w is None:
            return False
        self._discount(self._coal, context)
        v = self._coal.setdefault((context, cells), [0.0, 0.0])
        v[0] += w
        v[1] += w * error
        self.ops += 1
        return True

    def relationship(self, context, consumer, provider):
        """(error when consulting, n). Unmeasured -> (prior, 0)."""
        n, s = self._rel.get((context, consumer, provider), (0.0, 0.0))
        return (s / n if n > 1e-12 else self.prior_error), n

    def coalition(self, context, cells):
        n, s = self._coal.get((context, tuple(sorted(set(cells)))),
                              (0.0, 0.0))
        return (s / n if n > 1e-12 else self.prior_error), n

    def benefit(self, context, consumer, provider, min_n=1.0):
        """(solo error - consulting error, min n) or None while either
        side has fewer than min_n effective samples. Positive = helps."""
        solo, ns = self.estimate(context, consumer)
        with_, nw = self.relationship(context, consumer, provider)
        if ns < min_n or nw < min_n:
            return None
        return solo - with_, min(ns, nw)

    def choose_provider(self, context, consumer, candidates):
        """Optimistic choice of whom the consumer should consult.
        None means consulting is not expected to beat working alone
        (the consumer's own optimistic score is included as 'alone')."""
        cands = sorted(set(candidates) - {consumer})
        if not cands:
            return None
        own = self.score(context, consumer)
        total = 1.0 + sum(self.relationship(context, consumer, c)[1]
                          for c in cands)
        best, best_s = None, own
        for c in cands:
            m, n = self.relationship(context, consumer, c)
            s = -math.inf if n <= 1e-12 else m - self.explore * math.sqrt(
                math.log(total) / n)
            self.ops += 1
            if s < best_s or (s == best_s and best is not None and c < best):
                best, best_s = c, s
        return best

    # --------------------------------------------------------- lifecycle
    def qualify(self, cell, version):
        """The cell's competence changed (new version). Evidence recorded
        under the old version is down-weighted by stale_weight, never
        deleted; the change is logged. Returns entries qualified."""
        old = self._version.get(cell)
        self._version[cell] = version
        if old is None or old == version:
            return 0
        hit = 0
        tables = ((self._w, lambda k: k[1] == cell),
                  (self._feat, lambda k: k[1] == cell),
                  (self._rel, lambda k: cell in (k[1], k[2])),
                  (self._coal, lambda k: cell in k[1]))
        for table, involves in tables:
            for k, v in table.items():
                if involves(k):
                    v[0] *= self.stale_weight
                    v[1] *= self.stale_weight
                    hit += 1
        self.ops += hit
        self.history.append({"cell": cell, "from": old, "to": version,
                             "entries": hit})
        return hit

    def retire(self, cell):
        """The cell left the organization. Its evidence stays (history,
        recall); it no longer appears in signals."""
        self._retired.add(cell)

    def revive(self, cell):
        self._retired.discard(cell)

    # ----------------------------------------------- developmental signals
    def signals(self, *, min_n=3.0, margin=0.05):
        """Evidence for the existing developmental mechanisms. Reports;
        decides nothing. Retired cells are excluded."""
        live = lambda *cells: not (set(cells) & self._retired)
        demand = {}
        for table in (self._w, self._rel, self._coal):
            for k, v in table.items():
                demand[k[0]] = demand.get(k[0], 0.0) + v[0]
        load = {}
        useful, internalized, unreliable = [], [], []
        for (ctx, con, pro), v in sorted(self._rel.items()):
            if not live(con, pro):
                continue
            load[pro] = load.get(pro, 0.0) + v[0]
            b = self.benefit(ctx, con, pro, min_n)
            if b is None:
                continue
            item = {"context": ctx, "consumer": con, "provider": pro,
                    "benefit": round(b[0], 6), "n": round(b[1], 3)}
            peak = self._peak.get((ctx, con, pro))
            solo = self.estimate(ctx, con)[0]
            with_ = self.relationship(ctx, con, pro)[0]
            if b[0] > margin:
                useful.append(item)
            elif peak is not None and peak[0] > margin:
                if solo <= peak[1] + margin:
                    internalized.append(item)    # consumer learned to do it
                elif with_ > peak[1] + margin:
                    unreliable.append(item)      # the help itself got worse
        complementary = []
        for (ctx, cells), v in sorted(self._coal.items()):
            if v[0] < min_n or not live(*cells):
                continue
            members = [self.estimate(ctx, c) for c in cells]
            if any(n < min_n for _, n in members):
                continue
            err = v[1] / v[0]
            best = min(m for m, _ in members)
            if err < best - margin:
                complementary.append({"context": ctx, "cells": list(cells),
                                      "error": round(err, 6),
                                      "best_member": round(best, 6)})
        by_cell = {}
        for (ctx, c), v in self._w.items():
            if v[0] >= min_n and live(c):
                by_cell.setdefault(c, {})[ctx] = v[1] / v[0]
        redundant = []
        cells = sorted(by_cell)
        for i, a in enumerate(cells):
            for b in cells[i + 1:]:
                shared = set(by_cell[a]) & set(by_cell[b])
                if len(shared) >= 2 and all(
                        abs(by_cell[a][x] - by_cell[b][x]) <= margin
                        for x in shared):
                    redundant.append({"cells": [a, b],
                                      "contexts": sorted(shared)})
        return {"demand": demand, "load": load, "useful": useful,
                "internalized": internalized, "unreliable": unreliable,
                "complementary": complementary, "redundant": redundant}

    # ---------------------------------------------- cost and persistence
    def drain_ops(self):
        """Evidence entries touched since the last drain. The caller
        prices and charges them under its own governed operation."""
        n, self.ops = self.ops, 0
        return n

    def charged(self, runtime, update, *, cap_ops, unit_price=1,
                target="directory", operation="directory-update",
                idempotency_key=None):
        """Run update(self) as one governed operation on the runtime's
        budget. cap_ops * unit_price flops are reserved BEFORE the update
        runs (a refused reservation leaves the evidence unchanged); the
        work actually counted (including any not yet charged) is then
        charged. Exceeding the cap charges the cap and raises Refused;
        a failing update still pays for the work it did."""
        from ..kernel.governance import governed
        if type(cap_ops) is not int or cap_ops < 0:
            raise ValueError("cap_ops must be a nonnegative int")
        if type(unit_price) is not int or unit_price < 0:
            raise ValueError("unit_price must be a nonnegative int")
        price = lambda *_: self.drain_ops() * unit_price
        # No enclosing store transaction: the evidence lives in memory,
        # so rolling back the charge on an exception would leave work
        # done but unpaid. governed() commits its own charge.
        return governed(
            runtime.store, runtime.budgets, runtime.authority,
            runtime.principal, runtime.budget_id, kind="effect",
            target=target, operation=operation,
            cap=cap_ops * unit_price, do=lambda: update(self),
            cost=price, fail_cost=price,
            journal=("directory-charged", {"operation": operation}),
            idempotency_key=idempotency_key)

    def state(self):
        """JSON-compatible evidence state (for snapshots and restart)."""
        enc = lambda t: [[list(k), list(v)] for k, v in sorted(
            t.items(), key=lambda kv: repr(kv[0]))]
        return {"w": enc(self._w), "rel": enc(self._rel),
                "coal": [[[k[0], list(k[1])], list(v)]
                         for k, v in sorted(self._coal.items(),
                                            key=lambda kv: repr(kv[0]))],
                "feat": enc(self._feat),
                "features": {c: list(f) for c, f in self._features.items()},
                "peak": enc(self._peak), "version": dict(self._version),
                "retired": sorted(self._retired),
                "seen": list(self._seen), "history": list(self.history)}

    def restore(self, st):
        dec = lambda rows: {tuple(k): list(v) for k, v in rows}
        self._w = dec(st.get("w", []))
        self._rel = dec(st.get("rel", []))
        self._coal = {(k[0], tuple(k[1])): list(v)
                      for k, v in st.get("coal", [])}
        self._feat = dec(st.get("feat", []))
        self._features = {c: tuple(f)
                          for c, f in st.get("features", {}).items()}
        self._peak = dec(st.get("peak", []))
        self._version = dict(st.get("version", {}))
        self._retired = set(st.get("retired", []))
        self._seen = dict.fromkeys(st.get("seen", []), True)
        self.history = list(st.get("history", []))


def _predict(state_index, key, min_n):
    """Predicted error for an outcome key from an indexed snapshot, or
    None when the snapshot has fewer than min_n samples for it."""
    v = state_index.get(key)
    if v is None or v[0] < min_n:
        return None
    return v[1] / v[0]


def _index(state):
    idx = {}
    for k, v in state.get("w", []):
        idx[("cell", k[0], k[1])] = v
    for k, v in state.get("rel", []):
        idx[("rel", k[0], k[1], k[2])] = v
    for k, v in state.get("coal", []):
        idx[("coal", k[0], tuple(k[1]))] = v
    return idx


class OrganizationalRecall:
    """Calibrated contextual recall of organizational knowledge (H4).

    The caller reports each verified outcome with observe(key, error);
    key is ("cell", context, cell), ("rel", context, consumer, provider)
    or ("coal", context, (cells...)), matching what it recorded in the
    Directory. This component:

    - snapshots the Directory's state for the current regime into
      DevelopmentalMemory (kind "organization") after a quiet period,
      every snap_every outcomes, with its reference error;
    - detects a drop: mean error over the last `window` outcomes worse
      than the current regime's reference by more than `drop`;
    - ranks other snapshots by how well they predict recent outcomes;
    - loads the best candidate and REVALIDATES it on the next `reval`
      outcomes: accepted only if at least min_scored outcomes were
      predictable and mean(predicted - observed) >= -margin (the
      recalled knowledge is not over-confident); otherwise the next
      candidate, then the saved current state and a new regime.

    Constants are the frozen H4 values (doc 138: WIN 150, DROP 0.12,
    REVAL 80, margin 0.08, 40 scored, 2 candidates, snapshot every 500
    after 1000 quiet). Recall never grants authority or budget; ops are
    counted on the Directory for the caller to charge.
    """

    def __init__(self, directory, memory, *, window=150, drop=0.12,
                 reval=80, margin=0.08, min_scored=40, max_candidates=2,
                 snap_every=500, quiet=1000, ref_window=500, min_n=4.0,
                 epoch=None):
        self.d = directory
        self.mem = memory
        self.window, self.drop, self.reval_n = window, drop, reval
        self.margin, self.min_scored = margin, min_scored
        self.max_candidates = max_candidates
        self.snap_every, self.quiet, self.min_n = snap_every, quiet, min_n
        self.epoch = epoch
        self.recent = deque(maxlen=window)
        self.hist = deque(maxlen=window)
        self.ref = deque(maxlen=ref_window)
        self.regime, self.next_regime = 0, 1
        self.t = self.since = 0
        self.reval = None
        self.stats = {"snapshots": 0, "detections": 0, "recalls": 0,
                      "rejected": 0, "new_regimes": 0, "reval_outcomes": 0}

    def _trace(self, regime):
        for t in self.mem.organization_traces(self.epoch):
            if t["regime"] == regime:
                return t
        return None

    def observe(self, key, error, cycle):
        """One verified outcome. Returns an event name or None:
        'snapshot', 'detected', 'recalled', 'rejected', 'new_regime'."""
        error = Directory._check(error)
        self.t += 1
        self.since += 1
        self.recent.append(error)
        self.hist.append((tuple(key) if key[0] != "coal"
                          else (key[0], key[1], tuple(sorted(key[2]))), error))
        self.ref.append(error)
        if self.reval is not None:
            return self._reval_step(key, error, cycle)
        event = None
        if self.since >= self.quiet and self.t % self.snap_every == 0:
            contexts = sorted({k[1] for k, _ in self.hist})
            self.mem.archive_organization(
                self.regime, self.d.state(), contexts, cycle,
                ref=sum(self.ref) / len(self.ref), epoch=self.epoch)
            self.stats["snapshots"] += 1
            event = "snapshot"
        cur = self._trace(self.regime)
        if (cur is not None and len(self.recent) == self.window
                and self.since >= self.window
                and sum(self.recent) / self.window > cur["ref"] + self.drop):
            return self._on_drop(cycle)
        return event

    def _score(self, trace):
        idx = _index(trace["payload"])
        res = [abs(e - p) for k, e in self.hist
               for p in [_predict(idx, k, self.min_n)] if p is not None]
        self.d.ops += len(self.hist)
        return -sum(res) / len(res) if len(res) >= 10 else -9.0

    def _on_drop(self, cycle):
        self.stats["detections"] += 1
        self.since = 0
        cands = [t for t in self.mem.organization_traces(self.epoch)
                 if t["regime"] != self.regime]
        cands.sort(key=lambda t: -self._score(t))
        self.recent.clear()
        if not cands:
            self._new_regime()
            return "new_regime"
        self.reval = {"cands": cands[:self.max_candidates], "k": 0,
                      "n": 0, "sum": 0.0, "scored": 0,
                      "saved": self.d.state(),
                      "index": _index(cands[0]["payload"])}
        self.d.restore(cands[0]["payload"])
        return "detected"

    def _reval_step(self, key, error, cycle):
        v = self.reval
        self.stats["reval_outcomes"] += 1
        v["n"] += 1
        p = _predict(v["index"], self.hist[-1][0], self.min_n)
        if p is not None:
            v["sum"] += p - error
            v["scored"] += 1
        if v["n"] < self.reval_n:
            return None
        cand = v["cands"][v["k"]]
        if v["scored"] >= self.min_scored and \
                v["sum"] / v["scored"] >= -self.margin:
            self.reval = None
            self.regime, self.since = cand["regime"], 0
            self.recent.clear()
            self.mem.mark_used(cand["id"], cycle)
            self.stats["recalls"] += 1
            return "recalled"
        self.stats["rejected"] += 1
        v["k"] += 1
        v["n"] = v["scored"] = 0
        v["sum"] = 0.0
        if v["k"] < len(v["cands"]):
            nxt = v["cands"][v["k"]]
            v["index"] = _index(nxt["payload"])
            self.d.restore(nxt["payload"])
            return "rejected"
        self.d.restore(v["saved"])
        self.reval = None
        self._new_regime()
        return "new_regime"

    def state(self):
        """JSON-compatible recall state (checkpoint). The Directory and
        DevelopmentalMemory are checkpointed by their own owners."""
        rv = None
        if self.reval is not None:
            rv = {k: v for k, v in self.reval.items()
                  if k not in ("cands", "index")}
            rv["cand_ids"] = [t["id"] for t in self.reval["cands"]]
        return {"recent": list(self.recent),
                "hist": [[list(k[:2]) + ([list(k[2])] if k[0] == "coal"
                                         else list(k[2:])), e]
                         for k, e in self.hist],
                "ref": list(self.ref), "regime": self.regime,
                "next_regime": self.next_regime, "t": self.t,
                "since": self.since, "reval": rv, "stats": dict(self.stats)}

    def restore(self, st):
        self.recent = deque(st["recent"], maxlen=self.window)
        self.hist = deque(((tuple(k[:2]) + (tuple(k[2]),) if k[0] == "coal"
                            else tuple(k)), e) for k, e in st["hist"])
        self.hist = deque(self.hist, maxlen=self.window)
        self.ref = deque(st["ref"], maxlen=self.ref.maxlen)
        self.regime, self.next_regime = st["regime"], st["next_regime"]
        self.t, self.since = st["t"], st["since"]
        self.stats = dict(st["stats"])
        self.reval = None
        rv = st.get("reval")
        if rv is not None:
            cands = [self.mem.traces[i] for i in rv["cand_ids"]
                     if i in self.mem.traces]
            if len(cands) == len(rv["cand_ids"]):
                self.reval = dict(rv, cands=cands,
                                  index=_index(cands[rv["k"]]["payload"]))
                del self.reval["cand_ids"]
            else:                 # a candidate was evicted: abandon safely
                self.d.restore(rv["saved"])
                self._new_regime()

    def _new_regime(self):
        self.regime, self.next_regime = self.next_regime, self.next_regime + 1
        self.since = 0
        self.stats["new_regimes"] += 1
