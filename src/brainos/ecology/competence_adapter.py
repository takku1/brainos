"""Staged adapter from discovered distinctions to Forest competence (doc 126).

Domain-free. A caller supplies, per context, an observable *signature*: a
flat mapping from attribute names to JSON values (for example a telemetry
descriptor). Signatures are observation schema, never hidden truth. The
adapter turns evidence about how each live Forest cell serves a context into
a routing key, and that key into Forest decisions.

Keying:

- ``concepts``: each attribute is one ConceptRefiner scope. Attribute values
  are grouped into concepts only when held-out outcome prediction improves
  (cognition/concepts.py, used unchanged). The routing key is the tuple of
  concepts of the *informative* scopes, those with at least two active
  concepts. An unseen combination of seen attribute values therefore maps to
  an existing key. This is the only route by which the adapter can serve
  observation keys it never saw.
- ``raw``: the routing key is the exact signature. This is the tabular
  control: identical machinery, no discovered distinctions, no
  generalization to unseen signatures.

Optional ``raw_fallback=True`` (default False) keeps an exact-key path when
no informative marginal scope exists AND prior repeated-context evidence
qualifies it against pooled loss-profile prediction. The validation is
metered. This mitigates known-key conceptual collapse, not generalization
to unseen interactions; doc 131 preserves its negative results.

Stages (each includes the previous):

- ``off`` (default): every method returns the Forest's native behaviour and
  nothing is measured, charged or journaled.
- ``observe``: before a context trains, every live cell's held-probe loss on
  it is measured and recorded as concept evidence ("shadow mode"; Forest
  competence is unchanged).
- ``route``: deployment for a signature picks the cell with the lowest mean
  measured loss among remembered contexts that share its key; unknown keys
  fall back to ``Forest.deploy_choice()`` or, when the caller asks for the
  factored raw control, to per-attribute-value evidence without grouping.
- ``curriculum``: training is routed too. Each key owns one cell, preferring
  a cell no other live key owns; only the owner trains on that key's context.

Every effectful operation (measure, refine, route, deploy) runs through
``kernel.governance.governed``: permit, hold the declared cap, execute,
charge, release, journal. Execution is pure; adapter state is committed only
after the charge succeeds, so a refused hold leaves the adapter unchanged.
Measurement is charged as real inference (samples x parameters per cell);
refinement, routing and bookkeeping are *declared* proxy flops, stated here
and in ``costs()``, not measured processor work.
"""
import copy
import json
import math

from ..cognition.concepts import ConceptRefiner
from ..kernel.contracts import Refused
from ..kernel.governance import governed

__all__ = ["CompetenceAdapter", "STAGES", "KEYINGS"]

STAGES = ("off", "observe", "route", "curriculum")
KEYINGS = ("concepts", "raw")
SNAPSHOT_VERSION = 1


def _canonical(signature):
    """Validate a signature and return its canonical JSON text."""
    if not isinstance(signature, dict) or not signature:
        raise ValueError("signature must be a non-empty mapping")
    for name in signature:
        if not isinstance(name, str) or not name:
            raise ValueError("signature attributes must be non-empty strings")
    return json.dumps(signature, sort_keys=True, allow_nan=False)


