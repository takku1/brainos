"""Lifecycle regressions: transactional dormancy/wake/retirement.

Each test reproduces a static-code finding from the repository review
before the fix. Authority is configured, so every transition needs an
operation-bound permit.
"""
import unittest

from brainos.authority import Authority, Scope
from brainos.cell import Cell
from brainos.contracts import Refused
from brainos.lifecycle import Lifecycle
from brainos.resources import Budgets
from brainos.scheduler import Scheduler
from brainos.store import Store

from tests.test_adne import FakeClock, counter_step, tmpdb


def rig():
    clock = FakeClock()
    s = Store(tmpdb("l.db"))
    b = Budgets(s, clock)
    bid = b.create("operator", {"ticks": 100000})
    sch = Scheduler(s, b, bid, "operator", clock)
    auth = Authority(s, clock)
    lc = Lifecycle(s, sch, clock, authority=auth, principal="operator")
    return s, sch, auth, lc, clock


def permit(auth, cell_id, op):
    return auth.issue(Scope("lifecycle", cell_id, "operator", op))


def add(lc_holder, cell_id="m"):
    s, sch, auth, lc, clock = lc_holder
    sch.add_cell(Cell(cell_id, 0.5, counter_step, state={"n": 1}))
    return s, sch, auth, lc, clock


class DormTest(unittest.TestCase):
    def test_dorm_archives_then_unschedules(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        # archive complete with checkpoint + incident edges
        arch = s.get("archive", "m")
        self.assertEqual(arch["snapshot"]["state"], {"n": 1})
        self.assertIn("edges", arch)
        self.assertNotIn("m", sch.cells)
        self.assertEqual(s.get("cell", "m")["state"], "dormant")
        # heap purged: no stale entries for the dormant cell
        self.assertFalse(any(h[2] == "m" for h in sch._heap))
        s.close()

    def test_dorm_needs_operation_permit(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        with self.assertRaises(Refused):
            lc.dorm("m", permit(auth, "m", "wake-cell"))
        with self.assertRaises(Refused):
            lc.dorm("m", None)
        self.assertIn("m", sch.cells)  # refused dorm changes nothing
        s.close()

    def test_dorm_detaches_incident_edges(self):
        from types import SimpleNamespace
        r = add(rig())
        s, sch, auth, lc, clock = r
        sch.add_cell(Cell("n", 0.5, counter_step))
        e = SimpleNamespace(source="m", target="n")
        sch.add_edge(e)
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        self.assertNotIn(("m", "n"), sch.edges)
        arch = s.get("archive", "m")
        self.assertIn(["m", "n"], [list(k) for k in arch["edges"]])
        s.close()


class WakeTest(unittest.TestCase):
    def test_wake_is_single_state_change(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        before = len(s.find("permit")) + len(s.find("cell"))
        woken = lc.wake("m", lambda arch: Cell(
            arch["id"], 0.5, counter_step,
            state=arch["snapshot"]["state"],
            params=arch["snapshot"]["params"]), permit(auth, "m",
                                                       "wake-cell"))
        self.assertEqual(woken.state, {"n": 1})
        self.assertEqual(s.get("cell", "m")["state"], "active")
        self.assertIn("m", sch.cells)
        s.close()

    def test_wake_refuses_active_cell(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        with self.assertRaises(Refused):
            lc.wake("m", lambda arch: (_ for _ in ()).throw(
                AssertionError("factory must not run")), permit(
                    auth, "m", "wake-cell"))
        # never-dormed cell has no archive either
        with self.assertRaises(Refused):
            lc.wake("ghost", lambda arch: None,
                    permit(auth, "ghost", "wake-cell"))
        s.close()

    def test_wake_needs_operation_permit(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        with self.assertRaises(Refused):
            lc.wake("m", lambda arch: Cell("m", 0.5, counter_step),
                    permit(auth, "m", "dorm-cell"))
        self.assertNotIn("m", sch.cells)
        s.close()

    def test_wake_restores_incident_edges(self):
        from types import SimpleNamespace
        r = add(rig())
        s, sch, auth, lc, clock = r
        sch.add_cell(Cell("n", 0.5, counter_step))
        sch.add_edge(SimpleNamespace(source="m", target="n"))
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        lc.wake("m", lambda arch: Cell(
            arch["id"], 0.5, counter_step,
            state=arch["snapshot"]["state"],
            params=arch["snapshot"]["params"]), permit(auth, "m",
                                                       "wake-cell"))
        self.assertIn(("m", "n"), sch.edges)
        s.close()


class RetireTest(unittest.TestCase):
    def test_retire_requires_dormant_state(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        lc.wake("m", lambda arch: Cell(
            arch["id"], 0.5, counter_step,
            state=arch["snapshot"]["state"],
            params=arch["snapshot"]["params"]), permit(auth, "m",
                                                       "wake-cell"))
        # archive exists (lineage) but the cell is ACTIVE: refuse
        with self.assertRaises(Refused):
            lc.retire("m", permit(auth, "m", "retire-cell"))
        self.assertEqual(s.get("cell", "m")["state"], "active")
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        lc.retire("m", permit(auth, "m", "retire-cell"))
        self.assertEqual(s.get("cell", "m")["state"], "retired")
        s.close()

    def test_retire_needs_operation_permit(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        with self.assertRaises(Refused):
            lc.retire("m", permit(auth, "m", "dorm-cell"))
        s.close()


class AssessTest(unittest.TestCase):
    def test_assess_records_magnitude_not_just_sign(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.assess("m", 10.0, 4.0, transfer_cost=1.0)
        self.assertAlmostEqual(sch.sunlight.gains.expected("m"), 5.0)
        s.close()


if __name__ == "__main__":
    unittest.main()
