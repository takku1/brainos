"""Measurement: the one owner of the Observatory's held-probe readings.

The engine class used to carry every measurement as loose attributes:
the change-gated probe cache, consultation lift, the science block and
its cadence, previous-visit competence for retention, the competence
history and the last probe samples. They share one owner here, with the
methods that write them:

- record() refreshes every cell's held-probe reading (change-gated),
  consultation lift, the science block when due, and competence history;
  the forest and intent loops both call it, with identical content;
- science_block() computes the science readout on the current probe;
- expire() bounds the probe cache to the campaigns still in play.

Labels are used for scoring only, never for selection. Probe spend is
charged to the forest's declared measurement budget by the Forest
itself; this service only decides when a reading is refreshed.
"""
import math

from ._shared import HISTORY_CAP, PROBE_REFRESH, _finite_or_none
from brainos.ecology.complement import (complementarity_index,
                                        differentiation_index, error_report,
                                        pearson)

SCIENCE_EVERY = 5   # cycles between full science blocks (operator control)


class Measurement:
    # Field definitions shown beside the science block.
    DEFS = {
        "competence": "held-probe MSE per net per season (lower = better). "
                      "Null = season not visited yet. Same probe split the "
                      "engine validates promotion on.",
        "deploy": "label-blind collective MSE: one validation-chosen net "
                  "scores the probe. Selection never sees probe labels.",
        "oracle_bound_diagnostic": "per-sample best net USING the answers. "
                                   "Achievability upper bound, not "
                                   "performance. Never a target.",
        "complementarity": "fraction of the oracle gap captured without "
                           "labels. 1 = routing matches oracle, 0 = no "
                           "routing gain, negative = routing hurts.",
        "mean_signed": "mean off-diagonal Pearson of SIGNED residuals. "
                       "Near 0 or negative = nets miss in different "
                       "directions (complementary). Near 1 = same mistakes.",
        "mean_sq": "mean off-diagonal Pearson of SQUARED errors. High = "
                   "nets miss on the same samples (shared difficulty).",
        "removal_delta": "cut - full MSE with this edge stripped, on the "
                         "probe. Positive = the edge currently helps. "
                         "Traffic (sends) without delta is noise, not value.",
        "retention": "previous-visit minus current probe MSE per net for "
                     "this season. Positive = retained/improved. Fresh "
                     "samples each visit: concept retention, not replay.",
        "gain_per_flop": "mean validation-loss reduction per training "
                         "flop from the GainPerCost ledger (diagnostic; "
                         "allocation still ranks rho).",
        "compute": "actual model flops (counters conserve rejected "
                   "candidates, so this can exceed budget spent). "
                   "budget_spent_train is the ledger, always within cap.",
        "rho": "exponential moving average of validation improvement per "
               "flop. Positive = helping. The 1B bug ranked its negation.",
    }

    def __init__(self, engine):
        self.e = engine
        self.probe_cache = {}          # (campaign, cell) -> (signature, visits)
        self.last_probe_samples = None  # probe of the last stepped cycle
        self.lift = {}                 # cell -> consultation lift, last cycle
        self.science = {}              # last computed science block
        self.science_cycle = None
        self.science_every = SCIENCE_EVERY
        self.last_visit = {}           # campaign -> {cell: mse} at previous visit
        self.competence_history = []   # per-cycle per-cell probe MSE, capped

    def reset(self):
        """Readings of a fresh run. The probe cache, science cadence and
        science_cycle carry over: a fresh forest has no readings, so
        every cell is probed on its first visit regardless, and an empty
        science block is always due."""
        self.competence_history = []
        self.last_visit = {}
        self.science = {}
        self.lift = {}

    # ---------------- change-gated held-probe readings ----------------
    @staticmethod
    def signature(f, net):
        """What a cell's consulted probe output depends on: its own
        training count and, per active in-edge, the edge version and the
        source cell's training count."""
        return (net.experience, tuple(sorted(
            (e.id, e.version, f.by_id[e.source].experience)
            for e in f._active_in(net.id) if e.source in f.by_id)))

    def record(self, f, regime, seed, salt, trained):
        """Refresh every net's held-probe readout, consultation lift,
        science block, and competence history. Shared by the cycle and
        intent loops; identical content either way."""
        _, probe = f.seasons.train_block(regime, seed, salt=salt)
        # Change-gated measurement: re-probe a cell only when something
        # its consulted output depends on changed since its last probe on
        # this campaign (its weights, an active in-edge, or a source
        # cell), or when the reading is PROBE_REFRESH visits old. An
        # unchanged cell's last reading for this campaign stands; the
        # sample noise it skips is not new evidence.
        known = f.regime_probe.setdefault(regime, {})
        sigs = self.probe_cache
        for net in f.nets:
            key = (regime, net.id)
            sig = self.signature(f, net)
            last = sigs.get(key)
            if (net.id not in known or last is None or last[0] != sig
                    or last[1] >= PROBE_REFRESH):
                known[net.id] = f._eval_consult(net, probe)
                sigs[key] = (sig, 0)
            else:
                sigs[key] = (sig, last[1] + 1)
            f.probe[net.id] = known[net.id]
        live = set(f.by_id)
        for key in [k for k in sigs if k[1] not in live]:
            del sigs[key]
        lift = {}
        for nid in trained:
            net = f.by_id[nid]
            in_ids = frozenset(e.id for e in f._active_in(net.id))
            if in_ids:
                stripped = f._eval_consult(net, probe, stripped=in_ids)
                lift[nid] = stripped - f.probe[net.id]
            else:
                lift[nid] = 0.0
        self.lift = lift
        due = (not self.science or self.science_cycle is None
               or f.cycle - self.science_cycle >= self.science_every)
        if due:
            self.science = self.science_block(regime, probe)
            self.science_cycle = f.cycle
        self.competence_history.append(
            {"cycle": f.cycle, "regime": regime,
             "mse": {n.id: f.probe[n.id] for n in f.nets}})
        del self.competence_history[:-HISTORY_CAP]
        self.last_probe_samples = probe
        return probe, lift

    def expire(self, keep):
        """Drop readings for campaigns no longer in play."""
        for key in list(self.last_visit):
            if key not in keep:
                del self.last_visit[key]
        self.probe_cache = {k: v for k, v in self.probe_cache.items()
                            if k[0] in keep}

    # ---------------- science block ----------------
    def science_block(self, regime, probe):
        """Collective, correlation, edge-utility, retention,
        differentiation and economy readings on one probe. Updates the
        previous-visit competence used for retention."""
        f = self.e.forest
        solo = {n.id: sum((n.predict(x) - t) ** 2 for x, t in probe)
                / max(1, len(probe)) for n in f.nets}
        best_solo = min(solo.values())
        deploy = f.deploy_routed(probe)
        deploy_ctx = f.deploy_routed(probe, regime)
        oracle = (sum(min((n.predict(x) - t) ** 2 for n in f.nets)
                      for x, t in probe) / max(1, len(probe)))
        signed = {n.id: [n.predict(x) - t for x, t in probe]
                  for n in f.nets}
        rep = error_report(signed)
        ids = list(signed)
        sq = {k: [v * v for v in vs] for k, vs in signed.items()}
        sq_pairs = [pearson(sq[a], sq[b])
                    for i, a in enumerate(ids) for b in ids[i + 1:]]
        removals = {}
        for e in f.edges.values():
            if e.state != "active":
                continue
            full = f._eval_consult(f.by_id[e.target], probe)
            cut = f._eval_consult(f.by_id[e.target], probe,
                                  stripped=frozenset([e.id]))
            removals[e.id] = {"delta": cut - full,
                              "sends": e.sends, "w": e.w,
                              "flops": e.flops}
        prev = self.last_visit.get(regime)
        cur = {n.id: solo[n.id] for n in f.nets}
        retention = ({nid: _finite_or_none(prev[nid] - cur[nid])
                      for nid in cur if prev.get(nid) is not None}
                     if prev else {})
        self.last_visit[regime] = cur
        spent = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        cum_gain = sum(f.gains.total_gain.values())
        return {
            "competence": {n.id: {
                r: _finite_or_none(f.regime_probe.get(r, {}).get(n.id))
                for r in f.seasons.schedule()} for n in f.nets},
            "collective": {"deploy": deploy, "deploy_ctx": deploy_ctx,
                            "best_solo": best_solo,
                            "oracle_bound_diagnostic": oracle,
                            "complementarity": complementarity_index(
                                best_solo, deploy, oracle)},
            "correlations": {
                "mean_signed": rep["mean_signed_corr"],
                "mean_sq": (sum(sq_pairs) / max(1, len(sq_pairs))),
                "pairs_signed": [
                    {"a": a, "b": b,
                     "r": rep["signed_corr"][(a, b)]}
                    for i, a in enumerate(ids) for b in ids[i + 1:]]},
            "edge_utility": removals,
            "retention": {"regime": regime, "delta_vs_last_visit": retention},
            "differentiation": differentiation_index(
                {n.id: {r: f.regime_probe.get(r, {}).get(n.id)
                        for r in f.seasons.schedule()}
                 for n in f.nets}),
            "econ": {"gain_per_flop": {
                        n.id: f.gains.expected(n.id) for n in f.nets},
                     "cumulative_gain": cum_gain,
                     "cumulative_gain_per_flop": (
                         cum_gain / max(1, spent))},
            "governance": dict(self.e.tally.gov_counts),
        }

    def edge_contrib(self, e):
        """Display weight for one relationship. Scalar edges show |w|
        when active. Joint edges have no scalar weight in the path, so
        they show measured utility instead: the removal delta computed
        in the science block (cut-minus-full, floored at zero)."""
        if getattr(e, "joint", False):
            if e.state != "active":
                return 0.0
            rem = ((self.science or {}).get("edge_utility", {}) or {}
                   ).get(e.id, {})
            d = rem.get("delta")
            if isinstance(d, (int, float)) and math.isfinite(d):
                return max(0.0, d)
            return 0.0
        return abs(e.w) if e.state == "active" else 0.0
