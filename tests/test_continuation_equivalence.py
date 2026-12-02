"""Clean-cut continuation equivalence for the Observatory engine (doc 121
package 1, doc 123).

A run checkpointed at cycle N and restored into a fresh engine must
continue exactly like the same run left uninterrupted: same weights,
edges, probe readings, statuses, spend, reserves, runtime clock and
discovery learner. Any owner the checkpoint misses (a cache, a queue, a
clock) shows up here as a divergence on the first continued cycle.
"""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import observatory_server as O  # noqa: E402


def _fingerprint(e, snap):
    f = e.forest
    return {
        "cycle": f.cycle, "regime": snap["regime"],
        "nets": {n.id: hashlib.sha256(json.dumps(
            n.snapshot(), sort_keys=True, default=str).encode()).hexdigest()
            for n in f.nets},
        "edges": sorted((k, v.state, v.version, round(v.w, 12))
                        for k, v in f.edges.items()),
        "queue": list(f._discovery),
        "probe": {k: (round(v, 12) if v == v else None)
                  for k, v in f.probe.items()},
        "status": {n["id"]: n["status"] for n in snap["nets"]},
        "burn": snap["resources"]["burn"],
        "reserves": snap["resources"]["reserves"],
        "clock": e._rt_clock,
        "discovery": (e.discovery["agent"].steps if e.discovery else None),
    }


class ContinuationEquivalenceTest(unittest.TestCase):
    def _engine(self, root, **kw):
        with patch.multiple(O, WORK=root, DB_PATH=root / "live.db",
                            CKPT_DIR=root / "ck"):
            e = O.Engine(**dict(dict(nets=1, env_name="cyber",
                                     edge_mode="dynamic"), **kw))
        e.running = True
        return e

    def _check(self, cut, horizon, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            run, ref_root = tmp / "run", tmp / "ref"
            a = self._engine(run, **kw)
            for _ in range(cut):
                a.advance()
            a._save_checkpoint("cut")
            a.store.close()
            restored_root = tmp / "restored"
            shutil.copytree(run, restored_root)
            r = self._engine(ref_root, **kw)
            try:
                for _ in range(cut):
                    r.advance()
                want = [_fingerprint(r, r.step_one()) for _ in range(horizon)]
            finally:
                r.store.close()
            b = self._engine(restored_root, **kw)
            try:
                b._restore_checkpoint("cut")
                b.running = True
                got = [_fingerprint(b, b.step_one()) for _ in range(horizon)]
            finally:
                b.store.close()
        for i, (x, y) in enumerate(zip(want, got)):
            diff = sorted(k for k in x if x[k] != y[k])
            self.assertEqual(diff, [], "diverged on continued cycle %d" % (i + 1))

    def test_live_configuration(self):
        self._check(37, 12)

    def test_procedural_cyber_with_parallel_training(self):
        self._check(80, 6, cyber_mode="procedural", training_workers=2)

    def test_legacy_development_arm_with_division(self):
        self._check(120, 6, development="legacy", growth=True, divide=True,
                    nets=3)


if __name__ == "__main__":
    unittest.main()
