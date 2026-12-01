"""Intent-0 engineering gates: determinism, persistence, authority,
budget enforcement, exactly-once effects, matched compute, clean held-out.
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

import intent0  # noqa: E402
import intent0_env as env  # noqa: E402
from brainos.contracts import Refused  # noqa: E402


def tmpdir():
    return tempfile.mkdtemp()


class EnvTest(unittest.TestCase):
    def test_streams_deterministic(self):
        a = [next(env.live_stream("surge", 3)) for _ in range(5)]
        b = [next(env.live_stream("surge", 3)) for _ in range(5)]
        self.assertEqual(a, b)

    def test_blocks_deterministic(self):
        self.assertEqual(env.train_block("steady", 5, salt=1),
                         env.train_block("steady", 5, salt=1))

    def test_sealed_seeds_refuse(self):
        for s in env.SEALED_SEEDS:
            with self.assertRaises(ValueError):
                env.train_block("flash-crowd", s)


class IntentRecordTest(unittest.TestCase):
    def test_intent_persists_across_reopen(self):
        from brainos.store import Store
        d = tmpdir()
        arm = intent0.Arm("A", d)
        before = intent0.load_intent(arm.store)
        arm.close()
        reopened = Store(str(Path(d) / "A.db"))
        try:
            after = intent0.load_intent(reopened)
        finally:
            reopened.close()
        self.assertEqual(before, after)


class EnforcementTest(unittest.TestCase):
    def test_revoked_permit_refuses(self):
        arm = intent0.Arm("A", tmpdir())
        from brainos.authority import Scope
        tok = arm.authority.issue(
            Scope("effect", "intent-service", "operator", "allocate"))
        arm.authority.revoke(tok)
        with self.assertRaises(Refused):
            arm.authority.check(tok, "operator", "effect",
                                "intent-service", "allocate")
        arm.close()

    def test_exhausted_budget_blocks_and_effect_reconciles_once(self):
        arm = intent0.Arm("A", tmpdir())
        hold = arm.budgets.hold(arm.budget_id, "operator",
                                {"flops": intent0.ARM_BUDGET})
        arm.budgets.charge(hold, {"flops": intent0.ARM_BUDGET})
        with self.assertRaises(Refused):
            arm.allocate(50.0, "A:exhaust:steady:0")
        self.assertEqual(arm.blocked, 1)
        seen = []
        applied = arm.store.reconcile_effects(
            lambda op, body: seen.append((op, body)))
        self.assertEqual(applied, ["A:exhaust:steady:0"])
        self.assertEqual(arm.store.reconcile_effects(
            lambda op, body: seen.append(op)), [])
        self.assertEqual(len(seen), 1)
        arm.close()


class SliceTest(unittest.TestCase):
    def test_matched_compute_all_arms(self):
        arm_objs = intent0.build_experiment(tmpdir())
        try:
            intent0.run_phase(arm_objs, ("steady",), 7, "train",
                              train=True)
            for name, arm in arm_objs.items():
                self.assertEqual(arm.ticks, env.TICKS_PER_REGIME)
                self.assertLessEqual(arm.budget_spent(),
                                     intent0.ARM_BUDGET)
                rep = arm.summary()
                self.assertGreaterEqual(rep["availability"], 0.0)
                self.assertLessEqual(rep["availability"], 1.0)
        finally:
            intent0.close_all(arm_objs)

    def test_heldout_trains_nothing(self):
        arm_objs = intent0.build_experiment(tmpdir())
        try:
            cycles_before = {n: arm_objs[n].forest.cycle
                             for n in ("D", "E")}
            intent0.run_phase(arm_objs, env.HELDOUT_SCHEDULE,
                              env.SEALED_SEEDS[0], "heldout",
                              train=False)
            for n in ("D", "E"):
                self.assertEqual(arm_objs[n].forest.cycle,
                                 cycles_before[n])
                self.assertEqual(arm_objs[n].ticks,
                                 len(env.HELDOUT_SCHEDULE)
                                 * env.TICKS_PER_REGIME)
        finally:
            intent0.close_all(arm_objs)


if __name__ == "__main__":
    unittest.main()
