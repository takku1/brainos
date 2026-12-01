"""Slice-0 gates: async multi-rate cells, learned edges, sunlight, lifecycle."""
import tempfile
import unittest
from pathlib import Path

from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused
from brainos.ecology.lifecycle import Lifecycle
from brainos.ecology.medium import Medium
from brainos.app.runtime import Runtime
from brainos.ecology.scheduler import Scheduler
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store
from brainos.ecology import valuation as V


def tmpdb(name):
    d = tempfile.mkdtemp()
    return str(Path(d) / name)


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def advance(self, dt):
        self.t += dt


def counter_step(h, p, msgs):
    h["n"] = h.get("n", 0) + 1
    return h, [{"topic": "ticks", "value": h["n"]}]


class AsyncSubstrateTest(unittest.TestCase):
    def test_cells_run_at_native_rates_without_blocking(self):
        clock = FakeClock()
        s = Store(tmpdb("a.db"))
        b = Budgets(s, clock)
        bid = b.create("operator", {"ticks": 100000})
        sch = Scheduler(s, b, bid, "operator", clock)
        fast = Cell("fast", 0.1, counter_step)
        slow = Cell("slow", 1.0, counter_step)
        sch.add_cell(fast)
        sch.add_cell(slow)
        for _ in range(20):
            clock.advance(0.1)
            sch.step(slots=4)
        # fast ran ~20x, slow ~2x: independent clocks, no lockstep
        self.assertGreater(fast.ticks, slow.ticks * 3)
        self.assertGreater(slow.ticks, 0)
        # bounded inbox: flood then confirm drops counted, length capped
        for i in range(200):
            slow.offer({"from": "t", "t": 0, "body": i})
        self.assertLessEqual(slow.inbox_len(), 64)
        self.assertGreater(slow.dropped, 0)
        s.close()

    def test_restart_reproduces_journal(self):
        p = tmpdb("b.db")
        clock = FakeClock()
        rt = Runtime(p, clock=clock)
        rt.scheduler.add_cell(Cell("c", 0.5, counter_step))
        for _ in range(4):
            clock.advance(0.5)
            rt.scheduler.step()
        ticks_before = rt.scheduler.cells["c"].ticks
        rt.close()
        rt2 = Runtime(p, clock=clock)
        # journal survived the restart intact
        rt2.store.verify()
        rt2.close()
        self.assertGreater(ticks_before, 0)


class EdgeLearnTest(unittest.TestCase):
    def test_interface_uses_sender_information(self):
        from brainos.ecology.edges import EdgeAdapter
        e = EdgeAdapter("e", "a", "b")
        f = [0.0] * 20
        z = [float(i) / 20 for i in range(20)]
        t = [2.0 * v for v in z]
        e.train_interface(f, z, t, epochs=500, lr=0.1)
        self.assertLess(e.consult_loss(f, z, t), 0.01)
        # shuffled sender output must not help: the causal gate
        self.assertGreater(e.consult_loss(f, z, t, shuffle=True), 0.5)

    def test_lifecycle_states(self):
        from brainos.ecology.edges import STATES
        self.assertEqual(STATES[0], "proposed")
        self.assertIn("retired", STATES)


class SunlightTest(unittest.TestCase):
    def test_thompson_explores_idle_arm(self):
        import random
        sun = V.ThompsonSunlight(random.Random(7))
        # arm A: 20 wins. arm B: never run (canopy prior only).
        for _ in range(20):
            sun.observe("A", True)
        picks = [sun.allocate(["A", "B"], 1)[0] for _ in range(200)]
        # greedy would pick A 200/200; Thompson must try B sometimes
        self.assertGreater(picks.count("B"), 0)
        self.assertGreater(picks.count("A"), picks.count("B"))

    def test_teaching_priced_net_of_cost(self):
        self.assertAlmostEqual(V.voi_net(0.8, 0.3), 0.5)
        self.assertLess(V.voi_net(0.1, 0.5), 0)


class LifecycleTest(unittest.TestCase):
    def test_dormancy_archives_and_wake_restores(self):
        from brainos.kernel.authority import Authority, Scope
        clock = FakeClock()
        s = Store(tmpdb("c.db"))
        b = Budgets(s, clock)
        bid = b.create("operator", {"ticks": 100000})
        sch = Scheduler(s, b, bid, "operator", clock)
        auth = Authority(s, clock)
        lc = Lifecycle(s, sch, clock, authority=auth,
                       principal="operator")

        def tok(op):
            return auth.issue(Scope("lifecycle", "m", "operator", op))

        c = Cell("m", 0.5, counter_step, state={"n": 41})
        sch.add_cell(c)
        clock.advance(0.5)
        sch.step()
        lc.assess("m", 10.0, 4.0, transfer_cost=1.0)  # net +5
        lc.dorm("m", tok("dorm-cell"))
        self.assertNotIn("m", sch.cells)
        woken = lc.wake("m", lambda arch: Cell(
            arch["id"], 0.5, counter_step,
            state=arch["snapshot"]["state"], params=arch["snapshot"]["params"]),
            tok("wake-cell"))
        self.assertEqual(woken.state["n"], 42)
        # retire requires a currently dormant cell
        lc.dorm("m", tok("dorm-cell"))
        lc.retire("m", tok("retire-cell"))
        rec = s.get("cell", "m")
        self.assertEqual(rec["state"], "retired")
        s.close()

    def test_retire_without_dormancy_refused(self):
        from brainos.kernel.authority import Authority, Scope
        s = Store(tmpdb("d.db"))
        b = Budgets(s)
        bid = b.create("operator", {"ticks": 100})
        sch = Scheduler(s, b, bid, "operator")
        auth = Authority(s)
        lc = Lifecycle(s, sch, authority=auth, principal="operator")
        with self.assertRaises(Refused):
            lc.retire("ghost", auth.issue(
                Scope("lifecycle", "ghost", "operator", "retire-cell")))
        # authority itself is mandatory: no unenforced mode
        with self.assertRaises(Refused):
            Lifecycle(s, sch)
        s.close()


class MediumPlanesTest(unittest.TestCase):
    def test_planes_do_not_mix(self):
        m = Medium()
        m.publish("vision", {"boxes": 3}, 1.0)
        m.set_gain("gait", 0.9)
        self.assertEqual(m.latest("vision"), {"boxes": 3})
        self.assertAlmostEqual(m.gain("gait"), 0.9)
        # semantic read never sees gain; regulatory read never sees topics
        self.assertIsNone(m.latest("gait"))
        self.assertAlmostEqual(m.gain("vision"), 1.0)


if __name__ == "__main__":
    unittest.main()
