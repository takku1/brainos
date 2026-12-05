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
    def test_recall_prefers_competence_without_requested_profile(self):
        m = DevelopmentalMemory()
        m.archive_unit('weak', {'w': [1.0]}, ['a'], 1, 'pruned', profile={'a': 0.8})
        m.archive_unit('strong', {'w': [2.0]}, ['a'], 0, 'pruned', profile={'a': 0.1})
        self.assertEqual(m.recall(['a'], 2)['unit'], 'strong')
        # Explicit profile closeness remains the primary scoring contract.
        self.assertEqual(m.recall(['a'], 2, profile={'a': 0.8})['unit'], 'weak')

    def test_recall_filters_incompatible_candidates_before_ranking(self):
        m = DevelopmentalMemory()
        m.archive_unit('wrong-shape', {'w': [1.0]}, ['a'], 0, 'pruned', profile={'a': 0.1})
        m.archive_unit('usable', {'w': [1.0, 2.0]}, ['a'], 0, 'pruned', profile={'a': 0.2})
        t = m.recall(['a'], 1, compatible=lambda payload: len(payload['w']) == 2)
        self.assertEqual(t['unit'], 'usable')

    def test_avoid_credit_is_conserved_across_matching_failures(self):
        m = DevelopmentalMemory()
        a = m.record_failure('split', ['a', 'b'], 0)
        b = m.record_failure('split', ['a', 'c'], 0)
        m.credit_avoid('split', ['a'], 10)
        self.assertEqual(a['saved'] + b['saved'], 10)
        self.assertEqual(m.stats['avoid_saved'], 10)
        m.credit_avoid('other', ['a'], 10)
        self.assertEqual(m.stats['avoid_saved'], 10)

    def test_invalid_and_missing_savings_do_not_change_credit(self):
        m = DevelopmentalMemory()
        t = m.archive_unit('unit', {'w': [1.0]}, ['a'], 0, 'pruned')
        for saved in (-1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                m.credit_reuse(t['id'], saved)
            with self.assertRaises(ValueError):
                m.credit_avoid('split', ['a'], saved)
        m.credit_reuse('missing', 100)
        self.assertEqual(t['saved'], 0)
        self.assertEqual(m.stats['reuse_saved'], 0)

    def test_recall_ignores_invalid_error_metrics(self):
        m = DevelopmentalMemory()
        for i, error in enumerate((None, float('nan'), float('inf'), -1)):
            m.archive_unit(str(i), {'w': [1.0]}, ['a'], 0, 'pruned',
                           profile={'a': error})
        m.archive_unit('measured', {'w': [1.0]}, ['a'], 0, 'pruned', profile={'a': 0.2})
        self.assertEqual(m.recall(['a'], 1)['unit'], 'measured')


    def test_unlinked_success_is_not_a_false_suppression(self):
        m = DevelopmentalMemory(explore_every=1)
        m.record_failure('split', ['a'], 0)
        m.should_skip('split', ['a'], 1, attempt_id='trial-1')
        m.record_success('split', ['a'], 2)
        self.assertEqual(m.stats['false_suppressions'], 0)

    def test_failure_evidence_is_deduplicated(self):
        m = DevelopmentalMemory()
        t = m.record_failure('split', ['a'], 0, evidence_id='trial-1')
        m.record_failure('split', ['a'], 40, evidence_id='trial-1')
        self.assertEqual(t['cycle'], 0)
        self.assertLess(m.penalty('split', ['a'], 40), 0.6)
        m.record_failure('split', ['a'], 41)
        self.assertEqual(t['cycle'], 0)  # unproven independence cannot refresh
        m.record_failure('split', ['a'], 42, evidence_id='trial-2')
        self.assertEqual(t['cycle'], 42)

    def test_retest_token_is_exact_and_single_use(self):
        m = DevelopmentalMemory(explore_every=1)
        m.record_failure('split', ['a'], 0)
        m.should_skip('split', ['a'], 1, attempt_id='trial-1')
        m.record_success('split', ['b'], 2, attempt_id='trial-1')
        self.assertEqual(m.stats['false_suppressions'], 0)
        m.record_success('split', ['a'], 2, attempt_id='trial-1')
        self.assertEqual(m.stats['false_suppressions'], 1)
        m.record_success('split', ['a'], 3, attempt_id='trial-1')
        self.assertEqual(m.stats['false_suppressions'], 1)

    def test_failed_retest_cannot_later_count_as_success(self):
        m = DevelopmentalMemory(explore_every=1)
        m.record_failure('split', ['a'], 0)
        m.should_skip('split', ['a'], 1, attempt_id='trial-1')
        m.record_failure('split', ['a'], 2, evidence_id='trial-1')
        m.record_success('split', ['a'], 3, attempt_id='trial-1')
        self.assertEqual(m.stats['false_suppressions'], 0)

    def test_pending_retest_survives_json_and_legacy_restore(self):
        m = DevelopmentalMemory(explore_every=1)
        m.record_failure('split', ['a'], 0, evidence_id='original')
        m.should_skip('split', ['a'], 1, attempt_id='trial-1')
        saved = json.loads(json.dumps(m.snapshot_state()))
        restored = DevelopmentalMemory()
        restored.restore_state(saved)
        restored.record_success('split', ['a'], 2, attempt_id='trial-1')
        self.assertEqual(restored.stats['false_suppressions'], 1)
        del saved['retests']
        restored.restore_state(saved)
        self.assertEqual(restored.retests, {})

    def test_operation_epoch_index_preserves_matching_and_order(self):
        m = DevelopmentalMemory()
        a = m.record_failure('split', ['a', 'b'], 0, epoch=1)
        b = m.record_failure('split', ['a', 'c'], 0, epoch=1)
        m.record_failure('merge', ['a', 'b'], 0, epoch=1)
        m.record_failure('split', ['a', 'b'], 0, epoch=2)
        self.assertEqual(m._matching('failure', 'split', ['a'], 1), [a, b])
        restored = DevelopmentalMemory()
        restored.restore_state(json.loads(json.dumps(m.snapshot_state())))
        self.assertEqual([t['id'] for t in restored._matching(
            'failure', 'split', ['a'], 1)], [a['id'], b['id']])
    def test_query_metadata_is_bounded_and_evicted_with_failures(self):
        m = DevelopmentalMemory(capacity=2, match=0)
        m.record_failure('split', ['a'], 0)
        for i in range(20):
            m.should_skip('split', [str(i)], 1, attempt_id=str(i))
        self.assertLessEqual(len(m.queries), 2)
        self.assertLessEqual(len(m.retests), 2)
        m.capacity = 0
        m.evict(1)
        self.assertEqual(m.queries, {})
        self.assertEqual(m.retests, {})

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
        decisions = [m.should_skip("split", ["a"], 1, attempt_id=str(i))
                     for i in range(6)]
        self.assertEqual(decisions, [True, True, False, True, True, False])
        m.record_success("split", ["a"], 2, attempt_id='5')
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
    def test_dedication_cannot_move_a_campaign_awaiting_verification(self):
        w = World(['a', 'b'], {(r, c): 0.3 for r in ('x', 'y', 'z')
                              for c in ('a', 'b')})
        router = ResponsibilityRouter(rebalance_every=1, verify_visits=2)
        router.owners = {'x': ['a'], 'y': ['a'], 'z': ['b']}
        router.visits = {'x': [0.3] * 3, 'z': [0.3] * 3}
        first = router.rebalance(w, ['x', 'y', 'z'], 1)
        self.assertEqual((first['op'], first['regime']), ('dedicate', 'y'))
        # z is also stuck; it must not hand y straight back to a before
        # the first trial has received its two actual campaign visits.
        for cycle in (2, 3):
            router.rebalance(w, ['x', 'y', 'z'], cycle)
            router.reconcile(w, cycle)
            self.assertEqual(router.owners['y'], ['b'])
            self.assertEqual(len(router.pending), 1)
        restored = ResponsibilityRouter()
        restored.restore_state(json.loads(json.dumps(router.snapshot_state())))
        for cycle in (4, 5):
            restored.observe(w, 'y', cycle, {'b'})
        self.assertFalse(restored.pending)
        self.assertEqual(restored.log[-1]['op'], 'confirm')

    def test_retest_confirmation_is_linked_across_checkpoint(self):
        mem = DevelopmentalMemory(explore_every=1)
        mem.record_failure('route-reassign', ['x'], 0)
        w = World(['a', 'b'], {('x', 'a'): 0.5, ('x', 'b'): 0.2,
                               ('y', 'b'): 0.1})
        r = ResponsibilityRouter(rebalance_every=1, memory=mem, verify_visits=1)
        r.owners = {'x': ['a'], 'y': ['b']}
        self.assertEqual(r.rebalance(w, ['x'], 1)['op'], 'reassign')
        restored = ResponsibilityRouter(memory=DevelopmentalMemory())
        restored.restore_state(json.loads(json.dumps(r.snapshot_state())))
        restored.observe(w, 'x', 2, {'b'})
        self.assertEqual(restored.memory.stats['false_suppressions'], 1)
        self.assertEqual(restored.memory.retests, {})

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
