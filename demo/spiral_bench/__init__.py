"""Track G benchmark application (doc 88): datasets, baselines, trainer, sweeps, analysis, traces.

The reusable primitive lives in src/spiral (framework); this package is the application that trains and
evaluates it. Run from the repo root with PYTHONPATH=src;demo (os.pathsep-joined), e.g.
    python -m spiral_bench.sweep --plan results/spiral/<phase>/plan.jsonl --workers 6
"""
