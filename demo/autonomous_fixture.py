"""Autonomous niche-formation fixture (demo-only, isolated).

Question: can initially UNCOMMITTED cells discover useful training
allocations themselves — selecting what to learn — rather than
being assigned a curriculum?

Arms (fixed pop 4 except controls; one training block per cell
per cycle, matched samples everywhere):
  A  single generalist (no task context)
  B  task-conditioned generalist: one net, input + task context
     (controls for 'the solo failure was task ambiguity')
  C  identical population (block split across regimes)
  D  random allocation (each cell picks a regime at random)
  E  externally ASSIGNED allocation (successful reference)
  F  learning-progress allocation (train where I improved most)
  G  usefulness allocation (train where the population is most
     deficient and I can plausibly contribute)
  H  combined progress + usefulness

Environments: separable / partial / homogeneous / entangled
(separability_fixture generator). No latent specialist identity
is given to any developmental arm. Every allocation decision in
F/G/H writes an INTENT TRACE: observations (own competence per
regime), candidate scores, selected objective, executed op,
expenditure, observed progress, subsequent competence.
Differentiation is measured, never rewarded directly.
"""
import json
import statistics
from pathlib import Path

from brainos.complement import differentiation_index
from brainos.nets import TinyNet

from separability_fixture import _samples

SEEDS = (500, 501, 502, 503, 504, 505)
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


def _run(arm, family, seed):
    n = 1 if arm in ("A", "B") else POP
    n_in = 5 if arm == "B" else 4
    nets = [TinyNet("c%d" % i, n_in, 6, seed * 100 + i)
            for i in range(n)]
    traces = []
    own_hist = {net.id: [] for net in nets}   # per-cycle competence
    for cyc in range(CYCLES):
        comp_now = _eval_pop(nets, family, seed) \
            if arm in ("F", "G", "H") else None
        for i, net in enumerate(nets):
            def ctx(x, r):
                return list(x) + [1.0 if r == "A" else -1.0] \
                    if arm == "B" else list(x)
            if arm in ("A", "B"):
                choices = list(REGIMES)
            elif arm == "C":
                choices = list(REGIMES)      # split block below
            elif arm == "D":
                import random
                choices = [random.Random(seed * 977 + cyc * 31 + i)
                           .choice(REGIMES)]
            elif arm == "E":
                choices = [REGIMES[i % 2]]
            else:
                per = comp_now[net.id]
                hist = own_hist[net.id]
                prog = {}
                for r in REGIMES:
                    past = [h[r] for h in hist if r in h]
                    prog[r] = (past[-2] - past[-1]) \
                        if len(past) >= 2 else 0.0
                pop_best = {r: min(c[r] for c in comp_now.values())
                            for r in REGIMES}
                useful = {r: pop_best[r] for r in REGIMES}
                if arm == "F":
                    scores = prog
                elif arm == "G":
                    scores = useful
                else:
                    scores = {r: prog[r] + useful[r] for r in REGIMES}
                if cyc < 2:
                    pick = REGIMES[(cyc + i) % 2]  # bounded explore
                else:
                    pick = max(REGIMES, key=lambda r: scores[r])
                choices = [pick]
                traces.append({
                    "cycle": cyc, "cell": net.id, "arm": arm,
                    "observations": {r: round(per[r], 4)
                                     for r in REGIMES},
                    "candidate_scores": {r: round(scores[r], 4)
                                         for r in REGIMES},
                    "selected_objective": "improve competence on "
                                          "requirement %s" % pick,
                    "activity": "candidate_train",
                    "authority": "learning-only, no external effects",
                    "expected_outcome": "held_out_error decrease "
                                        "on %s" % pick})
            per_block = 120 // len(choices)
            flops_before = net.flops
            for r in choices:
                data = _samples(family, r, per_block, (seed, cyc, r))
                net.train([(ctx(x, r), t) for x, t in data], 3, 0.05)
            if traces and traces[-1]["cell"] == net.id \
                    and traces[-1]["cycle"] == cyc:
                traces[-1]["expenditure_flops"] = net.flops - flops_before
        if arm in ("F", "G", "H"):
            comp_after = _eval_pop(nets, family, seed)
            for net in nets:
                own_hist[net.id].append(comp_after[net.id])
            for tr in traces:
                if tr["cycle"] == cyc:
                    pick = tr["selected_objective"].split()[-1]
                    tr["observed_progress"] = round(
                        comp_now[tr["cell"]][pick]
                        - comp_after[tr["cell"]][pick], 4)
                    tr["retention"] = "pending (evaluated at end)"
    comp = _eval_pop(nets, family, seed) if arm != "B" else {}
    # Task-conditioned B evaluates with context, matching training.
    if arm == "B":
        comp = {}
        for net in nets:
            per = {}
            for r in REGIMES:
                probe = _samples(family, r, 72, (seed, "probe"))
                per[r] = sum((net.predict(
                    list(x) + [1.0 if r == "A" else -1.0]) - t) ** 2
                    for x, t in probe) / len(probe)
            comp[net.id] = per
    combined = statistics.mean(min(per[r] for per in comp.values())
                               for r in REGIMES)
    return {"arm": arm, "family": family, "seed": seed,
            "competence": comp,
            "differentiation": differentiation_index(comp),
            "combined_mse": combined,
            "flops": sum(net.flops for net in nets),
            "intent_traces": traces if seed == SEEDS[0] else []}


