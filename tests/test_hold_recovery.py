"""A reservation abandoned by a crash must not strand the budget (ADR 0021, S1).

Expected to fail until S1 lands one evidence-based kernel reconciler for
Runtime open: today only the Observatory's undo-to-cut path settles such
holds, and holdings carry no session or phase. This case is "reserved in a
dead session, work never began", so the hold is released in full; holds
whose work started are settled as spent (S1's four-case tests).
"""
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from brainos.app.runtime import Runtime

CRASH = textwrap.dedent("""
    import os, sys
    from brainos.app.runtime import Runtime
    rt = Runtime(sys.argv[1], capacity={"ticks": 10})
    open(sys.argv[1] + ".bid", "w").write(rt.budget_id)
    rt.budgets.hold(rt.budget_id, rt.principal, {"ticks": 3})  # as Scheduler._step does
    os._exit(9)                                                 # die before settlement
""")


class AbandonedHoldTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="hold-recovery-")
        self.addCleanup(tmp.cleanup)
        self.db = str(Path(tmp.name) / "runtime.db")
        done = subprocess.run([sys.executable, "-c", CRASH, self.db], check=False)
        self.assertEqual(done.returncode, 9)
        self.budget = Path(self.db + ".bid").read_text()

    @unittest.expectedFailure
    def test_resume_releases_reservation_whose_work_never_began(self):
        rt = Runtime(self.db, resume_budget_id=self.budget)
        try:
            budget = rt.store.get("budget", self.budget)
            self.assertEqual(rt.budgets.holding_counts()["live"], 0)
            # Nothing ran, so nothing is owed: the full reservation returns.
            self.assertEqual(budget["spent"].get("ticks", 0), 0)
            self.assertEqual(budget["available"]["ticks"], 10)
        finally:
            rt.close()


if __name__ == "__main__":
    unittest.main()
