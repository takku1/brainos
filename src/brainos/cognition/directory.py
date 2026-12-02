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
"""
import math
import random

__all__ = ["Directory"]


class Directory:
    def __init__(self, *, prior_error=0.5, gamma=0.95, explore=0.5,
                 seed=0):
        if not (0 < gamma <= 1):
            raise ValueError("gamma must be in (0, 1]")
        self.prior_error = float(prior_error)
        self.gamma = float(gamma)
        self.explore = float(explore)
        self.rng = random.Random(seed)
        self._w = {}          # (context, cell) -> [discounted n, discounted sum]

    def record(self, context, cell, error):
        """One verified outcome: |answer - truth| (or any loss >= 0)."""
        if not (isinstance(error, (int, float)) and math.isfinite(error)
                and error >= 0):
            raise ValueError("verified error must be finite and >= 0")
        for key, v in self._w.items():
            if key[0] == context:
                v[0] *= self.gamma
                v[1] *= self.gamma
        v = self._w.setdefault((context, cell), [0.0, 0.0])
        v[0] += 1.0
        v[1] += float(error)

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

    def choose(self, context, candidates):
        """Pick one candidate (ties broken at random, reproducibly)."""
        cands = sorted(set(candidates))
        if not cands:
            return None
        scores = {c: self.score(context, c) for c in cands}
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
