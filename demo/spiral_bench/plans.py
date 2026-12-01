"""Plan generation for each phase (doc 88 section 9). Writes results/spiral/<phase>/plan.jsonl.

Matching: every core is sized to the spiral core's parameter count (n=64, rank=4) within +-10%.
In-distribution validation conditions (used for hyperparameter selection, never the extrapolation ones):
  A: delay 5, pairs <= 4   B: delay 5   C: k1-8   D: all
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import train as T
from .models import SeqModel, core_params, match_hidden

ROOT = Path("results/spiral")
BASE_CORES = ["spiral", "spiral_inj", "tanh", "gru", "lstm", "antisym", "ortho", "gated1"]
SPIRAL_N, SPIRAL_R = 64, 4

ITERS = dict(A=3000, B=3000, C=3000, C_adapt=3000, D=2500, Dp=2500)
BATCH = dict(A=128, B=128, C=256, C_adapt=256, D=128, Dp=128)
LR_GRID = [3e-4, 1e-3, 3e-3]

ABLATIONS = {   # name -> (core, core_kw)   all on task C, sized at n=64 like the full model
    "full": ("spiral", {}),
    "no_excitation": ("spiral", {"excitation": "none"}),
    "fixed_excitation": ("spiral", {"excitation": "fixed"}),
    "no_rotation": ("spiral", {"rotation": "none"}),
    "fixed_rotation": ("spiral", {"rotation": "fixed"}),
    "unconstrained_transform": ("spiral", {"rotation": "unconstrained"}),
    "direction_free_gain": ("spiral", {"gain": "state"}),
    "constant_gain": ("spiral", {"gain": "constant"}),
    "m4": ("spiral", {"m": 4}),
    "m16": ("spiral", {"m": 16}),
    "dense_solver": ("spiral", {"solver": "dense", "rank": SPIRAL_N // 2}),
    "lowrank_r16": ("spiral", {"rank": 16}),
}


def in_dist(task: str, cond: str) -> bool:
    if task == "A": return cond.endswith("_l5") and not cond.startswith("p6")
    if task == "B": return cond.endswith("delay5")
    if task in ("C", "C_adapt"): return cond == "k1-8"
    return True


def hidden_for(core: str, task: str, core_kw=None) -> int:
    spec = T.task_spec(task)
    if core == "spiral":
        return SPIRAL_N
    target = core_params(SeqModel("spiral", spec["d_raw"], spec["n_classes"], SPIRAL_N, rank=SPIRAL_R))
    kw = {"rank": SPIRAL_R} if core.startswith("spiral") else {}
    return match_hidden(core, target, spec["d_raw"], spec["n_classes"], **kw)


def cfg(phase, task, core, seed, lr, name=None, core_kw=None, **extra):
    name = name or core
    kw = {"rank": SPIRAL_R} | (core_kw or {}) if core.startswith("spiral") else (core_kw or {})
    c = dict(task=task, core=core, core_kw=kw, hidden=hidden_for(core, task), seed=seed, lr=lr,
             iters=ITERS[task], batch=BATCH[task], out_root=str(ROOT), log_every=100,
             out=str(ROOT / phase / task / name / f"lr{lr:g}" / f"seed{seed}"))
    c.update(extra)
    return c


def write(phase, cfgs):
    p = ROOT / phase / "plan.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(c) for c in cfgs) + "\n")
    print(f"{p}: {len(cfgs)} runs")


def plan_smoke():
    cfgs = []
    for task in ["A", "B", "C", "C_adapt", "Dp"]:
        for core in BASE_CORES:
            cfgs.append(cfg("phase3_smoke", task, core, 0, 1e-3, iters=600 if task != "Dp" else 400,
                            eval_per_k=32, interventions=False))
    write("phase3_smoke", cfgs)


def plan_pilot():
    cfgs = []
    for task in ["A", "B", "C", "Dp"]:
        for core in BASE_CORES:
            for lr in LR_GRID:
                cfgs.append(cfg("phase4_pilot", task, core, 1, lr, interventions=False))
    write("phase4_pilot", cfgs)


FINAL_SEEDS = [500, 501, 502, 503, 504]
TAUS = [0.0, 0.003, 0.01, 0.03]


def selected_lr():
    return json.loads((ROOT / "phase4_pilot" / "selected_lr.json").read_text())


def plan_final():
    """Phase 5/6: frozen by doc 89 before this is generated."""
    lr = selected_lr()
    cfgs = []
    for task in ["A", "B", "C", "Dp"]:                 # main comparison, parameter-matched
        for core in BASE_CORES:
            for s in FINAL_SEEDS:
                cfgs.append(cfg("phase5_final", task, core, s, lr[f"{task}|{core}"], final=True,
                                eval_per_k=200, val_every=None))
    for core in ["spiral", "gru"]:                      # adaptive depth on C, tau sweep -> Pareto
        for tau in TAUS:
            for s in FINAL_SEEDS:
                cfgs.append(cfg("phase5_final", "C_adapt", core, s, lr[f"C|{core}"], name=f"{core}_tau{tau:g}",
                                final=True, tau=tau, max_steps=40, eval_per_k=200))
    for name, (core, kw) in ABLATIONS.items():          # ablations on C
        if name == "full":
            continue
        for s in FINAL_SEEDS:
            cfgs.append(cfg("phase5_final", "C", core, s, lr["C|spiral"], name=f"abl_{name}", core_kw=kw,
                            final=True, eval_per_k=200))
    write("phase5_final", cfgs)


if __name__ == "__main__":
    {"smoke": plan_smoke, "pilot": plan_pilot, "final": plan_final}[sys.argv[1]]()
