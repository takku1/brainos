"""ADR 0021 S3: measure staged-job dispatch under each declared profile.

Runs N cycles of a fresh isolated Observatory engine per profile and records
the analysis jobs, Scheduler wave sizes and time spent dispatching them.
Usage: python tools/s3_dispatch_measure.py CYCLES OUT.json [NETS]
"""
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'demo'), str(ROOT / 'src')]
import observatory_server as OS  # noqa: E402


def run(profile, cycles, nets):
    w = Path(tempfile.mkdtemp(prefix='bos-s3-'))
    OS.WORK, OS.DB_PATH, OS.CKPT_DIR = w, w / 'live.db', w / 'ck'
    e = OS.Engine(nets=nets, env_name='cyber', edge_mode='dynamic', activity_profile=profile)
    e.running = True
    sch = e.runtime.scheduler
    waves, dispatch_s, statuses = [], [0.0], {}
    step_jobs = sch.step_jobs

    def timed(slots=1):
        t = time.perf_counter()
        out = step_jobs(slots)
        dispatch_s[0] += time.perf_counter() - t
        waves.append(len(out))
        for r in out:
            statuses[r['status']] = statuses.get(r['status'], 0) + 1
        return out
    sch.step_jobs = timed
    t0 = time.perf_counter()
    for _ in range(cycles):
        e.step_one()
    total = time.perf_counter() - t0
    audit = e.runtime.budgets.audit(e.runtime.budget_id)['balanced']
    e.store.close()
    calls = [n for n in waves if n]
    return dict(profile=profile, cycles=cycles, nets=nets, total_s=round(total, 3),
                dispatch_s=round(dispatch_s[0], 4), dispatch_calls=len(waves),
                jobs=sum(waves), max_wave=max(waves, default=0),
                jobs_per_call=round(sum(calls) / len(calls), 3) if calls else 0,
                statuses=statuses, balanced=audit)


if __name__ == '__main__':
    cycles, out = int(sys.argv[1]), Path(sys.argv[2])
    nets = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    rows = [run(p, cycles, nets) for p in ('serial', 'concurrent', 'serial', 'concurrent')]
    out.write_text(json.dumps(rows, indent=1))
    for r in rows:
        print(json.dumps(r))
