"""Endogenous functional fission fixture (demo-only, isolated).

Research question: can a single cell detect, from its OWN learning
geometry, that two of its responsibilities interfere, and divide
along that boundary only when division actually pays?

This is the internal reason for division (functional conflict
inside one cell), distinct from the external reason already in
demo/division.py (unmet demand). Background: multi-task task
grouping (Standley et al., ICML 2020) and lookahead inter-task
affinity (Fifty et al., NeurIPS 2021). "Endogenous functional
fission" is a BrainOS working term, not an established mechanism.

Layering: the measurement lives in core (TinyNet.loss_gradient,
complement.task_affinity, complement.lookahead_affinity). The
policy (pressure, partition, trial, accept/rollback) lives HERE.
Cyber is not involved; the environment is the separability family
from demo/separability_fixture.py (doc 66), whose positive control
is already established (specialists pay in separable, not in
homogeneous or entangled).

Mechanism (arm F):
  1. Parent cell trains on both responsibilities (A, B).
  2. Every CHECK_EVERY cycles it measures lookahead transfer on
     fresh validation batches. Pressure = EWMA of (1 - min
     transfer); sustained pressure above THRESH for K_SUSTAIN
     checks triggers a fission TRIAL (pressure alone never splits).
  3. Trial (candidate-then-promote, budget-matched): two children
     cloned from the parent each train on their group while a
     copy of the parent continues on everything, TRIAL_CYCLES
     cycles. Accept if the children's validation MSE beats the
     continued parent by MARGIN; otherwise roll back to the
     continued parent. Trial compute is charged either way.

Arms: G generalist (never divides); F pressure-triggered trial;
T trial at every check (no pressure signal; tests whether the
signal saves compute); X forced split at the first check (no
trial; tests whether the gate prevents harmful division); S
prescribed specialists from birth (reference only).

Pre-registered predictions (written before the evaluation seeds
ran): F divides and beats G in separable; F does not keep a
division in homogeneous or entangled; T matches F's accuracy but
spends more compute; X is worse than G in homogeneous+scarce.
Calibration seeds (600-601) choose THRESH; evaluation seeds
(610-613) are never used for tuning. The probe is evaluator-only.

Routing at scoring time is by responsibility assignment (the
organism knows which requirement it is serving), never by
oracle-min over cells.
"""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brainos.ecology.complement import (lookahead_affinity,  # noqa: E402
                                        task_affinity)
from brainos.ecology.nets import TinyNet  # noqa: E402
from separability_fixture import (FAMILIES, RESOURCES,  # noqa: E402
                                  _samples)

CAL_SEEDS = (600, 601)
EVAL_SEEDS = (610, 611, 612, 613)
CYCLES = 24
LR = 0.05
BATCH = 120
VAL = 80
CHECK_EVERY = 3
WARMUP = 3            # first check at cycle 3 (cells need a function)
EWMA = 0.5
K_SUSTAIN = 2
THRESH = 1.0          # frozen from calibration seeds 600-601: pressure
                      # > 1 means EWMA transfer < 0, i.e. a step on one
                      # responsibility actively hurts the other.
                      # Homogeneous/entangled sat at 0.1-0.6 with
                      # single-check spikes near convergence (tiny
                      # self-improvement denominators); K_SUSTAIN=2
                      # absorbs those. Separable reached 1.5-3.5.
TRIAL_CYCLES = 4
MARGIN = 0.05
REGIMES = ("A", "B")
ARMS = ("G", "F", "T", "X", "S")


class Ledger:
    """Compute ledger: sums per-call flop deltas so cloned cells do
    not double-count inherited counters. Measurement and failed
    trials are charged like any training."""

    def __init__(self):
        self.flops = 0

    def run(self, net, fn, *a, **kw):
        before = net.flops
        out = fn(*a, **kw)
        self.flops += net.flops - before
        return out


def _clone(net, new_id):
    c = TinyNet(new_id, net.n_in, net.n_hidden, 0, net.mask_l1)
    c.restore(net.snapshot())
    return c


def _batch(family, regime, seed, cyc, tag="train"):
    return _samples(family, regime, BATCH if tag == "train" else VAL,
                    (seed, cyc, regime, tag))


