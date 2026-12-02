"""Developmental regulation v0: disagreement as developmental pressure.

Doc 71 A1 / doc 77. Disagreement between cells is a STIMULUS for
development, never by itself a reason to grow. This module answers,
domain-free and from measurements only:

1. What KIND of disagreement is this? (`diagnose`)
     conserve              actions agree (any numeric difference has
                           no consequence) and outcomes are acceptable
     alternative-approach  cells agree but are consistently wrong
     seek-information      too few observed outcomes to attribute the
                           disagreement, or it is unexplained by
                           accuracy and context (missing information)
     reweight              one cell is reliably more accurate
     specialize            each cell is right under different
                           conditions (context-dependent accuracy)
     unresolved            cells disagree persistently and NONE is
                           adequate: pressure for an experimental cell
2. Which responses could resolve it, cheapest first? (`propose`)
3. Which response, if any, is worth its cost? (`Regulator.select`)
   Growth must clear  G = E[dV] - C_growth - C_maintenance > 0, be
   affordable, follow PERSISTENT unresolved disagreement, and beat
   every cheaper alternative. Unknown value is not zero: an
   affordable bounded trial is allowed, otherwise defer. Nothing
   worth its cost -> abstain (conserve).

And `coherent_action`: the organism needs ACTIONABLE COHERENCE, not
unanimity. It picks one action by weighted support while keeping
every dissenting interpretation on record for later learning.

Proposals are records of the shared candidate contract
(ecology.valuation.candidate); estimators (benefit, uncertainty,
cost) are supplied by the caller per operation class, so unlike
classes are never silently compared as if identically measured.
"""
import math

from ..ecology.valuation import candidate, candidate_net, candidate_unknown
from ..kernel.proposals import knapsack_reference

__all__ = ["DIAGNOSES", "RESPONSES", "diagnose", "growth_value",
           "coherent_action", "propose", "Regulator"]

DIAGNOSES = ("conserve", "alternative-approach", "seek-information",
             "reweight", "specialize", "unresolved")

# diagnosis -> candidate operations, cheapest first
RESPONSES = {
    "conserve": ("abstain",),
    "alternative-approach": ("seek-information", "alternative-approach"),
    "seek-information": ("seek-information",),
    "reweight": ("reweight",),
    "specialize": ("specialize",),
    "unresolved": ("seek-information", "spawn-experimental"),
}
GROWTH_OPS = frozenset({"spawn-experimental", "alternative-approach"})


def _sq(p, y):
    return (p - y) ** 2


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def growth_value(expected_gain, c_growth, c_maintenance):
    """G = E[dV] - C_growth - C_maintenance (same units)."""
    return float(expected_gain) - float(c_growth) - float(c_maintenance)


