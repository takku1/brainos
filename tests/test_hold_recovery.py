"""Evidence-based recovery of reservations (ADR 0021, S1).

Each case interrupts a real child process with os._exit, then reopens the
Store through plain Runtime. Recovery decides from durable evidence only
(session and phase on the holding, governed-job attempt records), never
from age or restart:

    current live session             -> preserve
    dead session, phase reserved     -> release in full (work never began)
    dead session, phase started      -> settle remainder as spent
    owned by a running governed job  -> reconcile_job settles, nobody else
    legacy record without evidence   -> settle as spent
"""
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from brainos.app.runtime import Runtime
from brainos.kernel.governance import reconcile_job
from brainos.kernel.recovery import RecoveryLog

PRELUDE = textwrap.dedent("""
    import os, sys
    from brainos.app.runtime import Runtime
    from brainos.kernel.development import spending
    from brainos.kernel.governance import governed_job
    rt = Runtime(sys.argv[1], capacity={"ticks": 10})
    open(sys.argv[1] + ".bid", "w").write(rt.budget_id)
    def die():
        os._exit(9)
""")

SCENARIOS = {
    # Reserved, then the process dies before any work starts.
    "reserved": "rt.budgets.hold(rt.budget_id, rt.principal, {'ticks': 3}); die()",
    # Work started under the kernel contract, process dies mid-execution.
    "started": textwrap.dedent("""
        h = rt.budgets.hold(rt.budget_id, rt.principal, {'ticks': 3})
        with spending(rt.budgets, h, {'ticks': 3}, lambda: None, fail_cost={'ticks': 3}):
            die()
    """),
    # Dies during settlement: part of the charge committed, release not reached.
    "settling": textwrap.dedent("""
        h = rt.budgets.hold(rt.budget_id, rt.principal, {'ticks': 3})
        rt.budgets.start(h)
        rt.budgets.charge(h, {'ticks': 1})
        die()
    """),
    # Dies after the terminal receipt was published.
    "terminal": textwrap.dedent("""
        h = rt.budgets.hold(rt.budget_id, rt.principal, {'ticks': 3})
        with spending(rt.budgets, h, {'ticks': 3}, lambda: None, fail_cost={'ticks': 3}):
            pass
        die()
    """),
    # Dies inside a durable staged job: its attempt record owns the hold.
    "job": textwrap.dedent("""
        governed_job(rt, 'job-1', target='t', operation='op', cap={'ticks': 3},
                     inputs={}, do=die, commit=lambda r: None)
    """),
    # A periodic Scheduler tick whose cell dies mid-run.
    "tick": textwrap.dedent("""
        from brainos.ecology.cell import Cell
        import time
        rt.scheduler.add_cell(Cell('c', 1e-6, step_fn=lambda h, p, msgs: die()))
        time.sleep(0.01)
        rt.scheduler.step(slots=1, cost_per_tick={'ticks': 1})
        raise SystemExit('tick did not run')
    """),
}


def crash(db, scenario):
    done = subprocess.run([sys.executable, "-c", PRELUDE + SCENARIOS[scenario], db],
                          check=False, capture_output=True, text=True)
    if done.returncode != 9:
        raise AssertionError(f"{scenario}: expected crash, got {done.returncode}\n{done.stderr}")
    return Path(db + ".bid").read_text()


class AbandonedHoldTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="hold-recovery-")
        self.addCleanup(tmp.cleanup)
        self.db = str(Path(tmp.name) / "runtime.db")

    def reopen(self, budget):
        rt = Runtime(self.db, resume_budget_id=budget)
        self.addCleanup(rt.close)
        return rt

    def figures(self, rt, budget):
        record = rt.store.get("budget", budget)
        return (record["available"].get("ticks", 0), record["spent"].get("ticks", 0),
                rt.budgets.holding_counts()["live"])

    def settled_events(self, rt):
        import json
        rows = rt.store.db.execute("SELECT body FROM events ORDER BY seq").fetchall()
        return [b for b in (json.loads(r[0]) for r in rows) if b.get("kind") == "settled-abandoned"]

    def test_resume_releases_reservation_whose_work_never_began(self):
        budget = crash(self.db, "reserved")
        rt = self.reopen(budget)
        # Nothing ran, so nothing is owed: the full reservation returns.
        self.assertEqual(self.figures(rt, budget), (10, 0, 0))

    def test_resume_settles_started_work_as_spent(self):
        budget = crash(self.db, "started")
        rt = self.reopen(budget)
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        [event] = self.settled_events(rt)
        self.assertEqual(event["action"], "charged")
        self.assertEqual(event["evidence"], "started")

    def test_interruption_during_settlement_charges_only_the_remainder(self):
        budget = crash(self.db, "settling")
        rt = self.reopen(budget)
        # One tick was already charged; the remaining two settle once.
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))

    def test_terminal_receipt_is_not_settled_again(self):
        budget = crash(self.db, "terminal")
        rt = self.reopen(budget)
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        self.assertEqual(self.settled_events(rt), [])

    def test_orphaned_governed_job_is_settled_once_by_reconcile_job(self):
        budget = crash(self.db, "job")
        rt = self.reopen(budget)
        # Runtime open invokes the attempt's own settler, reconcile_job:
        # cap charged, outcome unknown, effect never re-run.
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        self.assertEqual(rt.store.get("governed-job", "job-1")["status"], "unknown")
        self.assertEqual(self.settled_events(rt), [])
        reconcile_job(rt, "job-1")                     # repeat is a no-op
        rt.close()
        rt = self.reopen(budget)
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        import json
        kinds = [json.loads(b[0])["kind"] for b in rt.store.db.execute("SELECT body FROM events")]
        self.assertEqual(kinds.count("job-unknown"), 1)

    def test_crashed_scheduler_tick_is_paid(self):
        budget = crash(self.db, "tick")
        rt = self.reopen(budget)
        self.assertEqual(self.figures(rt, budget), (9, 1, 0))

    def test_current_session_reservation_is_preserved(self):
        rt = Runtime(self.db, capacity={"ticks": 10})
        self.addCleanup(rt.close)
        hold = rt.budgets.hold(rt.budget_id, rt.principal, {"ticks": 3})
        self.assertEqual(rt.budgets.reconcile_abandoned(), [])
        self.assertEqual(rt.store.get("holding", hold)["state"], "HELD")

    def test_legacy_record_without_evidence_settles_as_spent(self):
        rt = Runtime(self.db, capacity={"ticks": 10})
        hold = rt.budgets.hold(rt.budget_id, rt.principal, {"ticks": 3})
        with rt.store.transaction():
            legacy = rt.store.get("holding", hold)
            for field in ("session", "phase", "attempt"):
                legacy.pop(field, None)
            rt.store.put("holding", hold, legacy)
        budget = rt.budget_id
        rt.close()
        rt = self.reopen(budget)
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        [event] = self.settled_events(rt)
        self.assertEqual(event["evidence"], "legacy")

    def test_repeated_reopening_is_idempotent(self):
        budget = crash(self.db, "started")
        self.reopen(budget).close()
        rt = self.reopen(budget)
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        self.assertEqual(len(self.settled_events(rt)), 1)

    def test_undo_to_cut_and_runtime_open_share_one_settler(self):
        rt = Runtime(self.db, capacity={"ticks": 10})
        log = RecoveryLog(rt.store)
        log.commit_cut("{}", {})
        budget = rt.budget_id
        rt.close()
        # Lost work after the cut: started and abandoned in a child process.
        crash_db = self.db
        child = PRELUDE.replace('rt = Runtime(sys.argv[1], capacity={"ticks": 10})',
                                f'rt = Runtime(sys.argv[1], resume_budget_id="{budget}")')
        done = subprocess.run([sys.executable, "-c", child + SCENARIOS["started"], crash_db],
                              check=False, capture_output=True, text=True)
        self.assertEqual(done.returncode, 9, done.stderr)
        rt = self.reopen(budget)
        # A committed cut makes undo-to-cut the owner: Runtime open leaves it.
        self.assertEqual(self.figures(rt, budget), (7, 0, 1))
        report = RecoveryLog(rt.store).recover(rt.budgets)
        self.assertEqual([s["charged"] for s in report["settled_holdings"]], [{"ticks": 3}])
        self.assertEqual(RecoveryLog(rt.store).recover(rt.budgets)["settled_holdings"], [])
        rt.close()
        rt = self.reopen(budget)                       # and reopening adds nothing
        self.assertEqual(self.figures(rt, budget), (7, 3, 0))
        self.assertEqual(len(self.settled_events(rt)), 1)


if __name__ == "__main__":
    unittest.main()
