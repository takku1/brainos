"""Parallel sweep runner. Each config runs in its own process (the cores are launch-bound, so several
processes share the GPU well). Finished runs (metrics.json present) are skipped, so sweeps resume.

    python -m spiral_bench.sweep --plan results/spiral/<phase>/plan.jsonl --workers 8
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def run_one(cfg: dict, log_dir: Path) -> tuple[str, int]:
    out = Path(cfg["out"])
    if (out / "metrics.json").exists():
        return cfg["out"], 0
    out.mkdir(parents=True, exist_ok=True)
    cfg_path = out / "config.json"
    cfg_path.write_text(json.dumps(cfg))
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(str(Path(p).resolve()) for p in ("src", "demo")))
    with open(out / "log.txt", "w") as log:
        rc = subprocess.call([sys.executable, "-m", "spiral_bench.train", "--config", str(cfg_path)],
                             stdout=log, stderr=subprocess.STDOUT, env=env)
    return cfg["out"], rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    cfgs = [json.loads(l) for l in Path(a.plan).read_text().splitlines() if l.strip()]
    t0 = time.time()
    done = fails = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for out, rc in ex.map(lambda c: run_one(c, Path(a.plan).parent), cfgs):
            done += 1
            fails += rc != 0
            print(f"[{done}/{len(cfgs)} {time.time() - t0:7.0f}s] rc={rc} {out}", flush=True)
    print(f"finished {done} runs, {fails} failed, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
