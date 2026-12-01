"""Contextual developmental memory (doc 91). Domain-free.

Retired, pruned or failed learning units leave COMPRESSED, INDEXED
traces carrying the conditions of their success, failure and
retirement, so history shapes future development without keeping
inactive units in computation.

Lifecycle of a unit:
  active / dormant   in the organization (Organization / Forest)
  latent trace       here: compressed weights and/or context +
                     outcome; restorable (recall) or advisory
                     (penalty), never executed
  evicted            removed when its expected value is negative or
                     capacity binds (value-ranked eviction)

Three kinds of trace:
  unit     an archived cell: compressed weights + the keys it served +
           its error profile + why it left (reuse: restore instead of
           relearning; Ryan et al. 2015 silent engrams; progressive /
           archived modules, Rusu et al. 2016; MAP-Elites stepping
           stones, Mouret & Clune 2015)
  failure  an operation that failed in a context (negative knowledge,
           tabu search, Glover 1989; failure-aware search) -> a SOFT,
           context-conditioned, decaying penalty, never a hard ban
  success  an operation that worked in a context (counter-evidence
           that weakens a failure trace: reconsolidation, Nader et al.
           2000)

Over-constraint guard (search lock-in): penalties are conditioned on
context (key overlap and environment epoch), decay with age
(half-life), never block every attempt (a suppressed operation is
re-tried every `explore_every` queries: extinction is suppression,
not erasure, Bouton 2004), and a retry that succeeds weakens the
trace and is counted as a FALSE SUPPRESSION, the metric that says
whether memory is over-constraining.

Retention: V_retain(m) = E[S_reuse + S_avoid] - C_retain - C_retrieve,
estimated per trace from its own credited savings (reuse and
avoidance are reported back by the caller, in the caller's cost
units) with a weak prior. Traces with V < 0 are evicted; above
capacity the lowest-V traces go first.

The caller decides what a "context" is: `keys` (responsibilities the
unit or operation concerned), an optional `profile` {key: error},
and an optional `epoch` (environment version; doc 70 epochs). This
module never sees a domain.
"""
import json

__all__ = ["DevelopmentalMemory", "compress", "decompress"]


def compress(snapshot, digits=3):
    """Lossy compression of a weight snapshot: floats rounded to
    `digits` decimals (cheap, deterministic, measurable size)."""
    def r(v):
        if isinstance(v, float):
            return round(v, digits)
        if isinstance(v, list):
            return [r(x) for x in v]
        if isinstance(v, dict):
            return {k: r(x) for k, x in v.items()}
        return v
    return r(snapshot)


def decompress(payload):
    return json.loads(json.dumps(payload))


def _size(obj):
    return len(json.dumps(obj, default=str))


def _jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