class CompetenceAdapter:
    def __init__(self, forest, *, stage="off", keying="concepts",
                 refiner=None, refine_every=8, memory=256,
                 target="competence-adapter", budget_id=None,
                 refine_unit=1, route_cost=8, raw_fallback=False):
        if stage not in STAGES:
            raise ValueError("unknown stage: %r" % (stage,))
        if keying not in KEYINGS:
            raise ValueError("unknown keying: %r" % (keying,))
        if type(refine_every) is not int or refine_every < 1:
            raise ValueError("refine_every must be a positive integer")
        if type(memory) is not int or memory < 1:
            raise ValueError("memory must be a positive integer")
        if type(route_cost) is not int or route_cost < 1:
            raise ValueError("route_cost must be a positive integer")
        if type(refine_unit) is not int or refine_unit < 1:
            raise ValueError("refine_unit must be a positive integer")
        if refiner is not None and keying != "concepts":
            raise ValueError("a refiner is only used with concept keying")
        if type(raw_fallback) is not bool or (raw_fallback and keying != "concepts"):
            raise ValueError("raw_fallback requires a boolean and concept keying")
        self.forest = forest
        self.stage = stage
        self.keying = keying
        self.refiner = (refiner if refiner is not None else ConceptRefiner()) \
            if keying == "concepts" else None
        self.refine_every = refine_every
        self.memory = memory
        self.target = target
        # None: charge whatever budget the Forest trains on at call time, so
        # adapter overhead and training draw from one finite pool.
        self.budget_id = budget_id
        self.refine_unit = refine_unit
        self.route_cost = route_cost
        self.raw_fallback = raw_fallback
        self.fallback_evidence = {"active": False, "pairs": 0,
                                  "raw_error": None, "coarse_error": None}
        self.entries = []      # bounded [{"sig": {...}, "losses": {nid: mse}}]
        self.owners = {}       # routing key -> owner cell id
        self.observed = 0
        self.charged = {}      # operation -> declared/measured flops charged
        self.changes = []      # bounded refinement history (newest last)

    # -- stage gates -------------------------------------------------------
    def at_least(self, stage):
        return STAGES.index(self.stage) >= STAGES.index(stage)

    # -- keys --------------------------------------------------------------
    def informative_scopes(self):
        if self.refiner is None:
            return []
        counts = {}
        for rec in self.refiner.active():
            counts[rec["scope"]] = counts.get(rec["scope"], 0) + 1
        return sorted(s for s, n in counts.items() if n >= 2)

    def key_of(self, signature):
        """Routing key for a signature under the current distinctions."""
        text = _canonical(signature)
        if self.keying == "raw" or (self.raw_fallback
                and self.fallback_evidence["active"] and not self.informative_scopes()):
            return "raw:" + text
        parts = []
        for scope in self.informative_scopes():
            if scope not in signature:
                parts.append([scope, None])
                continue
            parts.append([scope, self.refiner.concept_of(scope, signature[scope])])
        return "concepts:" + json.dumps(parts)

    # -- evidence over remembered contexts --------------------------------
    def _live(self):
        return [n.id for n in self.forest.nets]

    def _stats(self, key, keyed=None):
        """Mean measured loss per live cell over remembered contexts of key."""
        live = set(self._live())
        sums, counts = {}, {}
        rows = keyed if keyed is not None else [
            (self.key_of(e["sig"]), e) for e in self.entries]
        for k, entry in rows:
            if k != key:
                continue
            for nid, loss in entry["losses"].items():
                if nid in live:
                    sums[nid] = sums.get(nid, 0.0) + loss
                    counts[nid] = counts.get(nid, 0) + 1
        return {nid: sums[nid] / counts[nid] for nid in sums}

    def _best(self, stats):
        order = {nid: i for i, nid in enumerate(self._live())}
        return min(stats, key=lambda nid: (stats[nid], order[nid]))

    def _owner_for(self, key, keyed):
        """Owner of key: kept while live; otherwise assign by evidence,
        preferring a cell that no other live key owns. Pure: returns the
        new owner table without mutating the adapter."""
        live = self._live()
        live_keys = {k for k, _ in keyed} | {key}
        owners = {k: v for k, v in self.owners.items()
                  if k in live_keys and v in live}
        if key in owners:
            return owners[key], owners
        stats = self._stats(key, keyed)
        if not stats:
            # No remembered context of this key: use every remembered one.
            sums, counts = {}, {}
            for _, entry in keyed:
                for nid, loss in entry["losses"].items():
                    if nid in live:
                        sums[nid] = sums.get(nid, 0.0) + loss
                        counts[nid] = counts.get(nid, 0) + 1
            stats = {nid: sums[nid] / counts[nid] for nid in sums}
        if not stats:
            stats = {nid: 0.0 for nid in live}
        taken = set(owners.values())
        free = {nid: v for nid, v in stats.items() if nid not in taken}
        owners[key] = self._best(free or stats)
        return owners[key], owners

    # -- governed boundary -------------------------------------------------
    def _budget(self):
        return self.budget_id if self.budget_id is not None else self.forest.budget_id

    def _governed(self, operation, cap, do, fields):
        f = self.forest
        cap = int(cap)
        if cap < 1:
            raise ValueError("adapter operations are always priced")
        result = governed(
            f.store, f.budgets, f.authority, f.principal, self._budget(),
            kind="task", target=self.target, operation=operation,
            cap={"flops": cap}, cost={"flops": cap}, fail_cost={"flops": cap},
            do=do, journal=lambda res, actual: (
                "competence-adapter", dict(fields, operation=operation,
                                           stage=self.stage, keying=self.keying)))
        self.charged[operation] = self.charged.get(operation, 0) + cap
        return result

    # -- declared costs ----------------------------------------------------
    def measure_cost(self, n_probe):
        """Inference on every live cell (samples x parameters) plus the
        declared bookkeeping proxy (remembered contexts x cells)."""
        params = sum(n.n_params() for n in self.forest.nets)
        return int(n_probe) * params + (len(self.entries) + 1) * len(self.forest.nets)

    def refine_cost(self):
        """Declared proxy for one refinement: rows x keys^2 per scope."""
        if self.refiner is None:
            return 0
        total = 0
        for scope, rows in self.refiner.samples.items():
            keys = len(self.refiner.assignment.get(scope, {}))
            total += len(rows) * max(1, keys) ** 2
        return max(1, total * self.refine_unit)

    def costs(self):
        return {"measure": "probe samples x sum(cell parameters) + memory x cells "
                           "(inference measured, bookkeeping declared)",
                "refine": "sum over scopes of rows x keys^2 x refine_unit (declared)",
                "route": "route_cost per decision (declared)",
                "deploy": "route_cost per decision (declared)",
                "validate-fallback": "memory contexts x live cells (declared, opt-in)"}

    def cycle_bound(self, signature, n_probe):
        """Upper bound on adapter charges for the next observe+route cycle
        on a context with this signature."""
        if not self.at_least("observe"):
            return 0
        bound = self.measure_cost(n_probe)
        if self.refiner is not None and (self.observed + 1) % self.refine_every == 0:
            n = len(self.forest.nets)
            total = 0
            for scope in set(self.refiner.samples) | set(signature):
                rows = len(self.refiner.samples.get(scope, ())) + n
                keys = len(self.refiner.assignment.get(scope, {})) + 1
                total += min(rows, self.refiner.max_samples) * keys ** 2
            bound += max(1, total * self.refine_unit)
        if self.at_least("curriculum"):
            bound += self.route_cost
        if self.raw_fallback and (self.observed + 1) % self.refine_every == 0:
            bound += min(self.memory, len(self.entries) + 1) * len(self.forest.nets)
        return bound

    def _qualify_fallback(self):
        """Prequential comparison: predict each repeated signature's loss
        profile from PRIOR rows only. Raw keying is admitted only when its
        prediction error beats the uninformative pooled representation.
        This is a bounded validation proxy, not held-out task qualification.
        """
        live = set(self._live())
        raw_sum, raw_n, pooled, pooled_n = {}, {}, {}, {}
        raw_error = coarse_error = 0.0
        pairs = 0
        for entry in self.entries:
            key = _canonical(entry["sig"])
            losses = {n: v for n, v in entry["losses"].items() if n in live}
            if key in raw_n:
                for nid, value in losses.items():
                    if nid in raw_sum[key] and pooled_n.get(nid):
                        raw_error += (value - raw_sum[key][nid] / raw_n[key][nid]) ** 2
                        coarse_error += (value - pooled[nid] / pooled_n[nid]) ** 2
                        pairs += 1
            sums, counts = raw_sum.setdefault(key, {}), raw_n.setdefault(key, {})
            for nid, value in losses.items():
                sums[nid] = sums.get(nid, 0.0) + value
                counts[nid] = counts.get(nid, 0) + 1
                pooled[nid] = pooled.get(nid, 0.0) + value
                pooled_n[nid] = pooled_n.get(nid, 0) + 1
        active = (not self.informative_scopes() and pairs >= 12
                  and raw_error + 1e-5 < .9 * coarse_error)
        return {"active": active, "pairs": pairs,
                "raw_error": raw_error / pairs if pairs else None,
                "coarse_error": coarse_error / pairs if pairs else None}

    # -- stage operations --------------------------------------------------
    def observe(self, signature, probe):
        """Measure every live cell on a context's held probe (before it
        trains) and record the evidence. Returns refinement changes."""
        if not self.at_least("observe"):
            return []
        _canonical(signature)
        if not probe:
            raise ValueError("observation needs probe samples")
        nets = list(self.forest.nets)

        def measure():
            out = {}
            for net in nets:
                mse = net.evaluate(probe)["mse"]
                if not math.isfinite(mse):
                    raise Refused("non-finite cell loss on probe")
                out[net.id] = mse
            return out

        losses = self._governed(
            "measure", self.measure_cost(len(probe)), measure,
            {"cells": len(nets), "samples": len(probe)})
        # Commit only after the charge succeeded.
        self.entries.append({"sig": copy.deepcopy(signature), "losses": losses})
        del self.entries[:-self.memory]
        if self.refiner is not None:
            # Rotate the cell order by observation count so every
            # (value, cell) pair lands on both sides of the refiner's
            # alternating train/validation split (the doc 121 aliasing defect).
            order = [n.id for n in nets]
            shift = self.observed % len(order)
            order = order[shift:] + order[:shift]
            for scope in sorted(signature):
                for nid in order:
                    self.refiner.record(scope, signature[scope], nid, -losses[nid])
        self.observed += 1
        changes = []
        if self.refiner is not None and self.observed % self.refine_every == 0:
            snap = self.refiner.snapshot()
            candidate = ConceptRefiner.restore(snap)
            changes = self._governed(
                "refine", self.refine_cost(), candidate.refine,
                {"scopes": len(snap["samples"])})
            self.refiner = candidate
            self.changes.extend(changes)
            del self.changes[:-64]
        if self.raw_fallback and self.observed % self.refine_every == 0:
            evidence = self._governed(
                "validate-fallback", len(self.entries) * len(nets),
                self._qualify_fallback, {"contexts": len(self.entries)})
            self.fallback_evidence = evidence
        return changes

    def trainees(self, signature):
        """Cells to train on this context; None keeps the native pick."""
        if not self.at_least("curriculum"):
            return None
        key = self.key_of(signature)
        keyed = [(self.key_of(e["sig"]), e) for e in self.entries]

        def route():
            return self._owner_for(key, keyed)

        owner, owners = self._governed("route", self.route_cost, route,
                                       {"key": key})
        self.owners = owners
        return [owner]

    def _factored_stats(self, signature):
        """Per-cell loss averaged over attributes: for each attribute value
        of the signature, the mean loss over remembered contexts sharing
        that exact value. Raw evidence, no discovered grouping."""
        live = set(self._live())
        per_attr = []
        for name in sorted(signature):
            sums, counts = {}, {}
            for entry in self.entries:
                if entry["sig"].get(name) != signature[name]:
                    continue
                for nid, loss in entry["losses"].items():
                    if nid in live:
                        sums[nid] = sums.get(nid, 0.0) + loss
                        counts[nid] = counts.get(nid, 0) + 1
            if sums:
                per_attr.append({nid: sums[nid] / counts[nid] for nid in sums})
        if not per_attr:
            return {}
        shared = set.intersection(*(set(s) for s in per_attr))
        return {nid: sum(s[nid] for s in per_attr) / len(per_attr) for nid in shared}

    def deploy_choice(self, signature, fallback="global"):
        """Cell to deploy for a context known only by its signature.

        A key with remembered evidence deploys its lowest-loss cell. An
        unknown key falls back to ``Forest.deploy_choice()`` ("global") or,
        for the factored raw control, to per-attribute-value evidence
        ("factored")."""
        if fallback not in ("global", "factored"):
            raise ValueError("unknown deployment fallback")
        if not self.at_least("route"):
            return self.forest.deploy_choice()
        key = self.key_of(signature)

        def choose():
            stats = self._stats(key)
            if not stats and fallback == "factored":
                stats = self._factored_stats(signature)
            return self._best(stats) if stats else None

        cost = self.route_cost * (1 + len(signature) if fallback == "factored" else 1)
        nid = self._governed("deploy", cost, choose,
                             {"key": key, "fallback": fallback})
        return nid if nid is not None else self.forest.deploy_choice()

    # -- readout and persistence -------------------------------------------
    def readout(self):
        keys = {}
        for e in self.entries:
            k = self.key_of(e["sig"])
            keys[k] = keys.get(k, 0) + 1
        return {"stage": self.stage, "keying": self.keying,
                "raw_fallback": self.raw_fallback,
                "fallback_evidence": dict(self.fallback_evidence),
                "observed": self.observed,
                "informative_scopes": self.informative_scopes(),
                "keys": keys, "owners": dict(self.owners),
                "charged": dict(self.charged),
                "changes": copy.deepcopy(self.changes[-8:])}

    def snapshot(self):
        return copy.deepcopy({
            "version": SNAPSHOT_VERSION, "stage": self.stage,
            "keying": self.keying,
            "refiner": self.refiner.snapshot() if self.refiner is not None else None,
            "refine_every": self.refine_every, "memory": self.memory,
            "target": self.target, "budget_id": self.budget_id,
            "refine_unit": self.refine_unit, "route_cost": self.route_cost,
            "raw_fallback": self.raw_fallback,
            "fallback_evidence": self.fallback_evidence,
            "entries": self.entries, "owners": self.owners,
            "observed": self.observed, "charged": self.charged,
            "changes": self.changes})

    @classmethod
    def restore(cls, forest, data):
        if not isinstance(data, dict) or data.get("version") != SNAPSHOT_VERSION:
            raise ValueError("unsupported competence adapter state")
        data = copy.deepcopy(data)
        refiner = (ConceptRefiner.restore(data["refiner"])
                   if data["refiner"] is not None else None)
        obj = cls(forest, stage=data["stage"], keying=data["keying"],
                  refiner=refiner, refine_every=data["refine_every"],
                  memory=data["memory"], target=data["target"],
                  budget_id=data["budget_id"], refine_unit=data["refine_unit"],
                  route_cost=data["route_cost"], raw_fallback=data.get("raw_fallback", False))
        obj.entries = data["entries"]
        obj.owners = data["owners"]
        obj.observed = int(data["observed"])
        obj.charged = data["charged"]
        obj.changes = data["changes"]
        obj.fallback_evidence = data.get("fallback_evidence", obj.fallback_evidence)
        return obj
