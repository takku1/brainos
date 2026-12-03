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

Three kinds of trace (plus "organization", doc 141: a regime's
Directory evidence for calibrated recall, see cognition.directory):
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
import math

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
        self._index = {}           # (kind, operation, epoch) -> ordered candidates
        self._next = 0
        self.queries = {}          # signature -> count (explore schedule)
        self.retests = {}          # attempt id -> exact context and failure ids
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
        self._index.setdefault((kind, t.get("op"), t.get("epoch")), {})[tid] = t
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
                       epoch=None, detail=None, evidence_id=None):
        """An operation did not pay in this context."""
        retest = self.retests.get(evidence_id)
        if retest and retest["signature"] == self._signature(op, keys, epoch):
            del self.retests[evidence_id]
        for t in self._matching("failure", op, keys, epoch):
            # Provenance deduplicates observations; it does not establish
            # statistical independence. Unattributed reports cannot refresh.
            seen = t.setdefault("evidence", [])
            if evidence_id is None or evidence_id in seen:
                return t
            seen.append(evidence_id)
            del seen[:-64]
            t["confidence"] = min(1.0, t["confidence"] + 0.5)
            t["cycle"] = cycle               # refresh: seen again
            return t
        return self._add("failure", keys, cycle, op=op, epoch=epoch,
                         rel_change=rel_change, detail=detail,
                         evidence=[] if evidence_id is None else [evidence_id])

    def record_success(self, op, keys, cycle, rel_change=None,
                       epoch=None, attempt_id=None):
        """An operation paid in this context. Weakens matching failure
        traces (reconsolidation); a success right after a penalty-
        driven explore counts as a false suppression."""
        fails = self._matching("failure", op, keys, epoch)
        retest = self.retests.get(attempt_id)
        linked = (retest is not None and retest["signature"] ==
                  self._signature(op, keys, epoch) and
                  cycle >= retest["cycle"])
        if linked:
            del self.retests[attempt_id]
        for t in fails:
            t["confidence"] *= 0.25
        if linked and any(t["id"] in retest["failures"] for t in fails):
            self.stats["false_suppressions"] += 1
        return self._add("success", keys, cycle, op=op, epoch=epoch,
                         rel_change=rel_change)

    # ---------------- use ----------------
    @staticmethod
    def _signature(op, keys, epoch):
        return (op, tuple(sorted(keys)), epoch)

    def _prune_metadata(self):
        # A shared bounded cleanup path for runtime use and checkpoint restore.
        self.queries = {sig: count for sig, count in self.queries.items()
                        if self._matching("failure", sig[0], sig[1], sig[2])}
        self.retests = {token: r for token, r in self.retests.items()
                        if any(tid in self.traces for tid in r["failures"])}
        self._trim_metadata()

    def _trim_metadata(self):
        for mapping in (self.queries, self.retests):
            while len(mapping) > self.capacity:
                del mapping[next(iter(mapping))]

    def _rebuild_index(self):
        self._index = {}
        for tid, t in self.traces.items():
            self._index.setdefault((t["kind"], t.get("op"),
                                    t.get("epoch")), {})[tid] = t

    def _matching(self, kind, op, keys, epoch):
        return [t for t in self._index.get((kind, op, epoch), {}).values()
                if _jaccard(t["keys"], keys) >= self.match]

    def _strength(self, t, cycle):
        age = max(0, cycle - t["cycle"])
        return t["confidence"] * 0.5 ** (age / self.half_life)

    def penalty(self, op, keys, cycle, epoch=None):
        """Soft penalty in [0, 1] for re-trying `op` on `keys` now."""
        fails = self._matching("failure", op, keys, epoch)
        return max((self._strength(t, cycle) for t in fails), default=0.0)

    def should_skip(self, op, keys, cycle, epoch=None, attempt_id=None):
        """True when a fresh failure says this is likely futile here,
        except on every explore_every-th query (periodic re-test)."""
        fails = self._matching("failure", op, keys, epoch)
        p = max((self._strength(t, cycle) for t in fails), default=0.0)
        if p <= self.skip_above:
            return False
        sig = self._signature(op, keys, epoch)
        n = self.queries.get(sig, 0) + 1
        self.queries[sig] = n
        if n % self.explore_every == 0:
            self.stats["explores"] += 1
            if attempt_id is not None:
                self.retests[attempt_id] = dict(
                    signature=sig, cycle=cycle,
                    failures=[t["id"] for t in fails])
            self._trim_metadata()
            return False
        self.stats["skips"] += 1
        for t in fails:
            t["uses"] += 1
            t["last_used"] = cycle
        self._trim_metadata()
        return True

    def credit_avoid(self, op, keys, saved, epoch=None):
        """Allocate one caller-estimated saving across matching traces."""
        saved = self._saving(saved)
        fails = self._matching("failure", op, keys, epoch)
        if not fails:
            return 0.0
        share = saved / len(fails)
        for i, t in enumerate(fails):
            t["saved"] += share if i < len(fails) - 1 else saved - share * i
        self.stats["avoid_saved"] += saved
        return saved

    def archive_organization(self, regime, state, keys, cycle, ref,
                             epoch=None):
        """Organizational knowledge for one regime (doc 141): a Directory
        evidence state plus its reference error. One trace per (regime,
        epoch): a newer snapshot of the same regime replaces the payload
        in place, keeping the trace's identity, uses and credited
        savings. Subject to the same retention value and eviction as
        every other trace; never executed."""
        for t in self.organization_traces(epoch):
            if t["regime"] == regime:
                t.update(payload=state, keys=sorted(keys), ref=float(ref),
                         cycle=cycle)
                t["size"] = _size(t)
                return t
        return self._add("organization", keys, cycle, regime=regime,
                         payload=state, ref=float(ref), epoch=epoch)

    def organization_traces(self, epoch=None):
        """Organization traces of this epoch (or with no epoch)."""
        return [t for (kind, _, ep), bucket in self._index.items()
                if kind == "organization" and (epoch is None or ep in (None, epoch))
                for t in bucket.values()]

    def mark_used(self, trace_id, cycle):
        t = self.traces.get(trace_id)
        if t is not None:
            t["uses"] += 1
            t["last_used"] = cycle
            self.stats["recall_hits"] += 1

    @staticmethod
    def _errors(profile, keys):
        return {k: profile[k] for k in keys if k in profile
                and isinstance(profile[k], (int, float))
                and not isinstance(profile[k], bool)
                and math.isfinite(profile[k]) and profile[k] >= 0}

    def recall(self, keys, cycle, profile=None, epoch=None, compatible=None):
        """Best compatible unit by similarity, then measured competence.

        Explicit profile closeness keeps its existing score; ties prefer
        coverage, lower error, freshness and stable identifiers. Counts a
        retrieval either way. The optional predicate receives the payload.
        """
        self.stats["recalls"] += 1
        keys = set(keys)
        best, score = None, None
        candidates = (t for (kind, _, ep), bucket in self._index.items()
                      if kind == "unit" and (epoch is None or ep in (None, epoch))
                      for t in bucket.values())
        for t in candidates:
            if t.get("payload") is None:
                continue
            if compatible is not None and not compatible(t["payload"]):
                continue
            j = _jaccard(t["keys"], keys)
            if j < self.match:
                continue
            s = j
            errors = self._errors(t.get("profile", {}), keys)
            if profile and t.get("profile"):
                target = self._errors(profile, profile)
                archived = self._errors(t["profile"], target)
                common = list(archived)
                if common:
                    d = sum(abs(target[k] - archived[k]) / len(common)
                            for k in common)
                    s += 1.0 / (1.0 + d)
            mean_error = sum(e / len(errors) for e in errors.values()) if errors else math.inf
            rank = (s, len(errors) / max(1, len(keys)), -mean_error,
                    t["cycle"], str(t.get("unit", "")), t["id"])
            if score is None or rank > score:
                best, score = t, rank
        if best is not None:
            self.stats["recall_hits"] += 1
            best["uses"] += 1
            best["last_used"] = cycle
        return best

    def credit_reuse(self, trace_id, saved):
        """Caller credits the reacquisition cost a recall saved."""
        saved = self._saving(saved)
        t = self.traces.get(trace_id)
        if t is None or t["kind"] not in ("unit", "organization"):
            return 0.0
        t["saved"] += saved
        self.stats["reuse_saved"] += saved
        return saved

    @staticmethod
    def _saving(saved):
        saved = float(saved)
        if not math.isfinite(saved) or saved < 0:
            raise ValueError("savings must be finite and nonnegative")
        return saved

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
        if gone:
            self._rebuild_index()
            self._prune_metadata()
        else:
            self._trim_metadata()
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
                "retests": self.retests,
                "queries": [[list(k[:1]) + [list(k[1]), k[2]], v]
                            for k, v in self.queries.items()],
                "stats": self.stats}

    def restore_state(self, d):
        self.traces = dict(d.get("traces") or {})
        self._rebuild_index()
        self._next = d.get("next", len(self.traces))
        self.queries = {(k[0], tuple(k[1]), k[2]): v
                        for k, v in d.get("queries") or []}
        self.retests = {}
        for token, saved in (d.get("retests") or {}).items():
            r = dict(saved)
            op, keys, epoch = r["signature"]
            r["signature"] = self._signature(op, keys, epoch)
            self.retests[token] = r
        self._prune_metadata()
        self.stats.update(d.get("stats") or {})
