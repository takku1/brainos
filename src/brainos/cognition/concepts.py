"""Revision-capable concept records and held-out abstraction refinement (doc 99).

Domain-free. Callers supply an opaque scope (for example, one information
source), JSON-encodable observations, action identifiers and measured outcomes
in utility units. Within a scope, a concept is a set of observation keys whose
outcome profile under actions is treated as one state: z = phi(h).

Refinement follows doc 99 section 4: a split or merge is accepted only when
held-out outcome prediction improves by more than an explicit complexity cost
per extra concept. Grouping by similarity alone is never accepted. Records keep
provenance (taught, retrieved, induced, verified), version, parent lineage and
evidence. A human-readable label is an interpretation, never evidence.
"""
import copy
import json
import math

__all__ = ["ConceptRefiner", "PROVENANCE"]

PROVENANCE = ("taught", "retrieved", "induced", "verified")


def _key(observation):
    return json.dumps(observation, sort_keys=True, allow_nan=False)


def _fit(samples, group_of):
    """Train means per (group, action), per action, and overall."""
    cells, actions, total = {}, {}, [0, 0.0]
    for key, action, outcome in samples:
        for table, k in ((cells, (group_of[key], action)), (actions, action)):
            n, s = table.get(k, (0, 0.0))
            table[k] = (n + 1, s + outcome)
        total[0] += 1
        total[1] += outcome
    return cells, actions, total


def _heldout_mse(train, test, group_of):
    cells, actions, total = _fit(train, group_of)
    overall = total[1] / total[0] if total[0] else 0.0
    err = 0.0
    for key, action, outcome in test:
        n, s = cells.get((group_of.get(key), action), (0, 0.0))
        if not n:
            n, s = actions.get(action, (0, 0.0))
        prediction = s / n if n else overall
        err += (outcome - prediction) ** 2
    return err / len(test)


