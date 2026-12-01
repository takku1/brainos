"""Rev3 contracts: multi-unit governance, finite pool, lineage pooling,
proposals, skills, interoception, performance indexes."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.cognition.epistemic import KnowledgeBase  # noqa: E402
from brainos.cognition.reliability import lineage_pool  # noqa: E402
from brainos.capabilities.skills import SkillRegistry, SkillSpec  # noqa: E402
from brainos.ecology.interoception import (band_error, filter_pressure,  # noqa: E402
                                           reserve_step, shadow_price_step)
from brainos.kernel.authority import Authority  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
from brainos.kernel.governance import governed  # noqa: E402
from brainos.kernel.proposals import (Lifecycle, Proposal,  # noqa: E402
                                      knapsack_reference)
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402


def _harness(flops=10000, ticks=10000):
    store = Store(Path(tempfile.mkdtemp(prefix="rev3-")) / "k.db")
    budgets = Budgets(store)
    auth = Authority(store)
    bid = budgets.create("op", {"flops": flops, "ticks": ticks})
    return store, budgets, auth, bid


class MultiUnitTest(unittest.TestCase):
    def test_dict_cap_charges_per_unit(self):
        store, budgets, auth, bid = _harness()
        try:
            out = governed(store, budgets, auth, "op", bid,
                           kind="effect", target="t", operation="op",
                           cap={"flops": 100, "ticks": 50}, do=lambda: "ok",
                           cost={"flops": 30, "ticks": 10})
            self.assertEqual(out, "ok")
            b = store.get("budget", bid)
            self.assertEqual(b["spent"]["flops"], 30)
            self.assertEqual(b["spent"]["ticks"], 10)
        finally:
            store.close()

    def test_int_cap_still_flops(self):
        store, budgets, auth, bid = _harness()
        try:
            governed(store, budgets, auth, "op", bid,
                     kind="effect", target="t", operation="op",
                     cap=100, do=lambda: "ok", cost=40)
            b = store.get("budget", bid)
            self.assertEqual(b["spent"]["flops"], 40)
        finally:
            store.close()

    def test_zero_cap_unpriced(self):
        store, budgets, auth, bid = _harness()
        try:
            out = governed(store, budgets, auth, "op", bid,
                           kind="effect", target="t", operation="op",
                           cap=0, do=lambda: "free")
            self.assertEqual(out, "free")
        finally:
            store.close()


class FinitePoolTest(unittest.TestCase):
    def test_strict_mode_refuses_auto_mint(self):
        from brainos.ecology.forest import Forest
        store, budgets, auth, bid = _harness()
        try:
            with self.assertRaises(Refused):
                Forest(store, auth, budgets, bid, "op",
                       require_explicit_measure=True)
        finally:
            store.close()

    def test_default_still_provisions_with_warning_event(self):
        from brainos.ecology.forest import Forest
        store, budgets, auth, bid = _harness()
        try:
            f = Forest(store, auth, budgets, bid, "op")
            import json
            events = [json.loads(b)["kind"] for (b,) in store.db.execute(
                "SELECT body FROM events ORDER BY seq")]
            self.assertIn("measure-budget-autoprovisioned", events)
            self.assertIsNotNone(f.measure_bid)
        finally:
            store.close()


class LineageTest(unittest.TestCase):
    def test_same_group_no_double_count(self):
        store = Store(Path(tempfile.mkdtemp(prefix="rev3kb-")) / "k.db")
        try:
            kb = KnowledgeBase(store)
            kb.consolidate("k", "d", "p", source="a", cycle=0,
                           dep_group="g1")
            rec = kb.consolidate("k", "d", "p", source="b", cycle=1,
                                 dep_group="g1")
            self.assertEqual(rec["corroborations"], 1)
            rec2 = kb.consolidate("k", "d", "p", source="c", cycle=2,
                                  dep_group="g2")
            self.assertEqual(rec2["corroborations"], 2)
        finally:
            store.close()

    def test_lineage_pool_one_witness_per_group(self):
        probs = {"a": 0.9, "b": 0.9, "c": 0.1}
        weights = {"a": 1.0, "b": 1.0, "c": 1.0}
        groups = {"a": "g1", "b": "g1", "c": "g2"}
        pooled = lineage_pool(probs, weights, groups)
        # g1 votes 0.9 once, g2 votes 0.1: balanced, near 0.5.
        self.assertGreater(pooled, 0.3)
        self.assertLess(pooled, 0.7)


class ProposalTest(unittest.TestCase):
    def test_lifecycle_terminal(self):
        p = Proposal({"id": "p1", "objective": "o", "candidate": "c",
                      "resources": {"flops": 10}})
        self.assertEqual(p.lifecycle.stage, "proposed")
        p.lifecycle.advance("retained")
        with self.assertRaises(Refused):
            p.lifecycle.advance("verified")

    def test_knapsack_noop_feasible(self):
        chosen, val = knapsack_reference([], 100)
        self.assertEqual((chosen, val), ([], 0.0))

    def test_knapsack_exact(self):
        items = [{"id": "a", "value": 6.0, "cost": 5},
                 {"id": "b", "value": 10.0, "cost": 6},
                 {"id": "c", "value": 5.0, "cost": 4}]
        chosen, val = knapsack_reference(items, 10)
        self.assertEqual(set(chosen), {"b", "c"})
        self.assertAlmostEqual(val, 15.0)


class SkillTest(unittest.TestCase):
    def test_untested_is_not_a_skill(self):
        store = Store(Path(tempfile.mkdtemp(prefix="rev3sk-")) / "k.db")
        try:
            reg = SkillRegistry(store)
            spec = {"name": "s", "version": 1, "initiation": "i",
                    "policy": "p", "termination": "t", "cost": {},
                    "authority": "a", "validation": "v",
                    "rollback": "r"}
            with self.assertRaises(Refused):
                reg.register(spec, tested=False)
            reg.register(spec, tested=True)
            self.assertIsInstance(reg.get("s"), SkillSpec)
        finally:
            store.close()


class InteroceptionTest(unittest.TestCase):
    def test_band_and_pressure_and_reserve(self):
        self.assertEqual(band_error(5, 0, 10), 0.0)
        self.assertEqual(band_error(12, 0, 10), 2.0)
        self.assertAlmostEqual(filter_pressure(0.0, 10.0, 2.0), 5.0)
        self.assertAlmostEqual(shadow_price_step(1.0, 10.0, 5.0, eta=0.1),
                               1.5)
        self.assertAlmostEqual(reserve_step(100.0, 20.0, 30.0, 200.0),
                               90.0)


if __name__ == "__main__":
    unittest.main()
