"""Contextual developmental memory (doc 91) and the core
responsibility router (doc 90), with their integration."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.cognition.devmemory import (DevelopmentalMemory,  # noqa: E402
                                         compress)
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.responsibility import ResponsibilityRouter  # noqa: E402


class MemoryTest(unittest.TestCase):
    def test_compression_and_recall_by_context(self):
        m = DevelopmentalMemory()
        snap = TinyNet("n", 4, 6, 1).snapshot()
        self.assertLess(len(json.dumps(compress(snap))),
                        len(json.dumps(snap)))
        m.archive_unit("a", snap, ["insider"], 10, "pruned",
                       profile={"insider": 0.2})
        m.archive_unit("b", snap, ["ddos"], 10, "pruned")
        t = m.recall(["insider"], 20)
        self.assertEqual(t["unit"], "a")
        self.assertIsNone(m.recall(["phishing"], 20))
        self.assertEqual(m.stats["recall_hits"], 1)

    def test_failure_penalty_is_soft_contextual_and_decays(self):
        m = DevelopmentalMemory(half_life=10, skip_above=0.4)
        m.record_failure("split", ["a", "b"], 0, rel_change=-0.01)
        self.assertGreater(m.penalty("split", ["a", "b"], 0), 0.9)
        self.assertLess(m.penalty("split", ["a", "b"], 30), 0.2)   # decays
        self.assertEqual(m.penalty("split", ["x", "y"], 0), 0.0)   # context
        self.assertEqual(m.penalty("merge", ["a", "b"], 0), 0.0)   # op
        self.assertEqual(m.penalty("split", ["a", "b"], 0, epoch=1), 0.0)

    def test_periodic_retest_and_false_suppression(self):
        m = DevelopmentalMemory(explore_every=3)
        m.record_failure("split", ["a"], 0)
        decisions = [m.should_skip("split", ["a"], 1) for _ in range(6)]
        self.assertEqual(decisions, [True, True, False, True, True, False])
        m.record_success("split", ["a"], 2)        # the retest paid off
        self.assertEqual(m.stats["false_suppressions"], 1)
        self.assertLess(m.penalty("split", ["a"], 2), 0.5)  # reconsolidated

    def test_value_based_eviction_and_capacity(self):
        m = DevelopmentalMemory(capacity=2, prior_value=0.0,
                                retain_cost_per_kb=10.0)
        for i in range(4):
            m.archive_unit("u%d" % i, TinyNet("n", 4, 6, i).snapshot(),
                           ["k%d" % i], 0, "pruned")
        m.credit_reuse("m3", 1e6)                  # one trace earns its keep
        gone = m.evict(50)
        self.assertIn("m3", m.traces)
        self.assertNotIn("m0", m.traces)
        self.assertEqual(len(gone), 3)

    def test_persistence_round_trip(self):
        m = DevelopmentalMemory()
        m.record_failure("route-dedicate", ["insider"], 5)
        m.should_skip("route-dedicate", ["insider"], 6)
        m2 = DevelopmentalMemory()
        m2.restore_state(json.loads(json.dumps(m.snapshot_state())))
        self.assertEqual(m2.penalty("route-dedicate", ["insider"], 6),
                         m.penalty("route-dedicate", ["insider"], 6))


class World:
    def __init__(self, cells, errs):
        self.cells, self.errs = cells, errs

    def live(self):
        return list(self.cells)

    def err(self, key, cell):
        return self.errs.get((key, cell))


class RouterTest(unittest.TestCase):
    def test_init_reassign_adopt_and_trainees(self):
        w = World(["a", "b", "c"], {("x", "a"): 0.3, ("x", "b"): 0.5,
                                    ("y", "a"): 0.4, ("y", "b"): 0.2})
        r = ResponsibilityRouter(rebalance_every=1)
        mv = r.rebalance(w, ["x", "y"], 1)
        # initial owners: best cell per campaign
        self.assertEqual(r.owners["x"][0], "a")
        self.assertEqual(r.owners["y"][0], "b")
        self.assertEqual(r.trainees(w, "x")[0], "a")
        # c owned nothing -> it adopts the campaign with the worst error
        self.assertEqual(mv["op"], "adopt")
        self.assertEqual(mv["regime"], "x")
        self.assertIn("c", r.owners["x"])

    def test_revert_and_memory_blocks_repeat(self):
        mem = DevelopmentalMemory(explore_every=99)
        w = World(["a", "b"], {("x", "a"): 0.5, ("x", "b"): 0.2,
                               ("y", "b"): 0.1})
        r = ResponsibilityRouter(rebalance_every=1, memory=mem,
                                 verify_visits=1)
        r.owners = {"x": ["a"], "y": ["b"]}     # b busy: no adopt
        mv = r.rebalance(w, ["x"], 1)
        self.assertEqual(mv["op"], "reassign")
        w.errs[("x", "b")] = 0.9                    # move made it worse
        r.observe(w, "x", 2, {"b"})
        self.assertEqual(r.owners["x"], ["a"])       # reverted
        w.errs[("x", "b")] = 0.2
        self.assertIsNone(r.rebalance(w, ["x"], 3))  # memory: not again
        self.assertGreater(mem.stats["skips"], 0)


if __name__ == "__main__":
    unittest.main()
