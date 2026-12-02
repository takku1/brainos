"""Lifecycle regressions: transactional dormancy/wake/retirement.

Each test reproduces a static-code finding from the repository review
before the fix. Authority is configured, so every transition needs an
operation-bound permit.
"""
import unittest

from brainos.kernel.authority import Authority, Scope
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused
from brainos.ecology.lifecycle import Lifecycle
from brainos.kernel.resources import Budgets
from brainos.ecology.scheduler import Scheduler
from brainos.kernel.store import Store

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
        r = add(rig())
        s, sch, auth, lc, clock = r
        sch.add_cell(Cell("n", 0.5, counter_step))

        class FakeEdge:
            def __init__(self):
                self.source, self.target = "m", "n"
                self.w = 0.5

            def snapshot(self):
                return {"w": self.w}

        sch.add_edge(FakeEdge())
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        self.assertNotIn(("m", "n"), sch.edges)
        arch = s.get("archive", "m")
        keys = [e["key"] for e in arch["edges"]]
        self.assertIn(["m", "n"], keys)
        # full adapter state persisted, not just the key
        snap = [e["snapshot"] for e in arch["edges"]
                if e["key"] == ["m", "n"]][0]
        self.assertEqual(snap, {"w": 0.5})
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


class StrictnessTest(unittest.TestCase):
    def _dorm_wake(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        lc.wake("m", lambda arch: Cell(
            arch["id"], 0.5, counter_step,
            state=arch["snapshot"]["state"],
            params=arch["snapshot"]["params"]), permit(auth, "m",
                                                       "wake-cell"))
        return r

    def test_wake_rejects_active(self):
        r = self._dorm_wake()
        s, sch, auth, lc, clock = r
        with self.assertRaises(Refused):
            lc.wake("m", lambda arch: Cell("m", 0.5, counter_step),
                    permit(auth, "m", "wake-cell"))
        s.close()

    def test_wake_rejects_retired(self):
        r = self._dorm_wake()
        s, sch, auth, lc, clock = r
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        lc.retire("m", permit(auth, "m", "retire-cell"))
        with self.assertRaises(Refused):
            lc.wake("m", lambda arch: Cell("m", 0.5, counter_step),
                    permit(auth, "m", "wake-cell"))
        s.close()

    def test_authority_mandatory(self):
        s = Store(tmpdb("l.db"))
        sch = Scheduler(s, Budgets(s), "x", "operator")
        with self.assertRaises(Refused):
            Lifecycle(s, sch)
        s.close()

    def test_restart_restores_edges(self):
        from brainos.ecology.edges import EdgeAdapter
        import tempfile
        from pathlib import Path
        path = str(Path(tempfile.mkdtemp()) / "r.db")
        s = Store(path)
        sch = Scheduler(s, Budgets(s), "x", "operator")
        auth = Authority(s)
        lc = Lifecycle(s, sch, authority=auth, principal="operator")
        sch.add_cell(Cell("m", 0.5, counter_step, state={"n": 1}))
        sch.add_cell(Cell("n", 0.5, counter_step))
        e = EdgeAdapter("m->n", "m", "n", seed=3)
        e.w = 0.75
        e.evidence = {"true": 0.1, "shuffled": 0.2, "baseline": 0.3}
        sch.add_edge(e)
        lc.dorm("m", permit(auth, "m", "dorm-cell"))
        s.close()
        # ---- simulated process restart: fresh objects, same store ----
        s2 = Store(path)
        sch2 = Scheduler(s2, Budgets(s2), "x", "operator")
        auth2 = Authority(s2)
        lc2 = Lifecycle(s2, sch2, authority=auth2, principal="operator")

        def build_cell(arch):
            return Cell(arch["id"], 0.5, counter_step,
                        state=arch["snapshot"]["state"],
                        params=arch["snapshot"]["params"])

        def build_edge(key, snap):
            edge = EdgeAdapter("%s->%s" % (key[0], key[1]),
                               key[0], key[1])
            edge.restore(snap)
            return edge

        # Restore the peer before its relationship: the lifecycle contract
        # deliberately leaves edges to unavailable endpoints archived.
        sch2.add_cell(Cell("n", 0.5, counter_step))
        woken = lc2.wake("m", build_cell,
                         auth2.issue(Scope("lifecycle", "m", "operator",
                                           "wake-cell")),
                         edge_factory=build_edge)
        self.assertEqual(woken.state, {"n": 1})
        self.assertIn(("m", "n"), sch2.edges)
        self.assertAlmostEqual(sch2.edges[("m", "n")].w, 0.75)
        s2.close()


class AssessTest(unittest.TestCase):
    def test_assess_records_magnitude_not_just_sign(self):
        r = add(rig())
        s, sch, auth, lc, clock = r
        lc.assess("m", 10.0, 4.0, transfer_cost=1.0)
        self.assertAlmostEqual(sch.sunlight.gains.expected("m"), 5.0)
        s.close()


if __name__ == "__main__":
    unittest.main()
