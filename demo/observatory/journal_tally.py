"""JournalTally: the one owner of counts derived from the store journal.

The engine reads the journal incrementally after every committed cycle.
The cursor, the events of the last cycle and every tally folded from
them (governance outcomes, budget slot-skips, divergences by entity and
by campaign, wasted flops, latest edge verdicts) used to be loose engine
attributes written by a readout mixin. They share one owner here.

Readers: the cycle record and operator views, the organism regulator
(divergence counts and waste), checkpoints, and context expiry. The
journal itself stays the Store's; this service never writes to it.
"""
import json

from ._shared import _int

EDGE_VERDICT_KINDS = ("edge-promoted", "edge-dormant", "edge-divergent",
                      "edge-retired", "edge-demoted")


def _decode(rows):
    """Journal rows (seq, body) as event dicts carrying their "seq";
    undecodable bodies are skipped."""
    out = []
    for seq, body in rows:
        try:
            rec = json.loads(body)
        except ValueError:
            continue
        rec["seq"] = seq
        out.append(rec)
    return out


class JournalTally:
    def __init__(self, engine):
        self.e = engine
        self.last_seq = 0          # journal cursor: highest sequence read
        self.last_events = []      # events read for the last committed cycle
        # Set when an old checkpoint's per-campaign divergence counters
        # were discarded as untrustworthy (persistence restores it).
        self.legacy_regime_counters_discarded = False
        self.reset()

    def reset(self):
        """Tallies of a fresh run. The cursor is not reset here: it
        follows the store (sync_to_tip)."""
        self.gov_counts = {}       # cumulative journaled outcomes by kind
        self.skip_tally = {}       # cell -> lifetime slot-skips
        self.div_tally = {}        # edge/cell id -> lifetime divergence count
        self.div_by_regime = {}    # campaign -> divergence count
        self.div_waste = 0         # flops charged on divergent attempts
        self.verdicts = {}         # edge id -> latest gate verdict detail

    def sync_to_tip(self):
        """Move the cursor to the store's current tip without folding:
        a (re)opened run counts only what happens from here on."""
        row = self.e.store.db.execute("SELECT MAX(seq) FROM events").fetchone()
        self.last_seq = row[0] or 0
        self.last_events = []

    def tail(self, limit=60):
        """Read every event after the cursor, fold it into the tallies,
        and return the newest `limit` of them. Divergences are attributed
        to the campaign being stepped when they were journaled."""
        rows = self.e.store.db.execute(
            "SELECT seq, body FROM events WHERE seq > ? ORDER BY seq",
            (self.last_seq,)).fetchall()
        if rows:
            self.last_seq = max(self.last_seq, max(r[0] for r in rows))
        out = _decode(rows)
        for rec in out:
            k = rec.get("kind")
            if k:
                self.gov_counts[k] = self.gov_counts.get(k, 0) + 1
            if k == "slot-skipped-budget" and rec.get("net"):
                net = rec["net"]
                self.skip_tally[net] = self.skip_tally.get(net, 0) + 1
            if k in ("edge-divergent", "slot-divergent"):
                ent = rec.get("edge") or rec.get("net")
                if ent:
                    self.div_tally[ent] = self.div_tally.get(ent, 0) + 1
                    self.div_waste += _int(rec.get("flops", 0))
                # Manifest cycles are numbered post-increment, so a lookup
                # by event cycle would miss by one: use the stepped campaign.
                reg = self.e._current_regime
                if reg:
                    self.div_by_regime[reg] = self.div_by_regime.get(reg, 0) + 1
            if k in EDGE_VERDICT_KINDS:
                ent = rec.get("edge")
                if ent:
                    self.verdicts[ent] = {
                        "verdict": rec.get("verdict") or rec.get("reason")
                                   or k,
                        "age": rec.get("age"), "flops": rec.get("flops"),
                        "cycle": rec.get("cycle"), "kind": k}
        return out[-limit:]

    def page(self, since, limit):
        """Up to `limit` journal events after sequence `since`, oldest
        first, each with its "seq". Read-only: the cursor and tallies
        do not move."""
        return _decode(self.e.store.db.execute(
            "SELECT seq, body FROM events WHERE seq > ? "
            "ORDER BY seq LIMIT ?", (since, limit)).fetchall())

    def count_outcome(self, kind):
        """Count an outcome the cursor will never read, e.g. one journaled
        before a restore moved the cursor past it."""
        self.gov_counts[kind] = self.gov_counts.get(kind, 0) + 1

    def expire(self, keep):
        """Drop per-campaign divergence counts for campaigns no longer in play."""
        for key in list(self.div_by_regime):
            if key not in keep:
                del self.div_by_regime[key]
