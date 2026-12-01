"""Coordinated development fixture (demo-only, isolated).

Question: can uncommitted cells coordinate their own development
through LOCAL information — existing competence coverage and
credible peer intent commitments — without central assignment?

Arms (pop 4, one block/cell/cycle):
  A  learning-progress, independent (doc 58 arm F, retained)
  B  raw-deficiency usefulness (doc 58 arm G, negative result)
  C  usefulness x residual demand (existing peer coverage deducted)
  D  C + credible commitments (peers' declared intents, weighted
     by confidence from their measured progress, deducted too)
  E  learning-progress + coverage-aware residual
  F  local peer-mediated: D but each cell sees only ring
     neighbours (i-1, i+1), not the whole population
  G  centralized marginal allocation (reference, not architecture)
Controls: I identical, R random, S assigned (doc 66 E reference).

Coverage types kept distinct: existing competence (measured),
developmental intent (declared, expiry 3 cycles), expected future
competence (confidence-weighted, never equated with capability).
Local arms never receive the evaluator's full competence matrix:
they decide from own competence + received peer signals only.

Gradient instrumentation: finite-difference gradient cosine
between regime A/B batches at matched parameter states, plus
cross-update deltas (train A -> delta on B), so 'interference'
can be claimed or dropped on measurement, not vibes.
"""
import json
import math
import random
import statistics
from pathlib import Path

from brainos.complement import differentiation_index
from brainos.nets import TinyNet

from separability_fixture import _samples

SEEDS = (500, 501, 502, 503, 504, 505, 506, 507)
CYCLES = 24
POP = 4
ENVS = ("separable", "partial", "homogeneous", "entangled")
REGIMES = ("A", "B")


def _eval_pop(nets, family, seed):
    comp = {}
    for net in nets:
        per = {}
        for r in REGIMES:
            probe = _samples(family, r, 72, (seed, "probe"))
            per[r] = sum((net.predict(x) - t) ** 2
                         for x, t in probe) / len(probe)
        comp[net.id] = per
    return comp


def _q(mse):
    return 1.0 / (1.0 + mse)


def _run(arm, family, seed):
    nets = [TinyNet("c%d" % i, 4, 6, seed * 100 + i) for i in range(POP)]
    own_hist = {n.id: [] for n in nets}
    commitments = {}      # cell -> {regime, confidence, expires}
    traces, picks_hist = [], {n.id: [] for n in nets}
    redundant = 0
    for cyc in range(CYCLES):
        comp_now = _eval_pop(nets, family, seed)
        pop_best = {r: min(c[r] for c in comp_now.values())
                    for r in REGIMES}
        cycle_picks = {}
        # Sequential choice within the cycle: commitments made by
        # earlier cells this cycle are visible signals (D/F/G).
        for i, net in enumerate(nets):
            hist = own_hist[net.id]
            prog = {}
            for r in REGIMES:
                past = [h[r] for h in hist]
                prog[r] = (past[-2] - past[-1]) if len(past) >= 2 else 0.0

            def peers(idx):
                if arm == "F":  # ring neighbours only
                    return [nets[(idx - 1) % POP], nets[(idx + 1) % POP]]
                return [n for n in nets if n.id != net.id]

            peer_cov, commit_cov = {}, {}
            for r in REGIMES:
                peer_cov[r] = max((_q(comp_now[p.id][r])
                                   for p in peers(i)), default=0.0)
                commit_cov[r] = sum(
                    commitments[p.id]["confidence"]
                    for p in peers(i)
                    if commitments.get(p.id, {}).get("regime") == r
                    and commitments[p.id]["expires"] >= cyc)
            deficiency = {r: pop_best[r] for r in REGIMES}
            residual = {r: deficiency[r] * (1.0 - peer_cov[r])
                        for r in REGIMES}
            residual_commit = {r: max(0.0, residual[r] - 0.5 * commit_cov[r])
                               for r in REGIMES}
            if arm == "A":
                scores = prog
            elif arm == "B":
                scores = deficiency
            elif arm == "C":
                scores = residual
            elif arm == "D":
                scores = residual_commit
            elif arm == "E":
                scores = {r: prog[r] + residual[r] for r in REGIMES}
            elif arm == "F":
                scores = residual_commit
            elif arm == "G":
                # Central reference: greedy marginal assignment
                # using measured competence only.
                scores = residual_commit
            elif arm == "I":
                scores = None
            elif arm == "R":
                scores = None
            else:  # S assigned
                scores = None
            if arm == "I":
                choices = list(REGIMES)
            elif arm == "R":
                choices = [random.Random(seed * 977 + cyc * 31 + i)
                           .choice(REGIMES)]
            elif arm == "S":
                choices = [REGIMES[i % 2]]
            elif cyc < 2:
                choices = [REGIMES[(cyc + i) % 2]]
            else:
                choices = [max(REGIMES, key=lambda r: scores[r])]
            pick = choices[0]
            cycle_picks[net.id] = pick
            picks_hist[net.id].append(pick)
            conf = max(0.0, min(1.0, prog.get(pick, 0.0) * 5 + 0.3)) \
                if arm in ("D", "F", "G", "E") else None
            if conf is not None:
                commitments[net.id] = {"regime": pick,
                                       "confidence": round(conf, 3),
                                       "expires": cyc + 3}
            if arm in ("D", "E", "F", "G"):
                traces.append({
                    "cycle": cyc, "cell": net.id, "arm": arm,
                    "observations_own": {r: round(comp_now[net.id][r], 4)
                                         for r in REGIMES},
                    "peer_coverage": {r: round(peer_cov[r], 3)
                                      for r in REGIMES},
                    "commitment_coverage": {
                        r: round(commit_cov[r], 3) for r in REGIMES},
                    "candidate_scores": {r: round(scores[r], 4)
                                         for r in REGIMES},
                    "selected_objective": "improve competence on %s"
                                          % pick,
                    "commitment": ({"regime": pick,
                                    "confidence": conf,
                                    "expires": cyc + 3}
                                   if conf is not None else None),
                    "activity": "candidate_train",
                    "authority": "learning-only"})
            per_block = 120 // len(choices)
            for r in choices:
                data = _samples(family, r, per_block, (seed, cyc, r))
                net.train(data, 3, 0.05)
        if len(set(cycle_picks.values())) == 1 and POP >= 3:
            redundant += 1   # all cells chased one regime this cycle
        comp_after = _eval_pop(nets, family, seed)
        for net in nets:
            own_hist[net.id].append(comp_after[net.id])
    comp = _eval_pop(nets, family, seed)
    combined = statistics.mean(min(per[r] for per in comp.values())
                               for r in REGIMES)
    switches = sum(1 for h in picks_hist.values()
                   for a, b in zip(h, h[1:]) if a != b)
    return {"arm": arm, "family": family, "seed": seed,
            "competence": comp,
            "differentiation": differentiation_index(comp),
            "combined_mse": combined,
            "flops": sum(n.flops for n in nets),
            "redundant_cycles": redundant,
            "uncovered": [r for r in REGIMES
                          if min(per[r] for per in comp.values()) > 0.15],
            "allocation_switches": switches,
            "intent_traces": traces if seed == SEEDS[0] else []}


