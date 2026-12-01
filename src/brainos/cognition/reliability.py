"""Epistemic reliability primitives (doc 77).

Three principles, each enforced by something below:

1. Agreement is not proof. ``effective_n`` measures how many
   independent sources a set of agreeing nodes really is, from the
   correlation of their verified errors.
2. Confidence is not competence. ``ReliabilityLedger`` scores each
   node per context with the Brier score (a proper scoring rule) on
   *verified* outcomes only; self-reported confidence earns nothing.
3. Reproduction is not evidence. A claim's kind never upgrades by
   being copied (``propagate``); only external grounding can make it
   ``verified`` (``verify``), and consensus or self-assessment cannot.

Stdlib only. Domain-free: contexts and node ids are opaque strings.
The kernel keeps evidence; these helpers decide nothing on their own.
"""
import math

from ..kernel.contracts import Refused

__all__ = ["CLAIM_KINDS", "GROUNDINGS", "EXTERNAL_GROUNDINGS", "claim",
           "propagate", "verify", "ReliabilityLedger", "effective_n",
           "error_correlation", "pool_log_odds", "majority",
           "lineage_pool"]

# Ordered weakest to strongest standing. "synthetic" is internally
# generated experience; it keeps its provenance and never counts as
# an observation of the world.
CLAIM_KINDS = ("hypothesis", "synthetic", "inference", "observation",
               "verified")

# Grounding hierarchy (strongest first). Only the first five ground a
# claim in something outside the population's own judgement.
GROUNDINGS = ("formal-proof", "controlled-experiment",
              "independent-measurement", "predictive-validation",
              "source-verification", "consensus", "self-assessment")
EXTERNAL_GROUNDINGS = GROUNDINGS[:5]


def claim(kind, content, source):
    if kind not in CLAIM_KINDS or kind == "verified":
        raise Refused("new claims start unverified; kind must be one of "
                      "%s" % (CLAIM_KINDS[:-1],))
    return {"kind": kind, "content": content, "source": source,
            "lineage": [source], "grounding": None}


def propagate(c, via):
    """Copy a claim through another node. Kind is preserved exactly:
    a hypothesis copied to 500 nodes is still one hypothesis."""
    out = dict(c)
    out["lineage"] = list(c["lineage"]) + [via]
    return out


def verify(c, grounding, evidence):
    """Upgrade to verified only on external grounding with evidence."""
    if grounding not in EXTERNAL_GROUNDINGS:
        raise Refused("%r is not external grounding; agreement and "
                      "self-assessment cannot verify a claim" % grounding)
    if not evidence:
        raise Refused("verification needs recorded evidence")
    out = dict(c)
    out.update(kind="verified", grounding=grounding, evidence=evidence)
    return out


def _clip(p, eps=1e-6):
    return min(1.0 - eps, max(eps, p))


class ReliabilityLedger:
    """Per (node, context) proper-scoring record on verified outcomes.

    ``record(node, ctx, p, y)`` must only be called once the outcome y
    is verified; that is the caller's contract and the reason this
    ledger exists. Skill is the Brier skill score against the
    climatological forecast (the context's own base rate), so a node
    that merely predicts the base rate scores 0 and a confidently
    wrong one scores below 0.
    """

    def __init__(self, window=40):
        self.window = window
        self.rows = {}      # (node, ctx) -> list of (p, y)
        self.base = {}      # ctx -> [positives, n]

    def record(self, node, ctx, p, y):
        if y not in (0, 1):
            raise Refused("outcome must be a verified 0/1")
        self.rows.setdefault((node, ctx), []).append((float(p), int(y)))

    def observe_outcome(self, ctx, y):
        b = self.base.setdefault(ctx, [0, 0])
        b[0] += int(y)
        b[1] += 1

    def n(self, node, ctx):
        return len(self.rows.get((node, ctx), ()))

    def brier(self, node, ctx, last=None):
        rs = self.rows.get((node, ctx), ())
        if last:
            rs = rs[-last:]
        if not rs:
            return None
        return sum((p - y) ** 2 for p, y in rs) / len(rs)

    def _ref(self, ctx):
        pos, n = self.base.get(ctx, (0, 0))
        r = (pos + 1.0) / (n + 2.0)        # Laplace-smoothed base rate
        return r * (1.0 - r)               # climatology Brier

    def skill(self, node, ctx, last=None):
        b = self.brier(node, ctx, last)
        if b is None:
            return None
        return 1.0 - b / max(1e-9, self._ref(ctx))

    def calibration_error(self, node, ctx, bins=5):
        """Expected calibration error: |confidence - frequency| by bin."""
        rs = self.rows.get((node, ctx), ())
        if not rs:
            return None
        tot = 0.0
        for k in range(bins):
            lo, hi = k / bins, (k + 1) / bins
            sel = [(p, y) for p, y in rs
                   if lo <= p < hi or (k == bins - 1 and p == 1.0)]
            if sel:
                conf = sum(p for p, _ in sel) / len(sel)
                freq = sum(y for _, y in sel) / len(sel)
                tot += len(sel) * abs(conf - freq)
        return tot / len(rs)

    def flagged(self, node, ctx, min_n=None):
        """Recent skill below zero: worse than predicting the base rate.
        Needs a full window of verified evidence; no evidence, no flag."""
        if self.n(node, ctx) < (min_n or self.window):
            return False
        s = self.skill(node, ctx, last=self.window)
        return s is not None and s < 0.0

    def weight(self, node, ctx, min_n=5):
        """Influence earned from demonstrated skill; never from claimed
        confidence. Unproven nodes get a small prior, not zero."""
        if self.n(node, ctx) < min_n:
            return 0.1
        s = self.skill(node, ctx, last=self.window)
        return max(0.0, s or 0.0)

    def residuals(self, node, ctx):
        return [p - y for p, y in self.rows.get((node, ctx), ())]


