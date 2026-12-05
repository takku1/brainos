"""Run N cycles of a fresh isolated Observatory engine; emit a behaviour fingerprint."""
import sys
import json
import hashlib
import tempfile
import time
from pathlib import Path
root=Path(sys.argv[1]); n=int(sys.argv[2]); out=Path(sys.argv[3])
extra={'activity_profile':sys.argv[4]} if len(sys.argv)>4 else {}  # S3 control/arm
sys.path[:0]=[str(root/'demo'), str(root/'src')]
import observatory_server as OS
w=Path(tempfile.mkdtemp(prefix='bos-par-'))
OS.WORK=w; OS.DB_PATH=w/'live.db'; OS.CKPT_DIR=w/'ck'
e=OS.Engine(nets=1, env_name='cyber', edge_mode='dynamic', **extra); e.running=True
per=[]; t0=time.perf_counter()
for _ in range(n):
    s=e.step_one()
    f=e.forest
    per.append({"cycle":f.cycle,"regime":s["regime"],
        "nets":{x.id:hashlib.sha256(json.dumps(x.snapshot(),sort_keys=True,default=str).encode()).hexdigest()[:16] for x in f.nets},
        "edges":sorted((k,v.state,round(v.w,12)) for k,v in f.edges.items()),
        "probe":{k:(round(v,12) if v==v else None) for k,v in f.probe.items()},
        "status":{x["id"]:x["status"] for x in s["nets"]},
        "metrics":{k:s["metrics"][k] for k in ("avg_mse","best_mse","promoted","rejected","deliveries","spent")},
        "burn":s["resources"]["burn"],"reserves":s["resources"]["reserves"],
        "audit":s["resources"]["audit"].get("balanced")})
el=time.perf_counter()-t0
out.write_text(json.dumps({"elapsed_s":el,"per":per},indent=0,default=str))
print("cycles",n,"elapsed %.1fs"%el,"pop",len(e.forest.nets),"digest",hashlib.sha256(json.dumps(per,sort_keys=True,default=str).encode()).hexdigest()[:16])
e.store.close()
