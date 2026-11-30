import sys
import tempfile
from pathlib import Path
sys.path.insert(0, "demo")
sys.path.insert(0, "src")
import observatory_server as O
_tmp = Path(tempfile.mkdtemp(prefix="obs-probe-"))
O.WORK = _tmp
O.DB_PATH = _tmp / "live.db"
O.CKPT_DIR = _tmp / "checkpoints"
from observatory_server import Engine

e = Engine(nets=5, capacity=300000)
e.running = True
ok = 0
failed = 0
for i in range(60):
    try:
        e.step_one()
        ok += 1
    except Exception as exc:
        failed += 1
        if failed <= 3:
            print("step raised:", type(exc).__name__, exc)
f = e.forest
counters = sum(n.flops for n in f.nets) + sum(x.flops for x in f.edges.values())
for r in e.store.find("budget"):
    print("budget", r["id"][:6], "cap", r["capacity"],
          "avail", r["available"], "spent", r["spent"])
print("counters total:", counters)
print("displayed pct:", 100 * (e.spent_base + counters) / e.capacity)
print("measure_flops:", f.measure_flops)
rows = e.store.db.execute(
    "SELECT body FROM events WHERE body LIKE '%skipped-budget%'").fetchall()
print("skip events:", len(rows))
print("slot_counts:", f.slot_counts)
print("last_trained:", f.last_trained)
print("n1 rho/probe:", f.rho["n1"], f.probe["n1"])
print("cycles ok:", ok, "failed:", failed, "final cycle:", f.cycle)
e.store.close()
