"""Organizational knowledge in Directory and DevelopmentalMemory (doc 141,
Gate 3 preparation): relationship and coalition competence, transfer,
lifecycle qualification, developmental signals, cost counting and H4
calibrated recall. Synthetic outcomes only: these are engineering checks
of the mechanisms, not the integrated qualification (which needs Gate 1
concurrency and Gate 2 acquired competence)."""
import json
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.cognition.devmemory import DevelopmentalMemory  # noqa: E402
from brainos.cognition.directory import (Directory,  # noqa: E402
                                         OrganizationalRecall)


def feed(d, n, fn):
    for _ in range(n):
        fn(d)


class LevelsTest(unittest.TestCase):
    def test_consultation_learned_from_verified_benefit(self):
        d = Directory(explore=0.05, gamma=0.98)
        feed(d, 10, lambda d: d.record("ops", "N7", 0.4))
        feed(d, 10, lambda d: d.record_consultation("ops", "N7", "N4", 0.05))
        feed(d, 10, lambda d: d.record_consultation("ops", "N7", "N5", 0.4))
        self.assertEqual(d.choose_provider("ops", "N7", ["N4", "N5", "N7"]), "N4")
        useful = d.signals()["useful"]
        self.assertEqual([(u["consumer"], u["provider"]) for u in useful],
                         [("N7", "N4")])

    def test_consulting_is_not_proposed_when_alone_is_better(self):
        d = Directory(explore=0.0)
        feed(d, 10, lambda d: d.record("ops", "N7", 0.05))
        feed(d, 10, lambda d: d.record_consultation("ops", "N7", "N4", 0.3))
        self.assertIsNone(d.choose_provider("ops", "N7", ["N4"]))

    def test_coalition_solves_what_neither_member_can(self):
        d = Directory()
        for c in ("N4", "N7"):
            feed(d, 5, lambda d, c=c: d.record("xor", c, 0.5))
        feed(d, 5, lambda d: d.record_coalition("xor", ["N7", "N4"], 0.02))
        comp = d.signals()["complementary"]
        self.assertEqual(comp[0]["cells"], ["N4", "N7"])
        self.assertEqual(d.coalition("xor", ("N7", "N4"))[1] > 0, True)

    def test_internalized_versus_unreliable(self):
        d = Directory(gamma=0.9)
        feed(d, 10, lambda d: d.record("ops", "N7", 0.4))
        for _ in range(10):
            d.record_consultation("ops", "N7", "N4", 0.05)
            d.record_consultation("ops", "N7", "N5", 0.05)
        # N7 learns to do it alone: consulting N4 no longer adds anything
        feed(d, 40, lambda d: d.record("ops", "N7", 0.05))
        s = d.signals()
        self.assertIn(("N7", "N4"), [(x["consumer"], x["provider"])
                                     for x in s["internalized"]])
        # the environment changes: N5's help becomes wrong, N7 alone too
        d2 = Directory(gamma=0.9)
        feed(d2, 10, lambda d: d.record("ops", "N7", 0.4))
        feed(d2, 10, lambda d: d.record_consultation("ops", "N7", "N5", 0.05))
        feed(d2, 40, lambda d: d.record_consultation("ops", "N7", "N5", 0.6))
        s2 = d2.signals()
        self.assertIn(("N7", "N5"), [(x["consumer"], x["provider"])
                                     for x in s2["unreliable"]])
        self.assertEqual(s2["internalized"], [])

    def test_redundant_and_load(self):
        d = Directory()
        for ctx in ("a", "b"):
            for c in ("X", "Y"):
                feed(d, 4, lambda d, ctx=ctx, c=c: d.record(ctx, c, 0.1))
        feed(d, 6, lambda d: d.record_consultation("a", "Z", "X", 0.1))
        s = d.signals()
        self.assertEqual(s["redundant"][0]["cells"], ["X", "Y"])
        self.assertGreater(s["load"]["X"], 0)
        self.assertGreater(s["demand"]["a"], s["demand"]["b"])

    def test_inputs_are_checked(self):
        d = Directory()
        with self.assertRaises(ValueError):
            d.record_consultation("t", "a", "a", 0.1)
        with self.assertRaises(ValueError):
            d.record_coalition("t", ["a", "a"], 0.1)
        with self.assertRaises(ValueError):
            d.record("t", "a", True)


class TransferTest(unittest.TestCase):
    def test_features_transfer_to_unmeasured_context(self):
        d = Directory(explore=0.05, seed=4)
        for _ in range(10):
            d.record("and-1", "good", 0.05, features=["op:and"])
            d.record("and-1", "bad", 0.5, features=["op:and"])
        d.record("and-2", "seen", 0.4, features=["op:and"])
        # default: an unmeasured cell is tried first (unchanged behaviour)
        self.assertIn(d.choose("and-2", ["good", "bad", "seen"]),
                      ("good", "bad"))
        picks = {d.choose("and-2", ["good", "bad", "seen"], transfer=True)
                 for _ in range(10)}
        self.assertEqual(picks, {"good"})
        self.assertEqual(d.estimate("and-2", "good"), (0.5, 0))


