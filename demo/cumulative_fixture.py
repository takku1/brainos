"""Cumulative development fixture (demo-only, isolated). Doc 68 prereg.

Research question: can a generation inherit what its predecessor
learned cheaply enough to start further ahead (the cultural ratchet),
and does a critical learner, one that tests inherited knowledge
against its own trial before adopting it, avoid the cost of
inheriting knowledge the world has made obsolete (Rogers' paradox)?

Environments (latent structure is evaluator-only; every arm sees the
same samples per (env, generation, seed)):
  cumulative  gen g target = c_0 + ... + c_{g-1}: each generation
              adds one component; prior knowledge stays valid.
  shifted     gens 1-2 as cumulative; at gen 3 the world changes to
              new components on other features (e_0, then e_0+e_1).
  unrelated   each generation an unrelated single component
              (negative control: inheritance should not help).

Arms (each arm is its own lineage; nothing crosses lineages):
  R    rediscover: blank init every generation.
  W    inherit weights: start from the predecessor's final net.
  T    teach: blank student imitates the predecessor on the training
       inputs for TEACH_EPOCHS, then trains on true targets.
  V    critical learner: train a blank candidate and an inherited
       candidate PROBE_EPOCHS each, keep whichever has lower
       validation error (validation split, never the held probe),
       continue training it. The loser's cost is charged.
  Rnd  control for V: same probe cost, choice by seeded coin flip.

Every flop is charged: training, probe losers, weight copy, teacher
inference. Budget per generation is fixed (MAX_EPOCHS of training
for the kept net), so final error compares like with like.
"""
import hashlib
import json
import math
import random
import statistics
from pathlib import Path

from brainos.ecology.nets import TinyNet

SEEDS = (720, 721, 722, 723, 724, 725, 726, 727)
ENVS = ("cumulative", "shifted", "unrelated")
ARMS = ("R", "W", "T", "V", "Rnd")
GENERATIONS = 4
N_IN, HIDDEN, LR = 4, 8, 0.2
N_TRAIN, N_VAL, N_PROBE = 96, 48, 96
MAX_EPOCHS, STEP = 60, 2   # LR/budget calibrated on engineering seeds 1-2
PROBE_EPOCHS, TEACH_EPOCHS = 4, 6
COMPETENCE = 0.25   # normalized MSE (MSE / target variance) <= 0.25


# Components avoid pure even functions (cos, x^2, x_i*x_j): a blank
# zero-bias tanh net starts odd-symmetric and gets ~zero gradient
# toward them, which would make "blank cannot learn it" an artifact of
# init symmetry rather than of missing knowledge (engineering seeds 1-2).
def _c(k, x):
    return (math.sin(2 * x[0]),
            0.8 * math.sin(1.5 * (x[1] + x[2])),
            0.6 * math.tanh(2 * x[3] - 0.5),
            0.7 * math.tanh(2 * (x[0] - x[3])))[k]


def _e(k, x):
    return (0.9 * math.sin(2.5 * x[2] + 0.6),
            -0.7 * math.tanh(2 * x[1] + x[3]))[k]


def target(env, gen, x):
    """Noise-free target for generation gen (1-based)."""
    if env == "cumulative" or (env == "shifted" and gen <= 2):
        return sum(_c(k, x) for k in range(gen))
    if env == "shifted":
        return sum(_e(k, x) for k in range(gen - 2))
    return (_c(0, x), _e(0, x), _c(1, x), _e(1, x))[gen - 1]


def _rng(*key):
    h = hashlib.sha256(("cum:" + ":".join(map(str, key))).encode())
    return random.Random(int(h.hexdigest(), 16) % (2 ** 31))


def samples(env, gen, seed, split, n):
    rng = _rng(env, gen, seed, split)
    out = []
    for _ in range(n):
        x = [rng.uniform(-1, 1) for _ in range(N_IN)]
        out.append((x, target(env, gen, x) + rng.gauss(0, 0.05)))
    return out


def nmse(net, data):
    ys = [t for _, t in data]
    var = statistics.pvariance(ys) or 1e-9
    return net.evaluate(data)["mse"] / var


def _blank(seed, gen, tag="b"):
    h = int(hashlib.sha256(("init:%s:%s:%s" % (seed, gen, tag)).encode())
            .hexdigest(), 16) % (2 ** 31)
    return TinyNet("g%d%s" % (gen, tag), N_IN, HIDDEN, h)


def _clone(net, seed, gen, tag="w"):
    c = _blank(seed, gen, tag)
    c.restore(net.snapshot())
    c.flops = 0
    c.experience = 0
    return c


def _train_tracked(net, train, probe, epochs, start_epoch=0):
    """Train in STEP chunks; return epoch index of first competence."""
    first = None
    e = start_epoch
    while e < epochs:
        net.train(train, min(STEP, epochs - e), LR)
        e += min(STEP, epochs - e)
        if first is None and nmse(net, probe) <= COMPETENCE:
            first = (e, net.flops)
    return first


