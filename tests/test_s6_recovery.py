"""S6 driver interruption regression (ADR 0021): the sweep's failing nodes.

``tools/s6_crash_sweep.py`` kills the pipeline before every journal event;
this samples the call paths that failed before the repair, chosen by event
kind so the points follow the code rather than fixed offsets:

- an open interrupted before any budget existed (fresh start, nothing spent)
- instrument maintenance interrupted (previously blocked every observation)
- a learner stage interrupted at promotion (paid unknown attempt, retried)
- the acquisition close
- the certified estate write (uncertain: never repeated, no duplicate effect)
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("s6_crash_sweep", ROOT / "tools" / "s6_crash_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)


class S6InterruptionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="s6-recovery-")
        root = Path(cls.tmp.name)
        cls.root = root
        reference = str(root / "reference.db")
        cls.ref = sweep.pipeline(reference, effects=True)
        kinds = sweep.events(reference)
        first = {}
        for index, kind in enumerate(kinds, 1):
            first.setdefault(kind, index)
        stage = next(i for i, k in enumerate(kinds, 1)
                     if i > first["activity-created-job"] and k == "job-completed")
        cls.points = {"open": 1, "maintenance": first["instrument-maintain"],
                      "learner-promotion": stage, "close": first["s6-acquisition-closed"],
                      "estate-write": first["s6-estate-applied"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def resume_after_kill(self, name):
        db = str(self.root / (name + ".db"))
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "s6_crash_sweep.py"),
                               "child", db, str(self.points[name]), "effects"],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 9, done.stderr)
        landed = json.loads(Path(db + ".kill").read_text())
        return sweep.pipeline(db, sweep._budget(db), effects=True), landed

    def test_every_sampled_interruption_recovers_the_reference_outcome(self):
        for name in self.points:
            with self.subTest(point=name):
                got, landed = self.resume_after_kill(name)
                self.assertEqual(sweep.check(self.ref, got), [], landed)
                self.assertGreaterEqual(got["spent"], self.ref["spent"])
                if name == "estate-write":
                    # Rolled back inside the write's own transaction: the
                    # outcome stays uncertain and the write is not repeated.
                    self.assertTrue(str(got["applied"]).startswith("uncertain"))
                    self.assertEqual(got["writes"], 0)
                else:
                    self.assertEqual(got["applied"], True)
                    self.assertEqual(got["writes"], 1)


if __name__ == "__main__":
    unittest.main()