class DevelopmentalMemory:
    def __init__(self, capacity=200, half_life=50.0, explore_every=4,
                 match=0.5, skip_above=0.5, retain_cost_per_kb=1.0,
                 retrieve_cost=1.0, prior_value=50.0, horizon=100.0):
        self.capacity = capacity
        self.half_life = float(half_life)
        self.explore_every = explore_every
        self.match = match
        self.skip_above = skip_above
        self.retain_cost_per_kb = retain_cost_per_kb
        self.retrieve_cost = retrieve_cost
        self.prior_value = prior_value
        self.horizon = horizon
        self.traces = {}
        self._next = 0
        self.queries = {}          # signature -> count (explore schedule)
        self.stats = {"recorded": 0, "recalls": 0, "recall_hits": 0,
                      "skips": 0, "explores": 0, "false_suppressions": 0,
                      "evicted": 0, "reuse_saved": 0.0,
                      "avoid_saved": 0.0}

    # ---------------- recording ----------------
    def _add(self, kind, keys, cycle, **fields):
        tid = "m%d" % self._next
        self._next += 1
        t = {"id": tid, "kind": kind, "keys": sorted(keys),
             "cycle": cycle, "last_used": cycle, "uses": 0,
             "saved": 0.0, "confidence": 1.0}
        t.update(fields)
        t["size"] = _size(t)
        self.traces[tid] = t
        self.stats["recorded"] += 1
        return t

    def archive_unit(self, unit_id, snapshot, keys, cycle, reason,
                     profile=None, epoch=None, digits=3):
        """A unit leaves active computation: keep a latent trace."""
        return self._add("unit", keys, cycle, unit=unit_id,
                         payload=compress(snapshot, digits) if snapshot
                         else None, reason=reason,
                         profile=dict(profile or {}), epoch=epoch)

    def record_failure(self, op, keys, cycle, rel_change=None,
                       epoch=None, detail=None):
        """An operation did not pay in this context."""
        for t in self._matching("failure", op, keys, epoch):
            t["confidence"] = min(1.0, t["confidence"] + 0.5)
            t["cycle"] = cycle               # refresh: seen again
            return t
        return self._add("failure", keys, cycle, op=op, epoch=epoch,
                         rel_change=rel_change, detail=detail)

    def record_success(self, op, keys, cycle, rel_change=None,
                       epoch=None):
        """An operation paid in this context. Weakens matching failure
        traces (reconsolidation); a success right after a penalty-
        driven explore counts as a false suppression."""
        weakened = 0
        for t in self._matching("failure", op, keys, epoch):
            if self._strength(t, cycle) > 0:
                weakened += 1
            t["confidence"] *= 0.25
        if weakened:
            self.stats["false_suppressions"] += 1
        return self._add("success", keys, cycle, op=op, epoch=epoch,
                         rel_change=rel_change)

    # ---------------- use ----------------
    def _matching(self, kind, op, keys, epoch):
        return [t for t in self.traces.values()
                if t["kind"] == kind and t.get("op") == op
                and t.get("epoch") == epoch
                and _jaccard(t["keys"], keys) >= self.match]

    def _strength(self, t, cycle):
        age = max(0, cycle - t["cycle"])
        return t["confidence"] * 0.5 ** (age / self.half_life)

    def penalty(self, op, keys, cycle, epoch=None):
        """Soft penalty in [0, 1] for re-trying `op` on `keys` now."""
        fails = self._matching("failure", op, keys, epoch)
        return max((self._strength(t, cycle) for t in fails), default=0.0)

    def should_skip(self, op, keys, cycle, epoch=None):
        """True when a fresh failure says this is likely futile here,
        except on every explore_every-th query (periodic re-test)."""
        p = self.penalty(op, keys, cycle, epoch)
        if p <= self.skip_above:
            return False
        sig = (op, tuple(sorted(keys)), epoch)
        n = self.queries.get(sig, 0) + 1
        self.queries[sig] = n
        if n % self.explore_every == 0:
            self.stats["explores"] += 1
            return False
        self.stats["skips"] += 1
        for t in self._matching("failure", op, keys, epoch):
            t["uses"] += 1
            t["last_used"] = cycle
        return True

    def credit_avoid(self, op, keys, saved, epoch=None):
        """Caller credits the compute a skip saved (S_avoid)."""
        for t in self._matching("failure", op, keys, epoch):
            t["saved"] += float(saved)
        self.stats["avoid_saved"] += float(saved)

    def recall(self, keys, cycle, profile=None, epoch=None):
        """Best latent unit for `keys` (key overlap, then profile
        closeness), or None. Counts a retrieval either way."""
        self.stats["recalls"] += 1
        best, score = None, -1.0
        for t in self.traces.values():
            if t["kind"] != "unit" or t.get("payload") is None:
                continue
            if epoch is not None and t.get("epoch") not in (None, epoch):
                continue
            j = _jaccard(t["keys"], keys)
            if j < self.match:
                continue
            s = j
            if profile and t.get("profile"):
                common = [k for k in profile if k in t["profile"]]
                if common:
                    d = sum(abs(profile[k] - t["profile"][k])
                            for k in common) / len(common)
                    s += 1.0 / (1.0 + d)
            if s > score:
                best, score = t, s
        if best is not None:
            self.stats["recall_hits"] += 1
            best["uses"] += 1
            best["last_used"] = cycle
        return best

    def credit_reuse(self, trace_id, saved):
        """Caller credits the reacquisition cost a recall saved."""
        t = self.traces.get(trace_id)
        if t is not None:
            t["saved"] += float(saved)
        self.stats["reuse_saved"] += float(saved)

    # ---------------- retention ----------------
    def value(self, t, cycle):
        """V_retain = E[S_reuse + S_avoid] - C_retain - C_retrieve over
        the horizon, from the trace's credited savings per cycle of
        life (prior_value stands in until evidence accrues)."""
        age = max(1, cycle - t["cycle"] + 1)
        rate = (t["saved"] + self.prior_value) / (age + 10.0)
        expected = rate * self.horizon * (
            self._strength(t, cycle) if t["kind"] == "failure" else 1.0)
        c_retain = self.retain_cost_per_kb * t["size"] / 1024.0 * self.horizon
        return expected - c_retain - self.retrieve_cost

    def evict(self, cycle):
        """Drop traces with negative value, then the lowest-value ones
        beyond capacity. Returns the evicted ids."""
        gone = [tid for tid, t in self.traces.items()
                if self.value(t, cycle) < 0]
        for tid in gone:
            del self.traces[tid]
        if len(self.traces) > self.capacity:
            ranked = sorted(self.traces,
                            key=lambda tid: self.value(self.traces[tid],
                                                       cycle))
            extra = ranked[:len(self.traces) - self.capacity]
            for tid in extra:
                del self.traces[tid]
            gone += extra
        self.stats["evicted"] += len(gone)
        return gone

    # ---------------- reporting / persistence ----------------
    def summary(self, cycle):
        kinds = {}
        for t in self.traces.values():
            kinds[t["kind"]] = kinds.get(t["kind"], 0) + 1
        return {"traces": len(self.traces), "by_kind": kinds,
                "storage_bytes": sum(t["size"] for t in self.traces.values()),
                "stats": dict(self.stats),
                "strongest_failures": sorted(
                    ({"op": t["op"], "keys": t["keys"],
                      "strength": round(self._strength(t, cycle), 3)}
                     for t in self.traces.values()
                     if t["kind"] == "failure"),
                    key=lambda x: -x["strength"])[:5]}

    def snapshot_state(self):
        return {"traces": self.traces, "next": self._next,
                "queries": [[list(k[:1]) + [list(k[1]), k[2]], v]
                            for k, v in self.queries.items()],
                "stats": self.stats}

    def restore_state(self, d):
        self.traces = dict(d.get("traces") or {})
        self._next = d.get("next", len(self.traces))
        self.queries = {(k[0], tuple(k[1]), k[2]): v
                        for k, v in d.get("queries") or []}
        self.stats.update(d.get("stats") or {})
