"""Core population membership + candidate contract (generalized
framework, no application concepts): Forest.add_net/remove_net
maintain every registry, and valuation.candidate keeps unknown
distinct from negative."""
import json
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority
from brainos.kernel.contracts import Refused
from brainos.ecology.forest import Forest
from brainos.ecology.nets import TinyNet
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store
from brainos.ecology.valuation import (candidate, candidate_net,
                               candidate_unknown, validate_candidate)


def make_forest(n=2, edge_mode="dynamic"):
    store = Store(str(Path(tempfile.mkdtemp()) / "p.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": 10 ** 9})
    f = Forest(store, auth, bud, bid, "operator", n_nets=n, hidden=4,
               arm="F-E", edge_mode=edge_mode, seed=11)
    return f, store


class PopulationApiTest(unittest.TestCase):
    def test_add_registers_everywhere_and_journals(self):
        f, store = make_forest()
        try:
            child = TinyNet("nx", 4, 4, 99)
            f.add_net(child)
            for reg in (f.by_id, f.rho, f.last_trained, f.probe,
                        f.slot_counts):
                self.assertIn("nx", reg)
            self.assertIn(child, f.nets)
            kinds = [json.loads(b)["kind"] for _, b in store.db.execute(
                "SELECT seq, body FROM events")]
            self.assertIn("cell-added", kinds)
            # Newborn pairs lead the dynamic discovery queue.
            self.assertTrue(any("nx" in eid
                                for eid in f._discovery[:4]))
            with self.assertRaises(Refused):
                f.add_net(TinyNet("nx", 4, 4, 1))
        finally:
            store.close()

    def test_remove_cleans_every_registry_no_ghost(self):
        f, store = make_forest(n=3)
        try:
            f.run_cycle("stationary", 11)
            victim = f.nets[1].id
            f._discovery.append("e%s->%s" % (victim, f.nets[0].id))
            removed = f.remove_net(victim)
            self.assertEqual(removed.id, victim)
            self.assertNotIn(victim, f.by_id)
            for reg in (f.rho, f.last_trained, f.probe, f.slot_counts):
                self.assertNotIn(victim, reg)
            for per in f.regime_probe.values():
                self.assertNotIn(victim, per)
            self.assertFalse(any(victim in eid
                                 for eid in f._discovery))
            self.assertFalse(any(
                e.source == victim or e.target == victim
                for e in f.edges.values()))
            kinds = [json.loads(b)["kind"] for _, b in store.db.execute(
                "SELECT seq, body FROM events")]
            self.assertIn("cell-removed", kinds)
            # The ghost failure mode: routing + cycles keep working.
            for c in range(3):
                f.run_cycle("stationary", 12 + c)
            self.assertTrue(f.deploy_routed(
                f.seasons.train_block("stationary", 13)[1]) >= 0)
            with self.assertRaises(Refused):
                f.remove_net("nope")
        finally:
            store.close()

    def test_last_net_cannot_be_removed(self):
        f, store = make_forest(n=1)
        try:
            with self.assertRaises(Refused):
                f.remove_net(f.nets[0].id)
        finally:
            store.close()

    def test_persistence_fixture_retain_survive_restore(self):
        # Doc 53 (e): a retained net survives a rebuild with weights.
        f, store = make_forest()
        child = TinyNet("keep", 4, 4, 7)
        f.add_net(child)
        snap = child.snapshot()
        store.close()
        f2, store2 = make_forest()
        try:
            back = TinyNet("keep", 4, 4, 12345)
            f2.add_net(back)
            back.restore(snap)
            self.assertEqual(back.snapshot()["w1"], snap["w1"])
            self.assertIn("keep", f2.by_id)
        finally:
            store2.close()


class CandidateContractTest(unittest.TestCase):
    def test_unknown_is_not_negative_and_needs_uncertainty(self):
        rec = candidate("create-capability", "purpose-x",
                        "deficiency-y", "hypothesis-z")
        self.assertTrue(candidate_unknown(rec))
        self.assertIsNone(candidate_net(rec))
        est = candidate("acquire-information", "purpose-x",
                        "deficiency-y", "hypothesis-z",
                        benefit=10.0, uncertainty=3.0, cost_now=2.0,
                        estimator="voi-v1")
        self.assertFalse(candidate_unknown(est))
        self.assertEqual(candidate_net(est), 8.0)
        with self.assertRaises(ValueError):
            candidate("expand", "p", "d", "h", benefit=5.0)  # no unc.
        with self.assertRaises(ValueError):
            validate_candidate({"operation": "x"})


if __name__ == "__main__":
    unittest.main()