def _pearson(xa, xb):
    m = len(xa)
    ma, mb = sum(xa) / m, sum(xb) / m
    va = sum((x - ma) ** 2 for x in xa)
    vb = sum((x - mb) ** 2 for x in xb)
    if va <= 1e-12 or vb <= 1e-12:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(xa, xb)) \
        / math.sqrt(va * vb)


def error_correlation(ledger, nodes, ctx, last=None):
    """Class-conditional correlation of node outputs on verified events.

    Independence of experts means independence *given the truth*
    (Dawid & Skene 1979). Raw residuals p - y share the outcome term,
    so even independent nodes look correlated; correlating outputs
    within each outcome class and averaging (weighted by class count)
    measures only the noise they share. Rows are aligned by record
    order: callers record every node on every verified event.
    """
    rows = {n: ledger.rows.get((n, ctx), []) for n in nodes}
    m = min((len(v) for v in rows.values()), default=0)
    if last:
        m = min(m, last)
    ref = rows[nodes[0]][-m:] if m else []
    out = {}
    for a in nodes:
        for b in nodes:
            if a == b:
                out[(a, b)] = 1.0
                continue
            tot, wsum = 0.0, 0
            for cls in (0, 1):
                idx = [i for i, (_, y) in enumerate(ref) if y == cls]
                if len(idx) < 3:
                    continue
                ra, rb = rows[a][-m:], rows[b][-m:]
                r = _pearson([ra[i][0] for i in idx],
                             [rb[i][0] for i in idx])
                if r is not None:
                    tot += r * len(idx)
                    wsum += len(idx)
            out[(a, b)] = tot / wsum if wsum else 0.0
    return out


def effective_n(nodes, corr):
    """Effective number of independent sources: n^2 / sum_ij rho_ij+.
    Equals n for independent errors, 1 for identical errors; reduces
    to n / (1 + (n-1) rho) under uniform pairwise correlation rho."""
    nodes = list(nodes)
    if not nodes:
        return 0.0
    s = sum(max(0.0, corr.get((a, b), 1.0 if a == b else 0.0))
            for a in nodes for b in nodes)
    return len(nodes) ** 2 / s


def pool_log_odds(probs, weights):
    """Weighted logarithmic opinion pool; returns a probability.
    All-zero weight returns 0.5: no earned influence, no opinion."""
    tot = sum(weights.get(k, 0.0) for k in probs)
    if tot <= 0:
        return 0.5
    z = sum(weights.get(k, 0.0) * math.log(_clip(p) / (1 - _clip(p)))
            for k, p in probs.items()) / tot
    return 1.0 / (1.0 + math.exp(-z))


def majority(probs):
    """Hard majority vote; confidence = winning vote fraction."""
    n = len(probs)
    if not n:
        return 0.5
    return sum(1 for p in probs.values() if p >= 0.5) / n  # vote share


def lineage_pool(probs, weights, groups):
    """Source-group-aware pooling (Rev2 Section 10).

    probs: {node: probability}; weights: {node: reliability weight};
    groups: {node: dependency-group id}. Nodes sharing a group are
    one witness: only the highest-weight member of each group pools.
    Falls back to plain log-odds pooling when every node is its own
    group.
    """
    best = {}
    for node in probs:
        # A node with no recorded dependency group is its own witness:
        # dropping it would silence evidence, not discount it.
        group = groups.get(node, ("own", node))
        if group not in best or weights.get(node, 0.0) > weights.get(
                best[group], 0.0):
            best[group] = node
    sub_probs = {n: probs[n] for n in best.values()}
    sub_weights = {n: weights.get(n, 0.0) for n in best.values()}
    return pool_log_odds(sub_probs, sub_weights)