class ConceptRefiner:
    MAX_KEYS = 64

    def __init__(self, *, complexity_cost=0.25, min_samples=24,
                 max_samples=4096):
        if not (math.isfinite(complexity_cost) and complexity_cost >= 0):
            raise ValueError("complexity cost must be finite and nonnegative")
        if min_samples < 4 or max_samples < min_samples:
            raise ValueError("invalid sample bounds")
        self.complexity_cost = complexity_cost
        self.min_samples = min_samples
        self.max_samples = max_samples
        self.samples = {}      # scope -> [[key, action, outcome], ...]
        self.assignment = {}   # scope -> {key: concept id}
        self.concepts = {}     # concept id -> record
        self.history = []
        self._next = 0

    # -- records ---------------------------------------------------------
    def _new(self, scope, members, provenance, parents=(), evidence=None):
        if provenance not in PROVENANCE:
            raise ValueError("unknown provenance")
        cid = f"c{self._next}"
        self._next += 1
        self.concepts[cid] = {
            "id": cid, "scope": scope, "members": sorted(members),
            "version": 1, "provenance": provenance, "status": "active",
            "parents": list(parents), "evidence": copy.deepcopy(evidence or {})}
        for key in members:
            self.assignment.setdefault(scope, {})[key] = cid
        return cid

    def active(self, scope=None):
        return [copy.deepcopy(c) for c in self.concepts.values()
                if c["status"] == "active" and (scope is None or c["scope"] == scope)]

    def concept_of(self, scope, observation):
        """Concept id for an observation, or None if the scope is unseen."""
        table = self.assignment.get(scope)
        if not table:
            return None
        key = _key(observation)
        if key in table:
            return table[key]
        # Unseen keys share the scope's oldest active concept until evidence
        # supports a distinction: start coarse, refine on evidence.
        return min((c for c in self.concepts.values()
                    if c["scope"] == scope and c["status"] == "active"),
                   key=lambda c: int(c["id"][1:]))["id"]

    def teach(self, scope, observations, *, evidence=None):
        """Record a supplied distinction. Still subject to held-out revision."""
        keys = {_key(o) for o in observations}
        if not keys:
            raise ValueError("a taught concept needs members")
        table = self.assignment.get(scope, {})
        for key in keys:
            old = table.get(key)
            if old is not None:
                rec = self.concepts[old]
                rec["members"] = [m for m in rec["members"] if m != key]
                rec["version"] += 1
                if not rec["members"]:
                    rec["status"] = "retired"
        cid = self._new(scope, keys, "taught", evidence=evidence)
        self.history.append({"op": "teach", "scope": scope, "concept": cid})
        return cid

    # -- evidence --------------------------------------------------------
    def record(self, scope, observation, action, outcome):
        if not isinstance(scope, str) or not scope \
                or not isinstance(action, str) or not action:
            raise ValueError("scope and action identifiers required")
        if not math.isfinite(outcome):
            raise ValueError("finite outcome required")
        key = _key(observation)
        rows = self.samples.setdefault(scope, [])
        rows.append([key, action, float(outcome)])
        del rows[:-self.max_samples]
        table = self.assignment.setdefault(scope, {})
        if key not in table:
            if not any(c["scope"] == scope and c["status"] == "active"
                       for c in self.concepts.values()):
                self._new(scope, [key], "induced")
            else:
                cid = self.concept_of(scope, observation)
                table[key] = cid
                rec = self.concepts[cid]
                rec["members"] = sorted(set(rec["members"]) | {key})

    # -- refinement ------------------------------------------------------
    def _candidates(self, train, keys):
        """Agglomerative partitions of keys by train outcome profile."""
        profile = {}
        for key, action, outcome in train:
            n, s = profile.setdefault(key, {}).get(action, (0, 0.0))
            profile[key][action] = (n + 1, s + outcome)
        groups = [[k] for k in sorted(keys)]
        out = [copy.deepcopy(groups)]

        def summary(group):
            agg = {}
            for k in group:
                for a, (n, s) in profile.get(k, {}).items():
                    m, t = agg.get(a, (0, 0.0))
                    agg[a] = (m + n, t + s)
            return agg

        while len(groups) > 1:
            sums = [summary(g) for g in groups]
            best = None
            for i in range(len(groups)):
                for j in range(i + 1, len(groups)):
                    shared = sums[i].keys() & sums[j].keys()
                    if shared:
                        d = sum((sums[i][a][1] / sums[i][a][0]
                                 - sums[j][a][1] / sums[j][a][0]) ** 2
                                for a in shared) / len(shared)
                    else:
                        d = math.inf
                    if best is None or d < best[0]:
                        best = (d, i, j)
            assert best is not None  # len(groups) > 1 guarantees a pair
            _, i, j = best
            groups[i] = sorted(groups[i] + groups[j])
            del groups[j]
            out.append(copy.deepcopy(groups))
        return out

    def refine(self):
        """Accept a held-out-better partition per scope; return changes."""
        changes = []
        for scope in sorted(self.samples):
            rows = self.samples[scope]
            keys = sorted(self.assignment.get(scope, {}))
            if len(rows) < self.min_samples or len(keys) < 2 \
                    or len(keys) > self.MAX_KEYS:
                continue
            train, test = rows[0::2], rows[1::2]
            current = {}
            for key in keys:
                current.setdefault(self.assignment[scope][key], []).append(key)
            current_groups = sorted(sorted(g) for g in current.values())

            def score(groups):
                group_of = {k: i for i, g in enumerate(groups) for k in g}
                return (_heldout_mse(train, test, group_of)
                        + self.complexity_cost * (len(groups) - 1))

            base = score(current_groups)
            options = self._candidates(train, keys)
            best = min(options, key=lambda g: (score(g), len(g)))
            gain = base - score(best)
            if gain <= 0 or sorted(sorted(g) for g in best) == current_groups:
                continue
            changes.append(self._apply(scope, best, gain, len(rows)))
        return changes

    def _apply(self, scope, groups, gain, n):
        old = {cid for cid in self.assignment[scope].values()}
        kept, created = [], []
        for group in groups:
            match = next((cid for cid in old
                          if sorted(self.concepts[cid]["members"]) == sorted(group)), None)
            if match is not None:
                kept.append(match)
                continue
            parents = sorted({self.assignment[scope][k] for k in group})
            created.append(self._new(scope, group, "induced", parents=parents,
                                     evidence={"heldout_gain": gain, "samples": n}))
        for cid in old - set(kept):
            rec = self.concepts[cid]
            rec["status"] = "retired"
            rec["version"] += 1
        change = {"op": "repartition", "scope": scope, "created": created,
                  "retired": sorted(old - set(kept)), "concepts": len(groups),
                  "heldout_gain": gain, "samples": n}
        self.history.append(change)
        return copy.deepcopy(change)

    # -- persistence -----------------------------------------------------
    def snapshot(self):
        return copy.deepcopy({
            "version": 1, "complexity_cost": self.complexity_cost,
            "min_samples": self.min_samples, "max_samples": self.max_samples,
            "samples": self.samples, "assignment": self.assignment,
            "concepts": self.concepts, "history": self.history, "next": self._next})

    @classmethod
    def restore(cls, data):
        data = copy.deepcopy(data)
        if data.get("version") != 1:
            raise ValueError("unsupported concept state")
        obj = cls(complexity_cost=data["complexity_cost"],
                  min_samples=data["min_samples"], max_samples=data["max_samples"])
        obj.samples, obj.assignment = data["samples"], data["assignment"]
        obj.concepts, obj.history, obj._next = data["concepts"], data["history"], data["next"]
        return obj