class LifecycleTest(unittest.TestCase):
    def test_version_change_qualifies_without_deleting(self):
        d = Directory(stale_weight=0.25)
        d.qualify("N4", "v1")
        feed(d, 8, lambda d: d.record("t", "N4", 0.1))
        feed(d, 8, lambda d: d.record_consultation("t", "N7", "N4", 0.1))
        n_before = d.estimate("t", "N4")[1]
        self.assertEqual(d.qualify("N4", "v1"), 0)          # same version
        self.assertEqual(d.qualify("N4", "v2"), 2)
        m, n = d.estimate("t", "N4")
        self.assertAlmostEqual(n, n_before * 0.25)
        self.assertAlmostEqual(m, 0.1)                       # history kept
        self.assertEqual(d.history[-1]["to"], "v2")

    def test_retired_cells_leave_signals_but_keep_history(self):
        d = Directory()
        feed(d, 5, lambda d: d.record("t", "N7", 0.4))
        feed(d, 5, lambda d: d.record_consultation("t", "N7", "N4", 0.05))
        d.retire("N4")
        self.assertEqual(d.signals()["useful"], [])
        self.assertGreater(d.relationship("t", "N7", "N4")[1], 0)
        d.revive("N4")
        self.assertEqual(len(d.signals()["useful"]), 1)


class CostAndStateTest(unittest.TestCase):
    def test_ops_are_counted_and_drained(self):
        d = Directory()
        d.record("t", "a", 0.1)
        d.record_consultation("t", "b", "a", 0.1)
        n = d.drain_ops()
        self.assertGreater(n, 0)
        self.assertEqual(d.drain_ops(), 0)

    def test_state_round_trips_through_json(self):
        d = Directory(seed=1)
        d.record("t", "a", 0.1, features=["f"])
        d.record_consultation("t", "b", "a", 0.05)
        d.record_coalition("t", ["a", "b"], 0.02)
        d.qualify("a", 1)
        d.retire("c")
        st = json.loads(json.dumps(d.state()))
        e = Directory(seed=1)
        e.restore(st)
        self.assertEqual(e.state(), d.state())
        self.assertEqual(e.signals(min_n=0.5), d.signals(min_n=0.5))


class MemoryTest(unittest.TestCase):
    def test_organization_traces_do_not_disturb_unit_recall(self):
        m = DevelopmentalMemory()
        m.archive_unit("u1", {"w": [0.1]}, ["k"], 1, "pruned")
        t = m.archive_organization(0, {"w": []}, ["k"], 2, ref=0.1)
        self.assertEqual(m.recall(["k"], 3)["unit"], "u1")
        again = m.archive_organization(0, {"w": [[["k", "a"], [1, 0.1]]]},
                                       ["k"], 5, ref=0.2)
        self.assertEqual(again["id"], t["id"])               # replaced in place
        self.assertEqual(len(m.organization_traces()), 1)
        self.assertEqual(m.summary(5)["by_kind"]["organization"], 1)
        self.assertGreater(m.credit_reuse(t["id"], 3.0), 0)
        n = DevelopmentalMemory()
        n.restore_state(json.loads(json.dumps(m.snapshot_state())))
        self.assertEqual(len(n.organization_traces()), 1)


CELLS = ["c%d" % i for i in range(8)]
CTXS = ["q%d" % i for i in range(20)]


def run_regimes(phases, seed=0):
    """H4-shaped world: 20 contexts, 8 cells; a regime maps every context
    to its one good cell (error ~0.05, others ~0.5). A regime change
    remaps all contexts, so relearning is slow and recall can pay."""
    rng = random.Random(seed)
    maps = {}
    for name, _ in phases:
        r = random.Random("regime-" + name)
        maps.setdefault(name, {q: r.choice(CELLS) for q in CTXS})
    d = Directory(explore=0.03, gamma=0.99, seed=seed)
    mem = DevelopmentalMemory()
    rec = OrganizationalRecall(d, mem)
    events, early, cycle = [], [], 0
    for name, n in phases:
        phase_events, errs = [], []
        for _ in range(n):
            cycle += 1
            q = rng.choice(CTXS)
            c = d.choose(q, CELLS)
            err = (0.05 if c == maps[name][q] else 0.5) + rng.uniform(0, 0.03)
            d.record(q, c, err)
            errs.append(err)
            ev = rec.observe(("cell", q, c), err, cycle)
            if ev:
                phase_events.append(ev)
        events.append(phase_events)
        early.append(sum(errs[:500]) / 500)
    return rec, events, early


class RecallTest(unittest.TestCase):
    def test_recurring_regime_is_recalled_after_revalidation(self):
        rec, events, early = run_regimes([("A", 4000), ("B", 4000), ("A", 2000)])
        self.assertIn("new_regime", events[1])               # b is new
        self.assertIn("recalled", events[2])                 # a recurs
        self.assertEqual(rec.regime, 0)
        self.assertGreater(rec.stats["reval_outcomes"], 0)
        # recall makes the recurrence cheaper than meeting B the first time
        self.assertLess(early[2], early[1] - 0.2)

    def test_novel_regime_is_not_falsely_recalled(self):
        rec, events, _ = run_regimes([("A", 4000), ("B", 4000), ("C", 2000)])
        self.assertNotIn("recalled", events[2])
        self.assertIn("new_regime", events[2])
        self.assertEqual(rec.stats["recalls"], 0)

    def test_stable_world_raises_no_alarm(self):
        rec, _, _ = run_regimes([("A", 6000)])
        self.assertEqual(rec.stats["detections"], 0)
        self.assertGreater(rec.stats["snapshots"], 0)


if __name__ == "__main__":
    unittest.main()
