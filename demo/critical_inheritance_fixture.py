"""Critical inheritance fixture (demo-only, isolated). Doc 84 prereg.

Follow-up to docs 68/69 on the same environments (imported from the
frozen cumulative_fixture, not modified). Two questions doc 69 left:

1. Rogers' paradox: stale inheritance was harmless in doc 69 because a
   fully plastic copy unlearns as fast as a blank learns. Does it bite
   when inheritance is NON-PLASTIC (a frozen primitive: inherited
   hidden layer fixed, only the readout learns)?
2. Is the cheap SEQUENTIAL critical learner (copy, check after one
   step, reset to blank on stall; core ``critical_adopt``) worth it
   where the doc-69 parallel probe was not?

Arms (each its own lineage): R rediscover; W inherit plastic;
C critical plastic; F inherit frozen; CF critical frozen (reset to a
blank plastic learner on stall). The kept learner always gets the
full MAX_EPOCHS budget; a discarded copy's spend stays charged.
Frozen nets are charged full training flops (conservative for F).
"""
import json
import statistics
from pathlib import Path

import cumulative_fixture as cf
from brainos.ecology.inheritance import critical_adopt

SEEDS = (760, 761, 762, 763, 764, 765, 766, 767)
ARMS = ("R", "W", "C", "F", "CF")
STALL = 0.6          # validation nMSE after one STEP; calibrated on seeds 1-2


class Frozen:
    """Inherited net whose hidden layer is fixed; only readout learns."""

    def __init__(self, net):
        self.net = net
        self._hid = ([list(r) for r in net.w1], list(net.b1),
                     list(net.mask))

    def train(self, data, epochs, lr):
        loss = self.net.train(data, epochs, lr)
        self.net.w1 = [list(r) for r in self._hid[0]]
        self.net.b1 = list(self._hid[1])
        self.net.mask = list(self._hid[2])
        return loss

    def __getattr__(self, k):
        return getattr(self.net, k)


def run_generation(arm, env, gen, seed, parent):
    train = cf.samples(env, gen, seed, "train", cf.N_TRAIN)
    val = cf.samples(env, gen, seed, "val", cf.N_VAL)
    probe = cf.samples(env, gen, seed, "probe", cf.N_PROBE)
    extra = 0
    rec = {"choice": "blank"}
    frozen_arm = arm in ("F", "CF")

    def inherit():
        if parent is None:
            return None
        base = parent.net if isinstance(parent, Frozen) else parent
        c = cf._clone(base, seed, gen)
        return Frozen(c) if frozen_arm else c

    if arm == "R" or parent is None:
        net = cf._blank(seed, gen)
    elif arm in ("W", "F"):
        net = inherit()
        extra += parent.n_params()
        rec = {"choice": "inherit"}
    else:  # C, CF
        net, rec = critical_adopt(
            inherit(), lambda: cf._blank(seed, gen),
            lambda n: n.train(train, cf.STEP, cf.LR),
            lambda n: cf.nmse(n, val),
            check_after=1, stall_threshold=STALL,
            cost=lambda n: n.flops)
        extra += parent.n_params() + rec.get("discarded_cost", 0)
    first = cf._train_tracked(net, train, probe, cf.MAX_EPOCHS)
    return net, {"arm": arm, "env": env, "gen": gen, "seed": seed,
                 "choice": rec["choice"],
                 "validation_error": rec.get("validation_error"),
                 "reached": first is not None,
                 "flops_to_competence": (first[1] + extra) if first else None,
                 "final_nmse": cf.nmse(net, probe),
                 "total_flops": net.flops + extra}


def run_lineage(arm, env, seed):
    parent, rows = None, []
    for gen in range(1, cf.GENERATIONS + 1):
        parent, row = run_generation(arm, env, gen, seed, parent)
        rows.append(row)
    return rows


def main(outdir="results/critical-inheritance-fixture", seeds=SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [r for env in cf.ENVS for s in seeds for a in ARMS
            for r in run_lineage(a, env, s)]
    (out / "report.json").write_text(json.dumps(
        {"question": "Rogers' paradox under non-plastic inheritance; "
                     "sequential critical learner",
         "prereg": "docs/current/84-prereg-critical-inheritance.md",
         "seeds": list(seeds), "stall": STALL, "rows": rows}, indent=1))
    for env in cf.ENVS:
        print("== %s" % env)
        for gen in range(1, cf.GENERATIONS + 1):
            cells = []
            for a in ARMS:
                rs = [r for r in rows if (r["env"], r["gen"], r["arm"])
                      == (env, gen, a)]
                cells.append("%s nmse=%.3f cost=%7.0f keep=%.2f" % (
                    a, statistics.median(r["final_nmse"] for r in rs),
                    statistics.median(cf._cost(r) for r in rs),
                    sum(r["choice"] == "inherit" for r in rs) / len(rs)))
            print(" g%d %s" % (gen, " | ".join(cells)))
    return rows


if __name__ == "__main__":
    main()