def diagnose(preds, outcomes, act, contexts=None, loss=_sq,
             min_labeled=0.5, agree=0.9, margin=0.1, win=0.65,
             bad=None):
    """Classify the disagreement among cells over one window.

    preds:    {cell: [prediction per item]} (same length for all)
    outcomes: [observed outcome or None per item]
    act:      prediction -> discrete action (what the organism would
              DO); disagreement only matters where actions differ
    contexts: optional [context label per item] (conditions under
              which a cell may be right)
    bad:      error above which a cell is inadequate; default half the
              outcome variance (explains < 50% of it)
    Returns {"diagnosis", "evidence"}.
    """
    cells = sorted(preds)
    n = len(outcomes)
    if not cells or any(len(preds[c]) != n for c in cells):
        raise ValueError("every cell needs one prediction per item")
    acts = [[act(preds[c][i]) for c in cells] for i in range(n)]
    unanimous = [len(set(a)) == 1 for a in acts]
    agreement = sum(unanimous) / n if n else 1.0
    lab = [i for i in range(n) if outcomes[i] is not None]
    ev = {"items": n, "labeled": len(lab), "action_agreement": agreement}
    if n == 0 or len(lab) < min_labeled * n:
        return {"diagnosis": "seek-information",
                "evidence": dict(ev, reason="too few observed outcomes")}
    ys = [outcomes[i] for i in lab]
    my = _mean(ys)
    var = _mean((y - my) ** 2 for y in ys) or 1e-12
    bad = 0.5 * var if bad is None else bad
    err = {c: [loss(preds[c][i], outcomes[i]) for i in lab] for c in cells}
    mean_err = {c: _mean(err[c]) for c in cells}
    best = min(cells, key=lambda c: mean_err[c])
    ev.update(mean_error=mean_err, best=best, inadequate_above=bad)
    if agreement >= agree:
        if mean_err[best] > bad:
            return {"diagnosis": "alternative-approach",
                    "evidence": dict(ev, reason="cells agree but are "
                                                "consistently wrong")}
        return {"diagnosis": "conserve",
                "evidence": dict(ev, reason="differences do not change "
                                            "the action")}
    if contexts is not None:
        by_ctx = {}
        for k, i in enumerate(lab):
            by_ctx.setdefault(contexts[i], []).append(k)
        ctx_best, ctx_gain = {}, {}
        for g, ks in by_ctx.items():
            m = {c: _mean(err[c][k] for k in ks) for c in cells}
            cb = min(cells, key=lambda c: m[c])
            ctx_best[g] = cb
            ctx_gain[g] = ((m[best] - m[cb]) / m[best]) if m[best] else 0.0
        winners = set(ctx_best.values())
        if len(winners) >= 2 and all(
                ctx_gain[g] >= margin for g in ctx_best
                if ctx_best[g] != best):
            return {"diagnosis": "specialize",
                    "evidence": dict(ev, context_best=ctx_best,
                                     reason="accuracy depends on "
                                            "context")}
    dis = [k for k, i in enumerate(lab) if not unanimous[i]]
    others = [c for c in cells if c != best]
    wins = sum(all(err[best][k] <= err[o][k] for o in others) for k in dis)
    win_rate = wins / len(dis) if dis else 0.0
    ev["best_win_rate"] = win_rate
    if win_rate >= win and mean_err[best] <= bad:
        return {"diagnosis": "reweight",
                "evidence": dict(ev, reason="one cell is reliably more "
                                            "accurate")}
    if mean_err[best] > bad:
        return {"diagnosis": "unresolved",
                "evidence": dict(ev, reason="cells disagree and none is "
                                            "adequate")}
    return {"diagnosis": "seek-information",
            "evidence": dict(ev, reason="disagreement unexplained by "
                                        "accuracy or context")}


def coherent_action(preds_now, weights, act):
    """One action by weighted support; dissent is kept, not erased.

    preds_now: {cell: prediction}; weights: {cell: >= 0 reliability}.
    Returns {"action", "support", "dissent": {cell: (action, pred)}}.
    """
    support = {}
    for c, p in preds_now.items():
        a = act(p)
        support[a] = support.get(a, 0.0) + max(0.0, weights.get(c, 1.0))
    if not support:
        raise ValueError("no predictions")
    action = max(sorted(support, key=repr), key=lambda a: support[a])
    total = sum(support.values()) or 1.0
    dissent = {c: (act(p), p) for c, p in preds_now.items()
               if act(p) != action}
    return {"action": action, "support": support[action] / total,
            "dissent": dissent}


def propose(diag, purpose, estimates):
    """Candidate records for a diagnosis, cheapest first.

    estimates: {operation: {"benefit": float|None, "uncertainty":
    float|None, "cost_now": float, "cost_future": float, "risk": ...,
    "estimator": name}}; missing operations are proposed with UNKNOWN
    benefit (never zero)."""
    out = []
    for op in RESPONSES[diag["diagnosis"]]:
        e = estimates.get(op, {})
        out.append(candidate(
            op, purpose, diag["diagnosis"],
            hypothesis="%s resolves %s" % (op, diag["diagnosis"]),
            evidence=[diag["evidence"].get("reason")],
            benefit=e.get("benefit"), uncertainty=e.get("uncertainty"),
            cost_now=e.get("cost_now", 0.0),
            cost_future=e.get("cost_future", 0.0),
            risk=e.get("risk", 0.0), estimator=e.get("estimator")))
    return sorted(out, key=lambda r: r["cost_now"] + r["cost_future"])


