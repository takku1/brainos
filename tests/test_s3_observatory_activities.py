"""ADR 0021 S3: the Observatory on the Activities contract.

The declared execution profile is durable; 'serial' is the reference
control and 'concurrent' dispatches the same staged jobs through the
Scheduler's bounded waves. Behaviour is identical under both; jobs check
the Forest-owned competence version; a silent profile switch is refused.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "demo"), str(ROOT / "src")]

import observatory_server as O  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402


def fingerprint(e):
    f = e.forest
    return hashlib.sha256(json.dumps(
        [{x.id: x.snapshot() for x in f.nets},
         sorted((k, v.state, round(v.w, 12)) for k, v in f.edges.items()),
         e.treasury.reserves()], sort_keys=True, default=str).encode()).hexdigest()


class S3ProfileTest(unittest.TestCase):
    def engine(self, root, profile):
        with patch.multiple(O, WORK=root, DB_PATH=root / "live.db", CKPT_DIR=root / "ck"):
            e = O.Engine(nets=1, env_name="cyber", edge_mode="dynamic",
                         activity_profile=profile)
        e.running = True
        return e

    def run_profile(self, profile, cycles=120):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        e = self.engine(Path(tmp.name), profile)
        try:
            for _ in range(cycles):
                e.step_one()
            return fingerprint(e), e.framework.activities.concurrent, e.framework.analysis_recent
        finally:
            e.store.close()

    def test_profiles_are_behaviourally_identical(self):
        serial, s_conc, s_recent = self.run_profile("serial")
        concurrent, c_conc, c_recent = self.run_profile("concurrent")
        self.assertFalse(s_conc)
        self.assertTrue(c_conc)
        self.assertEqual(serial, concurrent)
        self.assertTrue(c_recent)
        self.assertTrue(all(r["status"] == "completed" for r in c_recent))
        self.assertEqual([r["result"] for r in s_recent], [r["result"] for r in c_recent])

    def test_unknown_profile_is_refused(self):
        with self.assertRaises(ValueError):
            O.Engine(activity_profile="parallel")

    def test_profile_is_durable_and_switch_is_refused(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            e = self.engine(root, "concurrent")
            for _ in range(5):
                e.step_one()
            act = e.framework.activities
            store, runtime = e.store, e.runtime
            # A serial owner on a store that holds the concurrent profile
            # cannot bypass it (Activities' own durable rule).
            runtime.scheduler.activities = None
            from brainos.cognition.activities import Activities
            with self.assertRaises(Refused):
                Activities(runtime, {"summarize-validation": act.handlers["summarize-validation"]})
            store.close()
            if runtime.store is not store:
                runtime.store.close()

    def test_jobs_check_the_forest_competence_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = self.engine(Path(tmp), "concurrent")
            try:
                for _ in range(3):
                    e.step_one()
                cell = e.runtime.scheduler.cells[e.forest.nets[0].id]
                self.assertEqual(cell.competence_version(),
                                 e.forest.nets[0].competence_version())
            finally:
                e.store.close()


if __name__ == "__main__":
    unittest.main()
