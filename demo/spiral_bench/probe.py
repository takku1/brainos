"""Fixed-hop learnability gate, independent of sealed final evaluation data.

Run: $env:PYTHONPATH='src;demo'; .venv/Scripts/python -m spiral_bench.probe
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from . import data as D
from .models import SeqModel


def split_tables(n):
    if not 3 <= n <= 8:
        raise ValueError("diagnostic enumeration supports 3–8 nodes")
    D.configure_pointer(n)
    tables = D._allowed_cycles(n, frozenset())
    # Separate namespace from the benchmark's validation and final seeds.
    held = np.array([int.from_bytes(hashlib.sha256(b'spiral-one-hop-v1' +
                     f.astype(np.int8).tobytes()).digest()[:8], 'little') % 5 == 0
                     for f in tables])
    if not held.any() or held.all():
        raise ValueError("diagnostic split must have training and validation tables")
    return tables[~held], tables[held]


def inputs(tables, starts, steps, hops=1):
    """Fixed hops followed by hold flags, with the table always visible."""
    if not 1 <= hops <= steps:
        raise ValueError('hops must be between 1 and steps')
    b, n = tables.shape
    x = torch.zeros(steps, b, n*n+n+1)
    adj = np.eye(n, dtype=np.float32)[tables].reshape(b, n*n)
    x[:, :, :n*n] = torch.from_numpy(adj)
    x[:, torch.arange(b), n*n + torch.as_tensor(starts)] = 1
    x[:hops, :, -1] = 1
    cur = np.asarray(starts).copy()
    for _ in range(hops):
        cur = tables[np.arange(b), cur]
    y = torch.from_numpy(cur.copy())
    return x, y


def run(cfg):
    hops = cfg.get('hops', 1)
    if not 1 <= hops <= cfg['steps'] or cfg['iters'] < 1:
        raise ValueError('require positive iterations and 1 <= hops <= steps')
    out = Path(cfg['out'])
    out.mkdir(parents=True, exist_ok=False)
    (out / 'config.json').write_text(json.dumps(cfg, indent=2))
    train, val = split_tables(cfg['nodes'])
    n = cfg['nodes']
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    torch.manual_seed(cfg['seed'])
    rng = np.random.default_rng(cfg['seed'])
    model = SeqModel('gru', n*n+n+1, n, 62).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0)
    curve = []
    t0 = time.perf_counter()
    for it in range(1, cfg['iters']+1):
        fs = train[rng.integers(len(train), size=256)]
        x, y = inputs(fs, rng.integers(n, size=len(fs)), cfg['steps'], hops)
        logits = model(x.to(device))['logits']
        loss = F.cross_entropy(logits, y.to(device))
        if not torch.isfinite(loss):
            raise RuntimeError(f'nonfinite loss at update {it}')
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
        opt.step()
        if it % 100 == 0:
            row = dict(it=it, loss=loss.item())
            curve.append(row)
            print(json.dumps(dict(steps=cfg['steps'], hops=hops, **row)), flush=True)
    model.eval()
    correct = oracle_correct = total = one_hop_correct = start_correct = 0
    # Evaluate every held-out table at every possible start, in bounded batches.
    fs = np.repeat(val, n, axis=0)
    starts = np.tile(np.arange(n), len(val))
    predictions = []
    with torch.no_grad():
        for lo in range(0, len(fs), 256):
            f, s = fs[lo:lo+256], starts[lo:lo+256]
            x, y = inputs(f, s, cfg['steps'], hops)
            pred = model(x.to(device))['logits'].argmax(-1).cpu()
            # Independent oracle decodes the raw adjacency and start channels.
            adj = x[0, :, :n*n].reshape(-1, n, n)
            q = x[0, :, n*n:n*n+n].argmax(-1)
            oracle = q.clone()
            for flag in x[:, :, -1]:
                nxt = adj[torch.arange(len(y)), oracle].argmax(-1)
                oracle = torch.where(flag.bool(), nxt, oracle)
            one_hop = adj[torch.arange(len(y)), q].argmax(-1)
            one_hop_correct += int((one_hop == y).sum())
            start_correct += int((q == y).sum())
            oracle_correct += int((oracle == y).sum())
            correct += int((pred == y).sum())
            total += len(y)
            predictions.extend(zip(pred.tolist(), y.tolist()))
    metrics = dict(config=cfg, device=str(device), train_tables=len(train),
                   validation_tables=len(val), n=total, accuracy=correct/total,
                   chance=1/n, oracle_accuracy=oracle_correct/total,
                   one_hop_accuracy=one_hop_correct/total,
                   start_accuracy=start_correct/total,
                   elapsed_s=time.perf_counter()-t0,
                   gate_pass=correct/total >= 0.9 and oracle_correct == total,
                   gate_threshold=0.9)
    (out / 'metrics.json').write_text(json.dumps(metrics, indent=2))
    (out / 'curve.json').write_text(json.dumps(curve, indent=2))
    (out / 'predictions.json').write_text(json.dumps(predictions))
    torch.save(dict(state_dict=model.state_dict(), config=cfg), out / 'ckpt.pt')
    print(json.dumps(metrics), flush=True)
    return metrics


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', default='results/spiral/one_hop_gate_v1')
    ap.add_argument('--iters', type=int, default=2000)
    ap.add_argument('--nodes', type=int, default=8)
    ap.add_argument('--steps', type=int, nargs='+', default=[1, 32])
    ap.add_argument('--hops', type=int, nargs='+', default=[1])
    args = ap.parse_args()
    if args.iters < 1 or any(s < 1 for s in args.steps):
        ap.error('iterations and steps must be positive')
    if any(not 1 <= h <= s for s in args.steps for h in args.hops):
        ap.error('every hop count must be between 1 and every step count')
    for steps in args.steps:
        for hops in args.hops:
            suffix = f'_hops{hops}' if hops != 1 else ''
            run(dict(nodes=args.nodes, steps=steps, hops=hops, iters=args.iters, seed=4,
                     out=str(Path(args.out) / f'gru_steps{steps}{suffix}')))


if __name__ == '__main__':
    main()