def run_generation(arm, env, gen, seed, parent, coin=None):
    train = samples(env, gen, seed, "train", N_TRAIN)
    val = samples(env, gen, seed, "val", N_VAL)
    probe = samples(env, gen, seed, "probe", N_PROBE)
    extra = 0          # charged flops not held by the kept net
    choice = None
    if parent is None or arm == "R":
        net = _blank(seed, gen)
        choice = "blank"
        first = _train_tracked(net, train, probe, MAX_EPOCHS)
    elif arm == "W":
        net = _clone(parent, seed, gen)
        extra += parent.n_params()                     # copy cost
        choice = "inherit"
        first = _train_tracked(net, train, probe, MAX_EPOCHS)
    elif arm == "T":
        net = _blank(seed, gen)
        imitation = [(x, parent.predict(x)) for x, _ in train]
        extra += len(train) * parent.n_params()        # teacher inference
        net.train(imitation, TEACH_EPOCHS, LR)
        choice = "taught"
        first = _train_tracked(net, train, probe, MAX_EPOCHS)
    else:  # V or Rnd: probe both candidates, keep one
        blank = _blank(seed, gen)
        inher = _clone(parent, seed, gen)
        extra += parent.n_params()
        blank.train(train, PROBE_EPOCHS, LR)
        inher.train(train, PROBE_EPOCHS, LR)
        if arm == "V":
            keep_inh = nmse(inher, val) < nmse(blank, val)
        else:
            assert coin is not None, "Rnd needs a seeded coin"
            keep_inh = coin.random() < 0.5
        net, loser = (inher, blank) if keep_inh else (blank, inher)
        choice = "inherit" if keep_inh else "blank"
        extra += loser.flops
        first = None
        if nmse(net, probe) <= COMPETENCE:
            first = (PROBE_EPOCHS, net.flops)
        later = _train_tracked(net, train, probe, MAX_EPOCHS,
                               start_epoch=PROBE_EPOCHS)
        first = first or later
    total = net.flops + extra
    return net, {
        "arm": arm, "env": env, "gen": gen, "seed": seed,
        "choice": choice,
        "reached": first is not None,
        "flops_to_competence": (first[1] + extra) if first else None,
        "epochs_to_competence": first[0] if first else None,
        "final_nmse": nmse(net, probe),
        "total_flops": total,
    }


def run_lineage(arm, env, seed):
    coin = _rng("coin", env, seed)
    parent, rows = None, []
    for gen in range(1, GENERATIONS + 1):
        parent, row = run_generation(arm, env, gen, seed, parent, coin)
        rows.append(row)
    return rows


def _cost(r):
    """Censored cost-to-competence: total spent if never reached."""
    return r["flops_to_competence"] if r["reached"] else r["total_flops"]


def summarize(rows):
    out = {}
    for env in ENVS:
        for arm in ARMS:
            for gen in range(1, GENERATIONS + 1):
                rs = [r for r in rows if r["env"] == env
                      and r["arm"] == arm and r["gen"] == gen]
                if not rs:
                    continue
                out["%s/%s/%d" % (env, arm, gen)] = {
                    "reach": sum(r["reached"] for r in rs) / len(rs),
                    "median_cost": statistics.median(_cost(r) for r in rs),
                    "median_nmse": statistics.median(
                        r["final_nmse"] for r in rs),
                    "inherit_rate": sum(r["choice"] == "inherit"
                                        for r in rs) / len(rs),
                }
    return out


def paired_wins(rows, env, gen, a, b, key):
    """Seeds where arm a beats arm b on key (lower is better)."""
    wins = 0
    seeds = sorted({r["seed"] for r in rows})
    for s in seeds:
        ra = next(r for r in rows if (r["env"], r["gen"], r["seed"],
                                      r["arm"]) == (env, gen, s, a))
        rb = next(r for r in rows if (r["env"], r["gen"], r["seed"],
                                      r["arm"]) == (env, gen, s, b))
        wins += key(ra) < key(rb)
    return wins, len(seeds)


def main(outdir="results/cumulative-fixture", seeds=SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for env in ENVS:
        for seed in seeds:
            for arm in ARMS:
                rows.extend(run_lineage(arm, env, seed))
    summary = summarize(rows)
    (out / "report.json").write_text(json.dumps(
        {"question": "cumulative development: ratchet vs Rogers' paradox",
         "prereg": "docs/current/68-prereg-cumulative-development.md",
         "seeds": list(seeds), "summary": summary, "rows": rows},
        indent=1))
    for env in ENVS:
        print("== %s" % env)
        for gen in range(1, GENERATIONS + 1):
            cells = []
            for arm in ARMS:
                s = summary["%s/%s/%d" % (env, arm, gen)]
                cells.append("%s reach=%.2f cost=%7.0f nmse=%.3f inh=%.2f"
                             % (arm, s["reach"], s["median_cost"],
                                s["median_nmse"], s["inherit_rate"]))
            print(" g%d %s" % (gen, " | ".join(cells)))
    return rows, summary


if __name__ == "__main__":
    main()