def _mse(net, data):
    return net.evaluate(data)["mse"]


def partition(transfer, labels):
    """Split responsibilities into two groups along the weakest
    transfer. Seeds: the pair with the lowest symmetric transfer;
    every other label joins the seed it transfers best with. With
    two labels this is the trivial {a}|{b} split."""
    def sym(a, b):
        vals = [transfer[k] for k in ((a, b), (b, a)) if k in transfer]
        return sum(vals) / len(vals) if vals else 0.0
    pairs = [(a, b) for i, a in enumerate(labels) for b in labels[i + 1:]]
    sa, sb = min(pairs, key=lambda p: sym(*p))
    ga, gb = [sa], [sb]
    for lab in labels:
        if lab in (sa, sb):
            continue
        (ga if sym(lab, sa) >= sym(lab, sb) else gb).append(lab)
    return tuple(sorted(ga)), tuple(sorted(gb))


class FissionController:
    """Policy for one cell: pressure from measured transfer, trial
    gating, rollback. Holds no ground truth about the family."""

    def __init__(self, thresh=THRESH, k=K_SUSTAIN, ewma=EWMA,
                 use_pressure=True):
        self.thresh, self.k, self.ewma = thresh, k, ewma
        self.use_pressure = use_pressure
        self.pressure = None
        self.above = 0
        self.history = []

    def observe(self, cyc, aff, cos):
        mt = aff["min_transfer"]
        raw = 1.0 - (mt if mt is not None else 1.0)
        self.pressure = raw if self.pressure is None else (
            self.ewma * raw + (1 - self.ewma) * self.pressure)
        self.above = self.above + 1 if self.pressure > self.thresh else 0
        self.history.append({"cycle": cyc, "min_transfer": mt,
                             "pressure": self.pressure,
                             "grad_cos": cos["min_value"]})
        if not self.use_pressure:
            return True
        return self.above >= self.k


def _measure(parent, family, seed, cyc, ledger):
    val = {r: _batch(family, r, seed, cyc, "val") for r in REGIMES}
    grads = {r: ledger.run(parent, parent.loss_gradient, val[r])
             for r in REGIMES}
    cos = task_affinity(grads)
    aff = ledger.run(parent, lookahead_affinity, parent, val, LR)
    return aff, cos


def _trial(parent, family, seed, start, cfg, groups, ledger):
    """Budget-matched trial. Returns (accepted, cells, next_cycle,
    record)."""
    cont = _clone(parent, parent.id + ".cont")
    kids = {g: _clone(parent, parent.id + ".%s" % "".join(g))
            for g in groups}
    end = min(CYCLES, start + TRIAL_CYCLES)
    for cyc in range(start, end):
        for r in REGIMES:
            data = _batch(family, r, seed, cyc)
            ledger.run(cont, cont.train, data, cfg["epochs"], LR)
            for g, kid in kids.items():
                if r in g:
                    ledger.run(kid, kid.train, data, cfg["epochs"], LR)
    val = {r: _batch(family, r, seed, end, "trialval") for r in REGIMES}
    cont_mse = statistics.mean(_mse(cont, val[r]) for r in REGIMES)
    kid_mse = statistics.mean(
        _mse(next(k for g, k in kids.items() if r in g), val[r])
        for r in REGIMES)
    accepted = kid_mse < cont_mse * (1.0 - MARGIN)
    rec = {"start": start, "end": end, "groups": [list(g) for g in groups],
           "continue_mse": cont_mse, "children_mse": kid_mse,
           "accepted": accepted}
    if accepted:
        return True, {r: next(k for g, k in kids.items() if r in g)
                      for r in REGIMES}, end, rec
    return False, {r: cont for r in REGIMES}, end, rec


