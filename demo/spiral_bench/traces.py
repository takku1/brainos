"""Record actual trained-model behaviour for the dashboard (doc 88 section 8). Reads checkpoints only.

For a fixed set of held-out task-C examples (test split, sealed seed): per-step R, rho, P, gain, rotation
magnitude, prediction confidence and intermediate predictions, for the full model and under interventions
(rho frozen, rotation off, gain constant, different computation budgets). One PCA basis is fitted on the
pooled latent states of all recorded runs of a model, so trajectories are comparable within it.

    python -m spiral_bench.traces results/spiral/phase5_final
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch

from . import data as D
from .train import TEST_SEED, build

N_EXAMPLES = 24


def pca_fit(X, k=3):
    mu = X.mean(0)
    _, _, Vt = np.linalg.svd(X - mu, full_matrices=False)
    return mu, Vt[:k]


@torch.no_grad()
def record(model, x, steps, intervene=None, h=None):
    if intervene:
        model.core.intervene = intervene
    try:
        out = model(x, think_steps=steps, record=True, h=h)
    finally:
        model.core.intervene = {}
    probs = out["step_logits"].softmax(-1)                     # (S, B, C)
    tr = out["trace"]
    res = dict(pred=probs.argmax(-1).T.tolist(), conf=probs.max(-1).values.T.tolist(),
               feat=torch.stack([t["feat"] for t in tr]).transpose(0, 1).cpu().numpy())
    for key in ("R", "P", "g", "q"):
        if key in tr[0]:
            res[key] = torch.stack([t[key] for t in tr]).T.tolist()
    res["rho"] = torch.stack([t["rho_state"] for t in tr]).T.tolist()
    if "halt" in out:
        res["halt"] = out["halt"].T.tolist()
    return res


def main(phase_dir: str):
    phase = Path(phase_dir)
    sets, _ = D.pointer_test_sets(TEST_SEED + 2, per_k=200)
    rng = np.random.default_rng(0)
    picks = []
    for name in ("k1-8", "k9-16", "k17-32"):
        s = sets[name]
        idx = rng.choice(len(s.y), N_EXAMPLES // 3, replace=False)
        picks += [(name, s, int(i)) for i in idx]
    x = torch.cat([s.x[:, i:i + 1] for _, s, i in picks], 1)
    y = [int(s.y[i]) for _, s, i in picks]
    examples = [dict(cond=n, k=int(s.meta["k"][i]), start=int(s.meta["start"][i]), f=s.meta["f"][i].tolist(), y=int(s.y[i]))
                for n, s, i in picks]
    out = dict(examples=examples, runs={})
    for run in ["spiral", "gru", "spiral_tau0.01", "gru_tau0.01"]:
        task = "C_adapt" if "tau" in run else "C"
        ck = phase / task / run
        cks = sorted(ck.rglob("ckpt.pt"))
        if not cks:
            continue
        state = torch.load(cks[0], map_location="cpu", weights_only=False)
        model = build(state["config"]); model.load_state_dict(state["state_dict"]); model.eval()
        steps = 40 if task == "C_adapt" else D.C_KMAX
        variants = {"full": record(model, x, steps)}
        if state["config"]["core"].startswith("spiral"):
            variants |= {"rho_frozen": record(model, x, steps, {"rho": "freeze"}),
                         "rotation_off": record(model, x, steps, {"rotation_off": True}),
                         "gain_const": record(model, x, steps, {"gain": 0.5}),
                         "budget_16": record(model, x, 16),
                         "h_2": record(model, x, steps, h=2.0)}
        else:
            variants |= {"budget_16": record(model, x, 16)}
        pooled = np.concatenate([v["feat"].reshape(-1, v["feat"].shape[-1]) for v in variants.values()])
        mu, comps = pca_fit(pooled)
        for v in variants.values():
            v["pca"] = np.einsum("bsd,kd->bsk", v["feat"] - mu, comps).round(4).tolist()
            del v["feat"]
        out["runs"][run] = dict(checkpoint=str(cks[0]), config=state["config"], variants=variants,
                                pca_note="PCA fitted on pooled states of this checkpoint's variants; 3 of n dims")
    (phase / "traces.json").write_text(json.dumps(out))
    print("wrote", phase / "traces.json", list(out["runs"]))


if __name__ == "__main__":
    main(sys.argv[1])
