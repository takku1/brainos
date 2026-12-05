"""Cell division (demo-only): start from ONE sensor and let it
self-divide on measured evidence. src/ has no net-spawning mechanism
(Forest growth only widens hidden units), so division lives here in
the demo and is labelled as such — never presented as a src feature.

Division rule (evidence, not a script): the best-measured parent may
divide when ALL hold —
  * it has actually trained (slots >= MIN_SLOTS) and measured finite
    probe error (research data, not age alone),
  * it shows specialization pressure: either its per-regime
    competence spread (best vs worst campaign MSE) exceeds
    REGIME_SPREAD, or its input-gain mask has concentrated
    (max-min gain > FOCUS_SPREAD) — one sensor straining to cover
    regimes/signals it cannot serve equally,
  * cooldown since last division elapsed, and population < MAX_POP.
The child inherits the parent's weights (snapshot/restore), then a
small deterministic perturbation; the framework trains it like any
other cell, and evidence decides whether it earns slots. Lineage is
recorded (parent, born cycle, reason, evidence) and journaled by
the server as an operator-division event.
"""
import hashlib
import random

from brainos.ecology.nets import TinyNet

MIN_SLOTS = 3
MIN_CYCLE = 3
COOLDOWN = 3
REGIME_SPREAD = 0.05
FOCUS_SPREAD = 0.12
MAX_POP = 8
PERTURB = 0.03


def _seed(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return eff % (2 ** 31)


STRUCT_ADD_COST = 1000   # governed structural charge (demo-local)


class DivisionController:
    def __init__(self, max_pop=MAX_POP):
        self.max_pop = max_pop  # int, or callable -> current cap
        self.last_division_cycle = -10 ** 9
        self.lineage = []  # {child, parent, born, reason, evidence}
        # Optional governance hook set by the server:
        # governor(operation, net_id, cost) must raise Refused to
        # block the mutation (Gate A: no unpermitted structural ops).
        self.governor = None

    def cap(self):
        return int(self.max_pop() if callable(self.max_pop)
                   else self.max_pop)

    def register_child(self, forest, child, parent_id, born, reason="",
                       evidence=None, governed=True):
        """Register a child through the CORE population API
        (Forest.add_net maintains every registry + journals
        cell-added). Demo keeps only lineage bookkeeping here."""
        if governed and self.governor is not None:
            self.governor("add-cell", child.id, STRUCT_ADD_COST)
        child.parent = parent_id
        child.born_cycle = born
        forest.add_net(child, sponsor_id=parent_id)
        rec = {"child": child.id, "parent": parent_id, "born": born,
               "reason": reason, "evidence": evidence or {}}
        self.lineage.append(rec)
        return rec

    def note_id(self, net_id):
        """Record an id that left the population (prune, suspend,
        retire) so it is never allocated again. Without this, pruning
        a founder before any child exists let the next child reuse its
        name (observed: pruned n2 reborn as n2)."""
        if isinstance(net_id, str) and net_id[1:].isdigit():
            self._id_highwater = max(getattr(self, "_id_highwater", 0),
                                     int(net_id[1:]))

    def _next_id(self, forest):
        # IDs are identities, never recycled: a pruned n3 and a
        # later n3 would be two different nodes sharing one name,
        # corrupting lineage, history, and checkpoints (observed
        # live: n3 and n4 each born twice). Derive from every id
        # ever used — live nets, lineage, and this controller's
        # own monotonic counter — so ids only move forward.
        used = [n.id for n in forest.nets]
        used += [r.get("child") for r in self.lineage]
        used += [getattr(self, "_id_highwater", 0)]
        nums = []
        for u in used:
            if isinstance(u, int):
                nums.append(u)
            elif isinstance(u, str) and u[1:].isdigit():
                nums.append(int(u[1:]))
        nxt = (max(nums) + 1) if nums else len(forest.nets)
        self._id_highwater = nxt
        return "n%d" % nxt

    def divide(self, forest, parent, reason, evidence):
        """Create + register one child of parent. Returns lineage rec."""
        child_id = self._next_id(forest)
        child = TinyNet(child_id, parent.n_in, parent.n_hidden,
                        _seed("division", parent.id, forest.cycle))
        child.restore(parent.snapshot())  # inherit learned weights
        rng = random.Random(_seed("perturb", child_id, forest.cycle))
        child.w1 = [[w + rng.gauss(0, PERTURB) for w in row]
                    for row in child.w1]
        child.w2 = [w + rng.gauss(0, PERTURB) for w in child.w2]
        child.mask = [m + rng.gauss(0, PERTURB) for m in child.mask]
        child.changed()
        # Inheritance is not experience: child must earn its own slots.
        child.experience = 0
        rec = self.register_child(forest, child, parent.id,
                                  forest.cycle, reason, evidence)
        self.last_division_cycle = forest.cycle
        return rec

    def maybe_divide(self, forest, competence=None):
        """Evaluate the rule against current measured state.
        competence = science competence {net_id: {regime: mse|None}}.
        Returns a lineage record, or None (with no side effects)."""
        if len(forest.nets) >= self.cap():
            return None
        if forest.cycle < MIN_CYCLE:
            return None
        if forest.cycle - self.last_division_cycle < COOLDOWN:
            return None
        competence = competence or {}
        best, best_ev = None, None
        for net in forest.nets:
            mse = forest.probe.get(net.id)
            if mse is None or mse != mse or mse in (float("inf"),
                                                    float("-inf")):
                continue
            if forest.slot_counts.get(net.id, 0) < MIN_SLOTS:
                continue
            per_regime = [v for v in (competence.get(net.id) or {})
                          .values() if v is not None]
            spread = (max(per_regime) - min(per_regime)
                      if len(per_regime) >= 2 else None)
            gains = net.gains()
            focus = max(gains) - min(gains) if gains else 0.0
            if spread is not None and spread > REGIME_SPREAD:
                reason, ev = "regime-specialization", {
                    "regime_spread": spread, "probe_mse": mse,
                    "focus_spread": focus}
            elif focus > FOCUS_SPREAD:
                reason, ev = "signal-focus", {
                    "focus_spread": focus, "probe_mse": mse,
                    "regime_spread": spread}
            else:
                continue
            if best is None or mse < best_ev["probe_mse"]:
                best, best_ev = net, dict(ev, _reason=reason)
        if best is None:
            return None
        reason = best_ev.pop("_reason")
        return self.divide(forest, best, reason, best_ev)