def run(arm, family, resource, seed, thresh=THRESH):
    cfg = RESOURCES[resource]
    ledger = Ledger()
    parent = TinyNet("c0", 4, cfg["hidden"], seed * 100)
    if arm == "S":
        b = TinyNet("c1", 4, cfg["hidden"], seed * 100 + 1)
        cells = {"A": parent, "B": b}
    else:
        cells = {r: parent for r in REGIMES}
    ctl = FissionController(thresh=thresh, use_pressure=(arm != "T"))
    trials, split_at = [], None
    divided = arm == "S"
    cyc = 0
    while cyc < CYCLES:
        check = (not divided and arm in ("F", "T", "X", "M")
                 and cyc >= WARMUP and (cyc - WARMUP) % CHECK_EVERY == 0)
        if check:
            p = cells["A"]
            aff, cos = _measure(p, family, seed, cyc, ledger)
            fire = ctl.observe(cyc, aff, cos)
            groups = partition(aff["transfer"], list(REGIMES))
            if arm == "X":
                cells = {r: _clone(p, p.id + "." + r) for r in REGIMES}
                divided, split_at = True, cyc
            elif fire and arm != "M":
                ok, cells, cyc, rec = _trial(p, family, seed, cyc, cfg,
                                             groups, ledger)
                rec["pressure"] = ctl.pressure
                trials.append(rec)
                if ok:
                    divided, split_at = True, rec["start"]
                continue
        for r in REGIMES:
            net = cells[r]
            ledger.run(net, net.train, _batch(family, r, seed, cyc),
                       cfg["epochs"], LR)
        cyc += 1
    comp = {}
    for r in REGIMES:
        probe = _samples(family, r, 72, (seed, "probe"))
        comp[r] = _mse(cells[r], probe)
    return {"arm": arm, "family": family, "resource": resource,
            "seed": seed, "probe_mse": comp,
            "combined_mse": statistics.mean(comp.values()),
            "divided": divided, "split_at": split_at,
            "n_trials": len(trials), "trials": trials,
            "pressure_history": ctl.history, "flops": ledger.flops}


def calibrate(seeds=CAL_SEEDS):
    """Calibration seeds only. Arm M measures at every check and
    never divides (the full transfer trajectory); arm T trials at
    every check (does division pay here at all?). Used once to
    freeze THRESH."""
    rows = []
    for family in FAMILIES:
        for resource in RESOURCES:
            for seed in seeds:
                m = run("M", family, resource, seed)
                r = run("T", family, resource, seed)
                h = m["pressure_history"]
                mts = [x["min_transfer"] for x in h
                       if x["min_transfer"] is not None]
                accepted = [t["accepted"] for t in r["trials"]]
                rows.append({"family": family, "resource": resource,
                             "seed": seed, "min_transfer": mts,
                             "grad_cos": [x["grad_cos"] for x in h],
                             "trial_accepted": accepted})
                print("%-12s %-7s %d transfer=%s cos=%s accepted=%s" % (
                    family, resource, seed,
                    [round(m, 2) for m in mts],
                    [round(x["grad_cos"], 2) for x in h], accepted))
    return rows


def main(outdir="results/fission-fixture", seeds=EVAL_SEEDS):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [run(arm, family, resource, seed)
            for family in FAMILIES for resource in RESOURCES
            for seed in seeds for arm in ARMS]
    (out / "report.json").write_text(json.dumps(
        {"question": "can a cell divide along its own internal conflict, "
                     "only when division pays?",
         "frozen": {"THRESH": THRESH, "K_SUSTAIN": K_SUSTAIN,
                    "EWMA": EWMA, "MARGIN": MARGIN,
                    "TRIAL_CYCLES": TRIAL_CYCLES,
                    "CHECK_EVERY": CHECK_EVERY, "seeds": list(seeds)},
         "rows": rows}, indent=1, default=str))
    for family in FAMILIES:
        for resource in RESOURCES:
            line = []
            for arm in ARMS:
                rs = [r for r in rows if r["arm"] == arm
                      and r["family"] == family
                      and r["resource"] == resource]
                mse = statistics.mean(r["combined_mse"] for r in rs)
                div = sum(r["divided"] for r in rs)
                fl = statistics.mean(r["flops"] for r in rs) / 1e6
                line.append("%s %.3f div%d/%d %.1fM" % (
                    arm, mse, div, len(rs), fl))
            print("%-12s %-7s %s" % (family, resource, " | ".join(line)))
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "calibrate":
        calibrate()
    else:
        main()