class Regulator:
    """Selects at most one developmental response per window.

    Persistence is tracked per conflict key (e.g. a cell pair or a
    responsibility): growth needs `persist` consecutive 'unresolved'
    (or 'alternative-approach') windows for the same key.
    """

    HISTORY_KEEP = 256   # decisions kept for readouts; nothing reads further back

    def __init__(self, persist=3, trial_budget_frac=0.1):
        self.persist = persist
        self.trial_budget_frac = trial_budget_frac
        self.streak = {}
        self.history = []

    def _note(self, entry):
        self.history.append(entry)
        del self.history[:-self.HISTORY_KEEP]

    def state(self):
        """What future selections depend on (per-key persistence) plus
        recent decisions, JSON-safe for checkpoints."""
        return {"streak": dict(self.streak),
                "history": [list(h) for h in self.history]}

    def restore(self, state):
        """Resume from state(): a restored organism keeps its growth
        persistence instead of re-earning it from zero."""
        state = state or {}
        self.streak = {k: int(v) for k, v in (state.get("streak") or {}).items()}
        self.history = [tuple(h) for h in state.get("history") or []]
        del self.history[:-self.HISTORY_KEEP]

    def observe(self, key, diag):
        growthy = diag["diagnosis"] in ("unresolved", "alternative-approach")
        self.streak[key] = self.streak.get(key, 0) + 1 if growthy else 0
        return self.streak[key]

    def select_joint(self, cands_by_key, budget):
        """Choose responses for SEVERAL conflicts at once under one
        budget (Rev2 §07, doc 81): at most one response per conflict
        key, maximizing total net value with total cost_now <= budget.
        Only known-positive candidates compete; growth still needs
        per-key persistence. Uses the exact reference selector
        (kernel.proposals.knapsack_reference) over ALL eligible
        (key, candidate) alternatives, with conflict keys as mutually
        exclusive groups inside the feasible-set search.
        Greedy per-key choice can overspend or miss complementary
        sets; this is the small-n exact reference.
        Returns ({key: candidate}, total_net)."""
        items, index = [], {}
        for key, cands in sorted(cands_by_key.items()):
            growth_ok = self.streak.get(key, 0) >= self.persist
            for r in cands:
                if candidate_unknown(r):
                    continue
                cost = r["cost_now"]
                if (isinstance(cost, bool) or not isinstance(cost, (int, float))
                        or not math.isfinite(cost) or cost < 0):
                    raise ValueError("finite nonnegative candidate cost required")
                value = candidate_net(r)
                if not math.isfinite(value):
                    raise ValueError("finite candidate net value required")
                if value <= 0:
                    continue
                if r["operation"] in GROWTH_OPS and not growth_ok:
                    continue
                iid = len(index)  # opaque indices cannot collide with caller names
                index[iid] = (key, r)
                items.append({"id": iid, "value": value, "cost": cost,
                              "conflict": key})
        chosen, total = knapsack_reference(items, budget, group="conflict")
        picks = {index[i][0]: index[i][1] for i in chosen}
        for key, r in picks.items():
            self._note((key, r["operation"], "joint selection"))
        return picks, total

    def select(self, key, cands, available):
        """Return (choice or None, reason). `available`: resources the
        response may draw on now (same units as costs)."""
        def cost(r):
            return r["cost_now"] + r["cost_future"]
        known = [r for r in cands if not candidate_unknown(r)]
        unknown = [r for r in cands if candidate_unknown(r)]
        positive = [r for r in known if candidate_net(r) > 0
                    and r["cost_now"] <= available]
        growth_ok = self.streak.get(key, 0) >= self.persist
        eligible = [r for r in positive
                    if r["operation"] not in GROWTH_OPS or growth_ok]
        if eligible:
            # Highest net value wins; ties go to the cheaper response, so
            # growth is chosen only when it beats every cheaper option.
            best = max(eligible, key=lambda r: (candidate_net(r), -cost(r)))
            reason = ("G > 0, persistent, affordable, and beats every "
                      "cheaper alternative on net value"
                      if best["operation"] in GROWTH_OPS
                      else "highest positive net value")
            self._note((key, best["operation"], reason))
            return best, reason
        blocked = [r for r in positive if r["operation"] in GROWTH_OPS]
        if blocked and not growth_ok:
            reason = ("growth pays but disagreement not yet persistent "
                      "(%d/%d)" % (self.streak.get(key, 0), self.persist))
            self._note((key, None, reason))
            return None, reason
        trial = [r for r in sorted(unknown, key=cost)
                 if r["operation"] not in GROWTH_OPS
                 and r["cost_now"] <= self.trial_budget_frac * available]
        if trial:
            self._note((key, trial[0]["operation"],
                                 "unknown value: bounded trial"))
            return trial[0], "unknown value: bounded trial"
        self._note((key, None, "nothing worth its cost"))
        return None, "nothing worth its cost: conserve"
