"""Demand-driven epistemic development: knowledge substrate and
research service contracts (core, domain-free) plus the cyber
fixture's pinned outcomes."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.cognition.epistemic import (KnowledgeBase,  # noqa: E402
                                         ResearchService)
from brainos.kernel.authority import Authority  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402


class Kit:
    def __init__(self, capacity=10 ** 6):
        self.dir = Path(tempfile.mkdtemp(prefix="epi-"))
        self.store = Store(self.dir / "k.db")
        self.budgets = Budgets(self.store)
        self.auth = Authority(self.store)
        self.bid = self.budgets.create("org", {"flops": capacity})
        self.calls = []

    def spent(self):
        return self.store.get("budget", self.bid)["spent"]["flops"]

    def service(self, investigate=None, **kw):
        kb = KnowledgeBase(self.store)

        def default(key, domain):
            self.calls.append(key)
            return {"answer": key}, 300
        return ResearchService(self.store, self.budgets, self.auth, "org",
                               self.bid, kb, investigate or default,
                               cost_cap=500, cost_prior=300, **kw)

    def close(self):
        self.store.close()


class KnowledgeBaseTest(unittest.TestCase):
    def test_dedup_epochs_and_persistence(self):
        k = Kit()
        try:
            kb = KnowledgeBase(k.store)
            kb.consolidate("q", "d", {"v": 1}, "r0", 0)
            kb.consolidate("q", "d", {"v": 1}, "r1", 1)
            self.assertEqual(kb.lookup("q")["corroborations"], 2)
            kb.invalidate_domain("d", "test", 2)
            self.assertIsNone(kb.lookup("q"))
            again = KnowledgeBase(k.store)       # reload from store
            self.assertEqual(again.epoch("d"), 1)
            self.assertIsNone(again.lookup("q"))
            again.consolidate("q", "d", {"v": 2}, "r0", 3)
            self.assertEqual(again.lookup("q")["payload"], {"v": 2})
            self.assertEqual(again.lookup("q")["epoch"], 1)
        finally:
            k.close()


class ResearchServiceTest(unittest.TestCase):
    def test_retrieval_replaces_investigation(self):
        k = Kit()
        try:
            svc = k.service()
            self.assertEqual(svc.request("a", "q", "d", 5000, 0)["status"],
                             "queued")
            out = svc.step(0)
            self.assertEqual(out["delivered"], [("a", "q", {"answer": "q"})])
            self.assertEqual(k.spent(), 300)    # actual, not the cap
            t = svc.request("b", "q", "d", 5000, 1)
            self.assertEqual(t["status"], "answered")
            self.assertEqual(k.calls, ["q"])     # never re-investigated
            self.assertEqual(k.spent(), 305)    # governed retrieval
        finally:
            k.close()

    def test_duplicates_coalesce(self):
        k = Kit()
        try:
            svc = k.service()
            svc.request("a", "q", "d", 5000, 0)
            self.assertEqual(svc.request("b", "q", "d", 5000, 0)["status"],
                             "coalesced")
            out = svc.step(0)
            self.assertEqual(sorted(w for w, _, _ in out["delivered"]),
                             ["a", "b"])
            self.assertEqual(k.calls, ["q"])
        finally:
            k.close()

    def test_voi_declines_low_value_questions(self):
        k = Kit()
        try:
            svc = k.service()
            t = svc.request("a", "q", "d", 100, 0)  # gain < cost
            self.assertEqual(t["status"], "declined")
            self.assertEqual(k.calls, [])
            ungated = k.service(voi_gate=False)
            self.assertEqual(ungated.request("a", "q2", "d", 100, 0)
                             ["status"], "queued")
        finally:
            k.close()

    def test_calibration_learns_and_resets_on_change(self):
        k = Kit()
        try:
            svc = k.service()
            for _ in range(6):
                svc.feedback("d", "q", 1000, 0)   # promised, never paid
            self.assertLess(svc.calibration["d"], 0.2)
            self.assertEqual(svc.request("a", "q", "d", 1000, 0)["status"],
                             "declined")
            svc.kb.consolidate("q", "d", {}, "r0", 0)
            svc.observe_outcome("d", 0.1, 1)       # baseline
            for c in range(2, 5):
                svc.observe_outcome("d", 0.9, c)   # contradicted
            self.assertEqual(svc.invalidations[-1][1], "d")
            self.assertNotIn("d", svc.calibration)
            self.assertEqual(svc.request("a", "q", "d", 1000, 5)["status"],
                             "queued")
        finally:
            k.close()

    def test_failed_investigation_charges_cap(self):
        k = Kit()
        try:
            def boom(key, domain):
                raise RuntimeError("sandbox crashed")
            svc = k.service(investigate=boom)
            svc.request("a", "q", "d", 5000, 0)
            with self.assertRaises(RuntimeError):
                svc.step(0)
            self.assertEqual(k.spent(), 500)
        finally:
            k.close()

    def test_unfunded_research_stops_cleanly(self):
        k = Kit(capacity=100)
        try:
            svc = k.service()
            svc.request("a", "q", "d", 5000, 0)
            out = svc.step(0)
            self.assertEqual(out["served"], 0)
            self.assertIn("q", svc.queue)
        finally:
            k.close()

    def test_backlog_recommends_division_and_last_researcher_stays(self):
        k = Kit()
        try:
            svc = k.service(capacity=1, regulate=False)
            for c in range(3):
                for i in range(3):
                    svc.request("a", "q%d-%d" % (c, i), "d%d" % i, 5000, c)
                svc.step(c)
            self.assertEqual(svc.pressure()["recommendation"], "divide")
            svc.add_researcher("r1", 50, 3)
            self.assertEqual(len(svc.researchers), 2)
            svc.remove_researcher("r1", 10, 4)
            with self.assertRaises(Refused):
                svc.remove_researcher("r0", 10, 5)
        finally:
            k.close()

    def test_intensity_graduates_when_substrate_answers(self):
        k = Kit()
        try:
            svc = k.service()
            svc.request("a", "q", "d", 5000, 0)
            svc.step(0)
            for c in range(1, 15):
                svc.request("a", "q", "d", 5000, c)  # all hits
                svc.step(c)
            self.assertLess(svc.intensity, 0.35)
        finally:
            k.close()


class CorrectionsTest(unittest.TestCase):
    """C0 corrections from the external review (doc 71)."""

    def test_corroboration_needs_same_payload_new_source(self):
        k = Kit()
        try:
            kb = KnowledgeBase(k.store)
            kb.consolidate("q", "d", {"v": 1}, "r0", 0)
            kb.consolidate("q", "d", {"v": 1}, "r0", 1)   # repeat
            self.assertEqual(kb.lookup("q")["corroborations"], 1)
            kb.consolidate("q", "d", {"v": 1}, "r1", 2)   # independent
            self.assertEqual(kb.lookup("q")["corroborations"], 2)
            kb.consolidate("q", "d", {"v": 2}, "r2", 3)   # disagrees
            self.assertIsNone(kb.lookup("q"))              # contested
            kb.consolidate("q", "d", {"v": 2}, "r2", 4)   # re-established
            self.assertEqual(kb.lookup("q")["payload"], {"v": 2})
        finally:
            k.close()

    def test_unverified_results_are_flagged_and_excludable(self):
        k = Kit()
        try:
            svc = k.service(require_verified=True)
            svc.request("a", "q", "d", 5000, 0)
            svc.step(0)
            self.assertFalse(svc.kb._entries["q"]["verified"])
            self.assertNotEqual(svc.request("b", "q", "d", 5000, 1)
                                ["status"], "answered")
            ok = k.service(verify=lambda key, d, p: 0.9)
            ok.request("a", "q2", "d", 5000, 0)
            ok.step(0)
            self.assertTrue(ok.kb._entries["q2"]["verified"])
        finally:
            k.close()

    def test_source_is_the_serving_slot(self):
        k = Kit()
        try:
            svc = k.service(capacity=1, regulate=False,
                            researchers=("r0", "r1"))
            svc.request("a", "q1", "d", 5000, 0)
            svc.request("a", "q2", "d", 5000, 0)
            svc.step(0)
            self.assertEqual(sorted(e["source"] for e in
                                    svc.kb._entries.values()),
                             ["r0", "r1"])
        finally:
            k.close()

    def test_overlapping_benefit_is_sublinear(self):
        k = Kit()
        try:
            svc = k.service(overlap=0.5)
            self.assertEqual(svc.aggregate([100, 100, 100]), 200.0)
            self.assertEqual(k.service(overlap=1.0).aggregate([100, 300]),
                             300.0)
        finally:
            k.close()

    def test_latent_demand_accumulates_across_askers(self):
        k = Kit()
        try:
            svc = k.service(overlap=0.0)   # value needs > 310
            self.assertEqual(svc.request("a", "q", "d", 200, 0)["status"],
                             "declined")
            t = svc.request("b", "q", "d", 200, 1)  # 400 together
            self.assertEqual(t["status"], "queued")
            out = svc.step(1)
            self.assertEqual(sorted(w for w, _, _ in out["delivered"]),
                             ["a", "b"])
        finally:
            k.close()


class ResearchFixtureTest(unittest.TestCase):
    def test_research_pays_and_change_detection_matters(self):
        import research_fixture as FX
        n = FX.run("N", 700)
        e = FX.run("E", 700)
        e0 = FX.run("E0", 700)
        self.assertLess(e["phases"]["stable"], n["phases"]["stable"])
        self.assertGreater(e["hits"], e["completed"])   # retrieval dominates
        self.assertLess(e["phases"]["ransom_post"],
                        0.5 * e0["phases"]["ransom_post"])


if __name__ == "__main__":
    unittest.main()
