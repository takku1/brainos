# Spiral benchmark application

The reusable recurrent cell lives in `src/spiral/`. This directory owns
datasets, models, training and diagnostics. Use the repository's `.venv`.

## One-hop diagnostic gate

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = 'src;demo'
.venv\Scripts\python -m spiral_bench.probe
```

This runs GRU diagnostics with one computation step, then one hop followed
by 31 hold steps. Each trains for 2,000 updates with seed 4 on eight-node
cycles. A deterministic table-hash split reserves 1,039 tables for validation
and leaves 4,001 for training. Every validation table is evaluated at every
start node. The gate requires at least 90% accuracy and a perfect raw-input
lookup oracle; chance is 12.5%. This is a baseline learnability gate, not
a comparison against Spiral or evidence of depth generalization.

Outputs go to `results/spiral/one_hop_gate_v1/gru_steps{1,32}/`: config,
training curve, metrics, predictions (`[prediction, target]`) and checkpoint.
Existing directories are refused to preserve previous evidence. To repeat:

```powershell
.venv\Scripts\python -m spiral_bench.probe --out results/spiral/one_hop_repeat
```

Options: `--nodes 3..8`, `--iters N`, `--steps 1 32`. Small spaces with an
empty split are rejected. This diagnostic does not read final benchmark
evaluation data or use final seeds 500–504. Run focused checks with:

```powershell
.venv\Scripts\python -m unittest tests.test_spiral_pointer -q
```

Original sweep entry points remain `spiral_bench.train`, `spiral_bench.plans`
and `spiral_bench.sweep`; doc 88 describes their scientific protocol.

## Fixed-hop composition gate

```powershell
$env:PYTHONPATH = 'src;demo'
.venv\Scripts\python -m spiral_bench.probe --out results/spiral/fixed_hop_gate_v1 --steps 32 --hops 2 3 4
```

Each run trains a fresh GRU for exactly one hop count, using the same split,
seed, optimizer, update budget and 32-step presentation as the one-hop
retention diagnostic. The first k steps carry hop flags; the rest carry
hold flags. Labels follow k table lookups, and the oracle independently
decodes and executes the raw inputs. Metrics also report start-only and
one-hop controls. Output directories include `_hops{k}` for k other than 1.
The 90% gate applies separately at each k; failure is reported rather than
used to trigger extra tuning. These short depths do not establish
variable-depth learning or remove the cycle-periodicity limitation.
