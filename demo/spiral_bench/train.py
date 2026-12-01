"""Single-run trainer/evaluator for Track G (doc 88). One run = (task, model config, seed).

    python -m spiral_bench.train --config '<json>'     (run from repo root with PYTHONPATH=src;demo)

Writes <out>/metrics.json, curve.json, per_example.csv.gz, ckpt.pt. Test sets are only evaluated with
"final": true (sealed until the Phase 5 prereg freezes). Validation always.
Seeds: data streams and test sets use fixed offsets so every model sees identical data for a given seed.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from . import data as D
from .models import SeqModel, core_params, halt_decision, ponder_loss

VAL_SEED, TEST_SEED = 7_001, 9_001     # TEST_SEED sealed: used only when final=True


def task_spec(task, c_mode="static"):
    if task == "A": return dict(d_raw=D.A_VOCAB + 1, n_classes=D.A_CLASSES)
    if task == "B": return dict(d_raw=D.B_DIM, n_classes=D.B_SYM)
    if task in ("C", "C_adapt"):
        return dict(d_raw=D.C_SEQ_DIM if c_mode == "seq" else D.C_DIM, n_classes=D.C_CLASSES)
    if task in ("D", "Dp"): return dict(d_raw=1, n_classes=10)
    raise ValueError(task)


def build(cfg):
    D.configure_pointer(cfg.get("c_n", 10))
    spec = task_spec(cfg["task"], cfg.get("c_mode", "static"))
    return SeqModel(cfg["core"], spec["d_raw"], spec["n_classes"], cfg["hidden"],
                    halting=cfg["task"] == "C_adapt", d_in=cfg.get("d_in", 32), **cfg.get("core_kw", {}))


# ------------------------------------------------------------------ evaluation sets
def eval_sets(cfg, split):
    """Returns list of (condition_name, Batch-iterator-factory)."""
    task, seed = cfg["task"], VAL_SEED if split == "val" else TEST_SEED
    n = cfg.get("eval_n", 256)
    if task == "A":
        rng = np.random.default_rng(seed)
        return [(f"p{c['pairs']}_d{c['density']}_l{c['delay']}", [D.gen_assoc(rng, n, **c)]) for c in D.A_EVAL]
    if task == "B":
        rng = np.random.default_rng(seed + 1)
        return [(f"noise{c['noise']}_delay{c['delay']}", [D.gen_select(rng, n, **c)]) for c in D.B_EVAL]
    if task in ("C", "C_adapt"):
        sets, _ = D.pointer_test_sets(seed + 2, per_k=cfg.get("eval_per_k", 64))
        return [(k, [v]) for k, v in sets.items()]
    if task in ("D", "Dp"):
        root = str(Path(cfg["out_root"]) / "data")
        perm = 1234 if task == "Dp" else None
        if split == "val":
            img, y, _ = D.mnist_sequences(root, True, perm)
            img, y = img[55_000:], y[55_000:]
        else:
            img, y, _ = D.mnist_sequences(root, False, perm)
        idx = torch.arange(min(len(y), cfg.get("eval_limit", len(y))))
        return [("all", [D.mnist_batch(img, y, idx[i:i + 1000]) for i in range(0, len(idx), 1000)])]
    raise ValueError(task)


def test_hashes(cfg):
    if cfg["task"] in ("C", "C_adapt"):
        hs = set()
        for s in (VAL_SEED, TEST_SEED):
            _, h = D.pointer_test_sets(s + 2, per_k=cfg.get("eval_per_k", 64))
            hs |= h
        return hs
    return None


def run_model(model, b: D.Batch, cfg, device, intervene=None, record=False):
    x = b.x.to(device, non_blocking=True)
    task = cfg["task"]
    if intervene is not None:
        model.core.intervene = intervene
    try:
        seqc = cfg.get("c_mode", "static") == "seq"
        if task == "C":
            x = (D.pointer_seq_inputs(b, "flags") if seqc else D.pointer_inputs(b, "flags")).to(device)
            out = model(x, record=record)
            return out["logits"], torch.full((x.shape[1],), D.C_KMAX, device=device), out
        if task == "C_adapt":
            x = (D.pointer_seq_inputs(b, "k") if seqc else D.pointer_inputs(b, "k")).to(device)
            out = model(x, think_steps=cfg.get("max_steps", 40), record=record)
            logits, steps = halt_decision(out["halt"], out["step_logits"])
            return logits, steps, out
        out = model(x, record=record)
        return out["logits"], torch.full((x.shape[1],), x.shape[0], device=device), out
    finally:
        if intervene is not None:
            model.core.intervene = {}


@torch.no_grad()
def evaluate(model, cfg, device, split, rows=None, intervene=None):
    model.eval()
    res = {}
    for name, batches in eval_sets(cfg, split):
        correct = total = 0
        steps_sum = 0.0
        for b in batches:
            logits, steps, _ = run_model(model, b, cfg, device, intervene)
            pred = logits.argmax(-1).cpu()
            ok = (pred == b.y)
            correct += int(ok.sum()); total += len(ok); steps_sum += float(steps.float().sum())
            if rows is not None:
                for i in range(len(ok)):
                    r = dict(split=split, cond=name, y=int(b.y[i]), pred=int(pred[i]), steps=int(steps[i]))
                    for k, v in b.meta.items():
                        if k != "f":
                            r[k] = v[i].item() if hasattr(v[i], "item") else v[i]
                    rows.append(r)
        res[name] = dict(acc=correct / total, n=total, mean_steps=steps_sum / total)
    model.train()
    return res


# ------------------------------------------------------------------ costs
def measure_costs(model, cfg, device):
    from torch.utils.flop_counter import FlopCounterMode
    b = next(iter(eval_sets(cfg, "val")[0][1]))
    sl = lambda B: {k: np.repeat(np.asarray(v)[:1], B, axis=0) for k, v in b.meta.items()}
    x1 = D.Batch(b.x[:, :1], b.y[:1], sl(1))
    model.eval()
    with torch.no_grad():
        fc = FlopCounterMode(display=False)
        with fc:
            _, steps, _ = run_model(model, x1, cfg, device)
        flops = fc.get_total_flops()
        nsteps = int(steps[0])
        # linalg.solve is not counted by FlopCounterMode: add 2/3 m^3 + 2 m^2 per solve analytically
        if cfg["core"].startswith("spiral") and model.core.cell.rotation in ("learned", "fixed"):
            m = 2 * model.core.cell.r if model.core.cell.solver == "woodbury" else model.core.cell.n
            flops += nsteps * (2 / 3 * m ** 3 + 2 * m ** 2)
        lat = {}
        for B in (1, 256):
            xb = D.Batch(b.x[:, :1].expand(-1, B, -1).contiguous(), b.y[:1].expand(B), sl(B))
            for _ in range(2):
                run_model(model, xb, cfg, device)
            if device.type == "cuda":
                torch.cuda.synchronize()
            t0 = time.perf_counter()
            for _ in range(3):
                run_model(model, xb, cfg, device)
            if device.type == "cuda":
                torch.cuda.synchronize()
            lat[f"latency_ms_B{B}"] = (time.perf_counter() - t0) / 3 * 1000
    model.train()
    return dict(flops_per_example=flops, flops_per_step=flops / max(nsteps, 1), steps_per_example=nsteps, **lat)


# ------------------------------------------------------------------ training
def train(cfg):
    out = Path(cfg["out"]); out.mkdir(parents=True, exist_ok=True)
    if cfg.get("final") and cfg["seed"] < 500:
        raise SystemExit("final runs use sealed seeds 500-504 only (doc 88)")
    if not cfg.get("final") and cfg["seed"] >= 500:
        raise SystemExit("seeds >= 500 are sealed for final runs")
    device = torch.device(cfg.get("device", "cuda" if torch.cuda.is_available() else "cpu"))
    torch.manual_seed(cfg["seed"]); np.random.seed(cfg["seed"])
    model = build(cfg).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=cfg.get("wd", 0.0))
    iters, Bsz, task = cfg["iters"], cfg["batch"], cfg["task"]
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg["lr"], total_steps=iters, pct_start=0.1)
    rng = np.random.default_rng(cfg["seed"] * 1000 + 17)
    excl = test_hashes(cfg)
    if task in ("D", "Dp"):
        img, ylab, _ = D.mnist_sequences(str(Path(cfg["out_root"]) / "data"), True, 1234 if task == "Dp" else None)
        img, ylab = img[:55_000].to(device), ylab[:55_000].to(device)
    if device.type == "cuda" and cfg.get("compile", True):
        # every core trains through torch.compile (same treatment for all); eval/costs/interventions run eager
        model._step = torch.compile(model.core.step, dynamic=False)
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    curve, gnorms, nonfinite = [], [], 0
    t_start = time.time()
    run_loss = run_acc = 0.0
    for it in range(1, iters + 1):
        if task == "A": b = D.sample_assoc_train(rng, Bsz)
        elif task == "B": b = D.sample_select_train(rng, Bsz)
        elif task in ("C", "C_adapt"): b = D.sample_pointer_train(rng, Bsz, excl)
        else:
            idx = torch.from_numpy(rng.integers(0, len(ylab), Bsz)).to(device)
            b = D.Batch(img[idx].T.unsqueeze(-1), ylab[idx], {})
        y = b.y.to(device)
        if task == "C_adapt":
            xa = D.pointer_seq_inputs(b, "k") if cfg.get("c_mode") == "seq" else D.pointer_inputs(b, "k")
            o = model(xa.to(device), think_steps=cfg.get("max_steps", 40))
            loss, _ = ponder_loss(o["step_logits"], o["halt"], y, cfg.get("tau", 0.01))
            logits = o["step_logits"][-1]
        else:
            logits, _, _ = run_model(model, b, cfg, device)
            loss = F.cross_entropy(logits, y)
        opt.zero_grad(set_to_none=True)
        if not torch.isfinite(loss):
            nonfinite += 1
            if nonfinite > 20:
                break
            continue
        loss.backward()
        gn = float(torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.get("clip", 1.0)))
        gnorms.append(gn)
        if math.isfinite(gn):
            opt.step()
        else:
            nonfinite += 1
        sched.step()
        run_loss += float(loss); run_acc += float((logits.argmax(-1) == y).float().mean())
        if it % cfg.get("log_every", 100) == 0:
            curve.append(dict(it=it, loss=run_loss / cfg.get("log_every", 100), acc=run_acc / cfg.get("log_every", 100),
                              t=time.time() - t_start))
            run_loss = run_acc = 0.0
        if cfg.get("val_every") and it % cfg["val_every"] == 0:
            curve[-1]["val"] = {k: v["acc"] for k, v in evaluate(model, cfg, device, "val").items()}
    train_time = time.time() - t_start
    if hasattr(model, "_step"):
        del model._step
    peak_mem = torch.cuda.max_memory_allocated() / 2 ** 20 if device.type == "cuda" else None
    rows = []
    metrics = dict(config=cfg, core_params=core_params(model), total_params=sum(p.numel() for p in model.parameters()),
                   train_time_s=train_time, peak_train_mem_mb=peak_mem, nonfinite_steps=nonfinite,
                   failed=nonfinite > 20 or not curve,
                   grad_norm=dict(p50=float(np.percentile(gnorms, 50)) if gnorms else None,
                                  p95=float(np.percentile(gnorms, 95)) if gnorms else None,
                                  max=float(np.max(gnorms)) if gnorms else None))
    metrics["val"] = evaluate(model, cfg, device, "val", rows)
    if cfg.get("final"):
        metrics["test"] = evaluate(model, cfg, device, "test", rows)
    metrics["costs"] = measure_costs(model, cfg, device)
    if cfg["core"].startswith("spiral") and task in ("C", "C_adapt") and cfg.get("interventions", True):
        split = "test" if cfg.get("final") else "val"
        metrics["interventions"] = {}
        for name, iv in [("rho_freeze", {"rho": "freeze"}), ("rho_shuffle", {"rho": "shuffle"}),
                         ("rho_const0", {"rho": 0.0}), ("rho_const_hi", {"rho": 0.9}),
                         ("rotation_off", {"rotation_off": True}), ("gain_const", {"gain": 0.5})]:
            torch.manual_seed(0)
            metrics["interventions"][name] = evaluate(model, cfg, device, split, intervene=iv)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1, default=float))
    (out / "curve.json").write_text(json.dumps(dict(curve=curve, grad_norms=gnorms[:: max(1, len(gnorms) // 500)])))
    with gzip.open(out / "per_example.csv.gz", "wt", newline="") as fh:
        if rows:
            keys = sorted({k for r in rows for k in r})
            w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    torch.save(dict(state_dict=model.state_dict(), config=cfg), out / "ckpt.pt")
    return metrics


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text()) if os.path.exists(a.config) else json.loads(a.config)
    m = train(cfg)
    print(json.dumps(dict(out=cfg["out"], val=m["val"], failed=m["failed"]), default=float))
    sys.exit(0)