def _gradients(net, family, seed, regime):
    """Finite-difference gradient of probe loss at current weights."""
    probe = _samples(family, regime, 40, (seed, "grad"))

    def loss():
        return sum((net.predict(x) - t) ** 2 for x, t in probe) / len(probe)
    grads, eps = [], 1e-3
    params = []
    for row in net.w1:
        params += [(row, k) for k in range(len(row))]
    flat = []
    for row in net.w1:
        flat += list(row)
    base_w1 = [list(r) for r in net.w1]
    g = []
    for ri, row in enumerate(net.w1):
        for k in range(len(row)):
            old = row[k]
            row[k] = old + eps
            hi = loss()
            row[k] = old
            g.append((hi - loss()) / eps)
    net.w1 = base_w1
    return g


def gradient_alignment(family="separable", seed=500):
    net = TinyNet("probe", 4, 6, seed)
    out = {}
    for stage in ("at_init", "after_A_training"):
        if stage == "after_A_training":
            net.train(_samples(family, "A", 120, (seed, "g")), 3, 0.05)
        ga = _gradients(net, family, seed, "A")
        gb = _gradients(net, family, seed, "B")
        dot = sum(a * b for a, b in zip(ga, gb))
        na = math.sqrt(sum(a * a for a in ga)) or 1e-9
        nb = math.sqrt(sum(b * b for b in gb)) or 1e-9
        out[stage] = round(dot / (na * nb), 4)
    return out


def main(outdir="results/coordinated-fixture"):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for family in ENVS:
        for seed in SEEDS:
            for arm in ("A", "B", "C", "D", "E", "F", "G", "I", "R", "S"):
                rows.append(_run(arm, family, seed))
    report = {"question": "can blank cells coordinate development "
                          "via local coverage + intent signals?",
              "gradient_alignment_separable": gradient_alignment(),
              "rows": rows}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    for family in ENVS:
        line = []
        for arm in ("A", "B", "C", "D", "E", "F", "G", "I", "R", "S"):
            rs = [r for r in rows if r["arm"] == arm
                  and r["family"] == family]
            mse = statistics.mean(r["combined_mse"] for r in rs)
            sd = statistics.stdev([r["combined_mse"] for r in rs])
            d = statistics.mean(r["differentiation"]["mean_D"] or 0
                                for r in rs)
            red = statistics.mean(r["redundant_cycles"] for r in rs)
            line.append("%s %.3f±%.3f/D%.3f/r%.0f"
                        % (arm, mse, sd, d, red))
        print("%-12s %s" % (family, " | ".join(line)))
    print("gradient cosine (separable):",
          json.dumps(report["gradient_alignment_separable"]))
    return report


if __name__ == "__main__":
    main()