def interference_probe(family="separable", seed=500):
    """Distinguish interference from ambiguity (arms A vs B help):
    train A-block, measure both; train B-block, measure both.
    Forgetting = competence lost on A after training B."""
    out = {}
    for arm in ("A", "B"):
        n_in = 5 if arm == "B" else 4
        net = TinyNet("solo", n_in, 6, seed)

        def ev(r):
            probe = _samples(family, r, 72, (seed, "probe"))
            return sum((net.predict(
                list(x) + ([1.0 if r == "A" else -1.0]
                           if arm == "B" else [])) - t) ** 2
                for x, t in probe) / len(probe)

        def tr(r):
            data = _samples(family, r, 120, (seed, "int", r))
            net.train([(list(x) + ([1.0 if r == "A" else -1.0]
                                   if arm == "B" else []), t)
                       for x, t in data], 3, 0.05)
        tr("A")
        a_after_a, b_after_a = ev("A"), ev("B")
        tr("B")
        out[arm] = {"A_after_A": round(a_after_a, 4),
                    "B_after_A": round(b_after_a, 4),
                    "A_after_B": round(ev("A"), 4),
                    "B_after_B": round(ev("B"), 4),
                    "forgetting_A": round(ev("A") - a_after_a, 4)}
    return out


def main(outdir="results/autonomous-fixture"):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for family in ENVS:
        for seed in SEEDS:
            for arm in "ABCDEFGH":
                rows.append(_run(arm, family, seed))
    report = {"question": "can blank cells discover useful "
                          "training allocations themselves?",
              "interference_probe": interference_probe(),
              "rows": rows}
    (out / "report.json").write_text(json.dumps(report, indent=1))
    for family in ENVS:
        line = []
        for arm in "ABCDEFGH":
            rs = [r for r in rows if r["arm"] == arm
                  and r["family"] == family]
            mse = statistics.mean(r["combined_mse"] for r in rs)
            sd = statistics.stdev([r["combined_mse"] for r in rs])
            d = statistics.mean(r["differentiation"]["mean_D"] or 0
                                for r in rs)
            line.append("%s %.3f±%.3f/D%.3f" % (arm, mse, sd, d))
        print("%-12s %s" % (family, " | ".join(line)))
    print("interference:", json.dumps(report["interference_probe"]))
    return report


if __name__ == "__main__":
    main()
