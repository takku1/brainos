"""Differentiation fixture (demo-only, isolated, authorized).

Question: under what developmental conditions do initially blank
stem cells become FUNCTIONALLY different in a useful way?

Arms (fixed population 4, identical TinyNet machinery, same
streams per seed, per-cell matched training epochs):
  A  single full-view learner (control)
  B  population, full view, identical training
  C  population, full view, temporary birth curriculum only
  D  population, persistent ASYMMETRIC INFORMATION (fixed masks)
  E  population, full view, persistent asymmetric TRAINING
  F  asymmetric information + selective peer teaching (distill)

Environments: cyber campaigns (separable signal families) and a
homogeneous baseline-only control where specialization should
NOT pay. Masks/curricula in C/D/E are EXTERNALLY ASSIGNED
experimental interventions — a positive result shows asymmetry
enables differentiation, never that the organism formed niches
autonomously (that is the subsequent hypothesis, doc 64).

Washout (arm C): competence profile measured at birth, after
curriculum, and after 10/20/final ordinary cycles.

Metrics: full competence matrix per cell x campaign, src
differentiation_index (D + mean_q), best-per-campaign population
competence, with/without-cell ablation (marginal contribution),
actual flops from net counters. No live stores are touched.
"""
import json
import statistics
from pathlib import Path

from brainos.complement import differentiation_index
from brainos.nets import TinyNet

from cyber_env import CyberSeasons

SEEDS = (500, 501, 502, 503)
CYCLES = 30
POP = 4
EPOCHS = 3
VIEWS = ([1, 1, 0, 0], [0, 0, 1, 1], [1, 0, 1, 0], [0, 1, 0, 1])
CAMPAIGNS = list(CyberSeasons().schedule())
UNIQUE_CAMPAIGNS = sorted(set(CAMPAIGNS))


def _masked(x, view):
    return [xi * v for xi, v in zip(x, view)] if view else list(x)


def _competence(nets, env, seed, views=None):
    """Held-out MSE per net per campaign (each net evaluated on
    the information it actually receives)."""
    out = {}
    for i, net in enumerate(nets):
        view = views[i] if views else None
        per = {}
        for camp in UNIQUE_CAMPAIGNS:
            _, probe = env.train_block(camp, seed, salt=99)
            per[camp] = sum((net.predict(_masked(x, view)) - t) ** 2
                            for x, t in probe) / len(probe)
        out[net.id] = per
    return out


def _train(net, data, view=None, epochs=EPOCHS):
    if view:
        data = [(_masked(x, view), t) for x, t in data]
    net.train(data, epochs, 0.05)


def _run_arm(arm, seed, env_name="cyber"):
    env = CyberSeasons()
    campaigns = UNIQUE_CAMPAIGNS if env_name == "cyber" else ["baseline"]
    schedule = CAMPAIGNS if env_name == "cyber" else ["baseline"] * CYCLES
    n_nets = 1 if arm == "A" else POP
    nets = [TinyNet("c%d" % i, 4, 6, seed * 100 + i)
            for i in range(n_nets)]
    views = [VIEWS[i % len(VIEWS)] for i in range(n_nets)] \
        if arm in ("D", "F") else [None] * n_nets
    washout = {}
    if arm == "C":
        washout["before_curriculum"] = _competence(nets, env, seed)
        for i, net in enumerate(nets):
            camp = campaigns[i % len(campaigns)]
            train, _ = env.train_block(camp, seed, salt=1)
            _train(net, train)
        washout["after_curriculum"] = _competence(nets, env, seed)
    for cyc in range(CYCLES):
        camp = schedule[cyc % len(schedule)]
        train, _ = env.train_block(camp, seed + cyc, salt=cyc)
        for i, net in enumerate(nets):
            if arm == "E":
                # Persistent asymmetric training: each cell trains
                # only on its assigned campaign's blocks.
                own = campaigns[i % len(campaigns)]
                if camp != own:
                    continue
            _train(net, train, views[i])
        if arm == "F":
            # Selective teaching: best cell per campaign distills
            # into the weakest (teacher preds on student's view).
            comp = _competence(nets, env, seed, views)
            for camp2 in campaigns:
                ids = sorted(nets, key=lambda n: comp[n.id][camp2])
                teacher, student = ids[0], ids[-1]
                if teacher.id == student.id:
                    continue
                tdata, _ = env.train_block(camp2, seed, salt=5)
                si = nets.index(student)
                blended = [(_masked(x, views[si]),
                            0.5 * t + 0.5 * teacher.predict(
                                _masked(x, views[nets.index(teacher)])))
                           for x, t in tdata[:60]]
                student.train(blended, 2, 0.05)
        if arm == "C" and cyc + 1 in (10, 20):
            washout["after_%d_cycles" % (cyc + 1)] = \
                _competence(nets, env, seed)
    comp = _competence(nets, env, seed, views)
    # With/without-cell ablation on population best-per-campaign.
    def pop_best(matrix):
        return {c: min(per[c] for per in matrix.values())
                for c in campaigns}
    full = pop_best(comp)
    ablation = {}
    for net in nets:
        rest = {k: v for k, v in comp.items() if k != net.id}
        if rest:
            without = pop_best(rest)
            ablation[net.id] = {
                c: round(without[c] - full[c], 4) for c in campaigns}
    return {"arm": arm, "seed": seed, "env": env_name,
            "competence": comp,
            "differentiation": differentiation_index(comp),
            "pop_best": full, "ablation": ablation,
            "flops": sum(n.flops for n in nets),
            "washout": washout}


def main(outdir="results/differentiation-fixture"):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for env_name in ("cyber", "homogeneous"):
        for seed in SEEDS:
            for arm in "ABCDEF":
                rows.append(_run_arm(arm, seed, env_name))
    (out / "report.json").write_text(json.dumps(
        {"question": "conditions for useful functional "
                     "differentiation from blank cells",
         "note": "C/D/E masks+curricula are externally assigned "
                 "interventions; positive results enable, but do "
                 "not demonstrate, autonomous niche formation",
         "rows": rows}, indent=1))
    for env_name in ("cyber", "homogeneous"):
        print("== %s ==" % env_name)
        for arm in "ABCDEF":
            rs = [r for r in rows if r["arm"] == arm
                  and r["env"] == env_name]
            d = statistics.mean(r["differentiation"]["mean_D"] or 0
                                for r in rs)
            mq = statistics.mean(
                statistics.mean(v["mean_q"] for v in
                                r["differentiation"]["per_cell"].values())
                for r in rs)
            best = statistics.mean(
                statistics.mean(r["pop_best"].values()) for r in rs)
            insider = statistics.mean(
                r["pop_best"].get("insider", r["pop_best"][
                    list(r["pop_best"])[0]]) for r in rs)
            print(" %s D=%.3f mean_q=%.3f pop_best_mse=%.3f "
                  "insider_best=%.3f flops=%.2fM"
                  % (arm, d, mq, best, insider,
                     statistics.mean(r["flops"] for r in rs) / 1e6))
    return rows


if __name__ == "__main__":
    main()
