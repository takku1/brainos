"""SpendMeter: the one owner of metered work per cycle.

The Treasury owns budgets: what was issued, held and charged (ledger
truth). This service owns what the model counters say was done with it:
each cycle's burn by category, lifetime totals, and the recent per-cell
training window that spend concentration is computed on. The forest and
intent loops used to assemble the burn record separately, with the same
before/after counter arithmetic; both now go through mark() and close().

Metered work may exceed charged spend: rejected candidates still count
their compute, and per-edge counters include measurement inference that
is already in "measured".
"""
from ._shared import BURN_KEYS

SPEND_WINDOW = 50   # cycles of per-cell training spend kept


class SpendMeter:
    WINDOW = SPEND_WINDOW

    def __init__(self, engine):
        self.e = engine
        self.reset()

    def reset(self):
        """Tallies of a fresh run."""
        self.life = dict.fromkeys(BURN_KEYS, 0)
        # Per-cycle cell training spend for the last WINDOW cycles;
        # concentration (HHI) is computed on this window, not on lifetime
        # flops (lifetime shares rank cells by AGE: the one cell surviving
        # from cycle 0 held 83% while spend was shared).
        self.recent_cell_spend = []

    # ---------------- per-cycle burn ----------------
    def mark(self):
        """Counter readings at the start of a cycle."""
        f = self.e.forest
        return {"nflops": {n.id: n.flops for n in f.nets},
                "charged": dict(f.charged),
                "measured": f.measure_flops}

    def mark_development(self):
        """Per-cell counters before a development window."""
        return {n.id: n.flops for n in self.e.forest.nets}

    def exclude_development(self, mark, dev_before):
        """Development windows train mirror cells and copy accepted
        weights back; that compute is charged as "development", so shift
        it out of the per-cell training tally. A cell born in the window
        has all of its counter moved."""
        before = mark["nflops"]
        for n in self.e.forest.nets:
            moved = n.flops - dev_before.get(n.id, n.flops)
            if n.id not in dev_before:
                moved = n.flops   # born this window
            before[n.id] = before.get(n.id, 0) + moved

    def close(self, mark, *, development):
        """This cycle's burn by category, added to lifetime totals.

        cell_train is per-cell model training; edge_total is charged edge
        spend on the training budget (messages, revalidation, candidate
        gating). Per-edge flop counters also include measurement-budget
        inference, which is already in "measured"; summing them would
        double-count it. The intent loop runs no development windows, so
        its record has no development key.
        """
        f = self.e.forest
        charged_before = mark["charged"]
        burn = {
            "cell_train": self.note_cell_spend(mark["nflops"]),
            "edge_total": sum(
                v - charged_before.get(k, 0)
                for k, v in f.charged.items() if k.startswith("edge-")),
        }
        if development:
            burn["development"] = (f.charged.get("development", 0)
                                   - charged_before.get("development", 0))
        burn["measured"] = f.measure_flops - mark["measured"]
        for k in self.life:
            self.life[k] += burn.get(k, 0)
        return burn

    # ---------------- recent per-cell window ----------------
    def note_cell_spend(self, nflops_before):
        """Record this cycle's per-cell training spend in the recent
        window; return the cycle total (burn.cell_train)."""
        f = self.e.forest
        d = {n.id: n.flops - nflops_before.get(n.id, 0) for n in f.nets}
        self.recent_cell_spend.append(d)
        del self.recent_cell_spend[:-self.WINDOW]
        return sum(d.values())

    def recent_shares(self):
        """Share of training spend per live cell over the recent window
        (None when nothing was spent in it)."""
        live = {n.id for n in self.e.forest.nets}
        tot = {}
        for d in self.recent_cell_spend:
            for k, v in d.items():
                if k in live:
                    tot[k] = tot.get(k, 0) + v
        s = sum(tot.values())
        return {k: v / s for k, v in tot.items()} if s > 0 else None
