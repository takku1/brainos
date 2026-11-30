import json
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, "demo")
sys.path.insert(0, "src")
import observatory_server as O
_tmp = Path(tempfile.mkdtemp(prefix="obs-long-"))
O.WORK = _tmp
O.DB_PATH = _tmp / "live.db"
O.CKPT_DIR = _tmp / "checkpoints"
from observatory_server import Engine


def find_inf(o, path="root", out=None):
    if out is None:
        out = []
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        out.append((path, o))
    elif isinstance(o, dict):
        for k, v in o.items():
            find_inf(v, f"{path}.{k}", out)
    elif isinstance(o, (list, tuple)):
        for i, v in enumerate(o):
            find_inf(v, f"{path}[{i}]", out)
    return out


e = Engine(nets=7, capacity=8000000)
bad = None
for i in range(300):
    s = e.step_one()
    try:
        json.dumps(s)
    except ValueError as ex:
        bad = (s["cycle"], ex, find_inf(s)[:12])
        break
    if (i + 1) % 50 == 0:
        print(f"cycle {s['cycle']} ok", flush=True)
if bad:
    print("FAILED at cycle", bad[0], bad[1])
    for p, v in bad[2]:
        print("  ", p, "=", v)
else:
    print("300 cycles clean")
e.store.close()
print("LONG-PROBE-DONE")
