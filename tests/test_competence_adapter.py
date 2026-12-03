"""Staged discovery-to-competence adapter (doc 126): stages, governance, keys."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))

from brainos.app.continuation import LogicalClock
from brainos.app.runtime import Runtime
from brainos.cognition.concepts import ConceptRefiner
from brainos.ecology.competence_adapter import CompetenceAdapter
from brainos.ecology.forest import Forest
from brainos.kernel.contracts import Refused

import discovery_competence as dc


def _block(seed, n=40):
    import random
    rng = random.Random(seed)
    data = [([rng.uniform(-1, 1) for _ in range(4)], 0.0) for _ in range(n)]
    data = [(x, x[0] - 0.5 * x[2]) for x, _ in data]
    return data[:28], data[28:]


class _Harness:
    def __init__(self, flops=10 ** 9, n_nets=3):
        self.dir = tempfile.mkdtemp(prefix="bos-cad-")
        self.rt = Runtime(Path(self.dir) / "s.db", clock=LogicalClock(),
                          capacity={"flops": 10 ** 9})
        self.bid = self.rt.budgets.create(self.rt.principal, {"flops": flops})
        measure = self.rt.budgets.create(self.rt.principal, {"flops": 10 ** 9})
        self.forest = Forest(self.rt.store, self.rt.authority, self.rt.budgets,
                             self.bid, self.rt.principal, seed=5, n_nets=n_nets,
                             hidden=3, edge_mode="none", clock=self.rt.clock,
                             measure_bid=measure)

    def spent(self, bid=None):
        rec = self.rt.store.get("budget", bid or self.bid)
        return rec["spent"].get("flops", 0)

    def events(self, kind):
        rows = self.rt.store.db.execute(
            "SELECT COUNT(*) FROM events WHERE json_extract(body, '$.kind')=?",
            (kind,)).fetchone()
        return rows[0]

    def close(self):
        self.rt.close()
        shutil.rmtree(self.dir, ignore_errors=True)


def _sig(sensor, site=0):
    return {"sensor": sensor, "site": site}


def _seed_evidence(adapter, contexts=48):
    """Remembered evidence: sensors 0/1 served by n0, sensors 2/3 by n1."""
    names = [n.id for n in adapter.forest.nets]
    for i in range(contexts):
        sensor, site = i % 4, (i // 4) % 3
        good = names[0] if sensor < 2 else names[1]
        losses = {nid: (0.05 if nid == good else 0.6) for nid in names}
        adapter.entries.append({"sig": _sig(sensor, site), "losses": losses})
        for nid in names[i % len(names):] + names[:i % len(names)]:
            for scope, value in (("sensor", sensor), ("site", site)):
                adapter.refiner.record(scope, value, nid, -losses[nid]) \
                    if adapter.refiner is not None else None
    if adapter.refiner is not None:
        adapter.refiner.refine()


class StageTest(unittest.TestCase):
    def setUp(self):
        self.h = _Harness()

    def tearDown(self):
        self.h.close()

    def test_validation(self):
        f = self.h.forest
        for kwargs in ({"stage": "on"}, {"keying": "x"}, {"refine_every": 0},
                       {"memory": 0}, {"route_cost": 0},
                       {"keying": "raw", "refiner": ConceptRefiner()}):
            with self.assertRaises(ValueError):
                CompetenceAdapter(f, **kwargs)
        a = CompetenceAdapter(f, stage="observe")
        with self.assertRaises(ValueError):
            a.key_of({})
        with self.assertRaises(ValueError):
            a.observe({"sensor": 1}, [])
        with self.assertRaises(ValueError):
            a.deploy_choice({"sensor": 1}, fallback="nearest")

    def test_off_stage_is_native_and_silent(self):
        train, probe = _block(1)
        a = CompetenceAdapter(self.h.forest)
        before = (self.h.spent(), self.h.events("competence-adapter"))
        self.assertEqual(a.observe(_sig(0), probe), [])
        self.assertIsNone(a.trainees(_sig(0)))
        self.assertEqual(a.deploy_choice(_sig(0)), self.h.forest.deploy_choice())
        self.assertEqual(a.cycle_bound(_sig(0), len(probe)), 0)
        self.assertEqual((self.h.spent(), self.h.events("competence-adapter")), before)
        self.assertEqual((a.entries, a.observed, a.charged), ([], 0, {}))

    def test_off_stage_leaves_forest_training_identical(self):
        twin = _Harness()
        try:
            a = CompetenceAdapter(self.h.forest)
            for i in range(4):
                train, probe = _block(i)
                a.observe(_sig(i % 2), probe)
                self.h.forest.run_custom_cycle(
                    train, probe, regime="r%d" % i, trainees=a.trainees(_sig(i % 2)))
                twin.forest.run_custom_cycle(train, probe, regime="r%d" % i)
            self.assertEqual([n.snapshot() for n in self.h.forest.nets],
                             [n.snapshot() for n in twin.forest.nets])
            self.assertEqual(self.h.spent(), twin.spent())
        finally:
            twin.close()

    def test_observe_is_governed_and_charged_exactly(self):
        a = CompetenceAdapter(self.h.forest, stage="observe")
        _, probe = _block(2)
        cost = a.measure_cost(len(probe))
        self.assertEqual(cost, len(probe) * sum(n.n_params() for n in self.h.forest.nets)
                         + len(self.h.forest.nets))
        before = self.h.spent()
        a.observe(_sig(3), probe)
        self.assertEqual(self.h.spent() - before, cost)
        self.assertEqual(a.charged, {"measure": cost})
        self.assertEqual(self.h.events("competence-adapter"), 1)
        self.assertEqual(set(a.entries[0]["losses"]), {n.id for n in self.h.forest.nets})
        # observe stage does not change training or deployment
        self.assertIsNone(a.trainees(_sig(3)))
        self.assertEqual(a.deploy_choice(_sig(3)), self.h.forest.deploy_choice())
        self.assertTrue(self.h.rt.budgets.audit(self.h.bid)["balanced"])

    def test_refused_budget_leaves_adapter_unchanged(self):
        poor = _Harness(flops=5)
        try:
            a = CompetenceAdapter(poor.forest, stage="curriculum")
            _, probe = _block(3)
            with self.assertRaises(Refused):
                a.observe(_sig(1), probe)
            self.assertEqual((a.entries, a.observed, a.charged), ([], 0, {}))
            self.assertEqual(a.refiner.samples, {})
            with self.assertRaises(Refused):
                a.trainees(_sig(1))
            self.assertEqual(a.owners, {})
            self.assertEqual(poor.spent(), 0)
        finally:
            poor.close()

    def test_rotation_puts_every_value_cell_pair_on_both_split_sides(self):
        a = CompetenceAdapter(self.h.forest, stage="observe", refine_every=1000)
        _, probe = _block(4)
        for i in range(12):
            a.observe(_sig(i % 2), probe)
        rows = a.refiner.samples["sensor"]
        train = {(k, act) for k, act, _ in rows[0::2]}
        test = {(k, act) for k, act, _ in rows[1::2]}
        self.assertEqual(train, test)
        self.assertEqual(len(train), 2 * len(self.h.forest.nets))

    def test_refinement_is_governed_with_declared_cost(self):
        a = CompetenceAdapter(self.h.forest, stage="observe", refine_every=2)
        _, probe = _block(5)
        a.observe(_sig(0), probe)
        bound = a.cycle_bound(_sig(1), len(probe))
        before = self.h.spent()
        a.observe(_sig(1), probe)
        self.assertIn("refine", a.charged)
        self.assertLessEqual(self.h.spent() - before, bound)
        self.assertEqual(self.h.events("competence-adapter"), 3)


class KeyTest(unittest.TestCase):
    def setUp(self):
        self.h = _Harness()

    def tearDown(self):
        self.h.close()

    def test_concept_key_generalizes_to_unseen_combination(self):
        a = CompetenceAdapter(self.h.forest, stage="route",
                              refiner=ConceptRefiner(complexity_cost=0.01))
        _seed_evidence(a)
        self.assertEqual(a.informative_scopes(), ["sensor"])
        n0, n1 = self.h.forest.nets[0].id, self.h.forest.nets[1].id
        # (sensor 1, site 7) never occurred: site 7 is a new value entirely.
        self.assertEqual(a.key_of(_sig(1, 7)), a.key_of(_sig(0, 0)))
        self.assertNotEqual(a.key_of(_sig(1, 7)), a.key_of(_sig(2, 0)))
        self.assertEqual(a.deploy_choice(_sig(1, 7)), n0)
        self.assertEqual(a.deploy_choice(_sig(3, 7)), n1)
        self.assertEqual(a.charged["deploy"], 2 * a.route_cost)

    def test_raw_key_falls_back_globally_and_factored_uses_attribute_evidence(self):
        a = CompetenceAdapter(self.h.forest, stage="route", keying="raw")
        _seed_evidence(a)
        n0, n1 = self.h.forest.nets[0].id, self.h.forest.nets[1].id
        self.assertEqual(a.deploy_choice(_sig(2, 0)), n1)          # seen key
        self.assertEqual(a.deploy_choice(_sig(2, 7)),              # unseen key
                         self.h.forest.deploy_choice())
        self.assertEqual(a.deploy_choice(_sig(2, 7), fallback="factored"), n1)
        self.assertEqual(a.deploy_choice(_sig(0, 1), fallback="factored"), n0)
        self.assertEqual(a.deploy_choice({"other": 1}, fallback="factored"),
                         self.h.forest.deploy_choice())

    def test_curriculum_assigns_distinct_owners_and_routes_training(self):
        a = CompetenceAdapter(self.h.forest, stage="curriculum",
                              refiner=ConceptRefiner(complexity_cost=0.01))
        _seed_evidence(a)
        n0, n1 = self.h.forest.nets[0].id, self.h.forest.nets[1].id
        self.assertEqual(a.trainees(_sig(0)), [n0])
        self.assertEqual(a.trainees(_sig(3, 5)), [n1])
        self.assertEqual(a.trainees(_sig(1)), [n0])               # same key
        self.assertEqual(len(set(a.owners.values())), 2)
        train, probe = _block(6)
        slots = dict(self.h.forest.slot_counts)
        self.h.forest.run_custom_cycle(train, probe, trainees=a.trainees(_sig(2)))
        self.assertEqual(self.h.forest.slot_counts[n1], slots[n1] + 1)
        self.assertEqual(self.h.forest.slot_counts[n0], slots[n0])

    def test_snapshot_round_trip(self):
        a = CompetenceAdapter(self.h.forest, stage="curriculum",
                              refiner=ConceptRefiner(complexity_cost=0.01))
        _seed_evidence(a)
        a.trainees(_sig(0))
        b = CompetenceAdapter.restore(self.h.forest, a.snapshot())
        self.assertEqual(b.snapshot(), a.snapshot())
        self.assertEqual(b.key_of(_sig(1, 9)), a.key_of(_sig(1, 9)))
        self.assertEqual(b.trainees(_sig(3)), a.trainees(_sig(3)))
        with self.assertRaises(ValueError):
            CompetenceAdapter.restore(self.h.forest, {"version": 99})

    def test_opt_in_fallback_uses_prior_repeated_joint_evidence(self):
        a = CompetenceAdapter(self.h.forest, stage="curriculum", raw_fallback=True,
                              refine_every=1000)
        ids = [n.id for n in self.h.forest.nets]
        # Both individual attributes are marginally uninformative; the joint
        # signature predicts different cell loss profiles (XOR).
        for _ in range(8):
            for x in range(2):
                for y in range(2):
                    good = ids[x ^ y]
                    a.entries.append({"sig": {"x": x, "y": y},
                                      "losses": {n: .05 if n == good else .8 for n in ids}})
        evidence = a._qualify_fallback()
        self.assertTrue(evidence["active"])
        self.assertAlmostEqual(evidence["raw_error"], 0)
        a.fallback_evidence = evidence
        self.assertTrue(a.key_of({"x": 0, "y": 0}).startswith("raw:"))
        self.assertNotEqual(a.trainees({"x": 0, "y": 0}),
                            a.trainees({"x": 1, "y": 0}))
        restored = CompetenceAdapter.restore(self.h.forest, a.snapshot())
        self.assertEqual(restored.snapshot(), a.snapshot())

    def test_fallback_is_not_enabled_by_novelty_or_homogeneous_evidence(self):
        a = CompetenceAdapter(self.h.forest, stage="route", raw_fallback=True)
        ids = [n.id for n in self.h.forest.nets]
        for i in range(20):
            a.entries.append({"sig": {"x": i}, "losses": {n: .1 for n in ids}})
        self.assertFalse(a._qualify_fallback()["active"])
        for _ in range(3):
            a.entries.extend(a.entries[:20])
        self.assertFalse(a._qualify_fallback()["active"])

    def test_validation_charge_is_bounded(self):
        a = CompetenceAdapter(self.h.forest, stage="observe", raw_fallback=True,
                              refine_every=2)
        _, probe = _block(5)
        a.observe(_sig(0), probe)
        bound = a.cycle_bound(_sig(0), len(probe))
        before = self.h.spent()
        a.observe(_sig(0), probe)
        self.assertIn("validate-fallback", a.charged)
        self.assertLessEqual(self.h.spent() - before, bound)
        self.assertTrue(self.h.rt.budgets.audit(self.h.bid)["balanced"])

    def test_refused_validation_leaves_fallback_evidence_unchanged(self):
        a = CompetenceAdapter(self.h.forest, stage="observe", raw_fallback=True)
        before = a.snapshot()
        available = self.h.rt.store.get("budget", self.h.bid)["available"]["flops"]
        with self.assertRaises(Refused):
            a._governed("validate-fallback", available + 1,
                        a._qualify_fallback, {"contexts": 0})
        self.assertEqual(a.snapshot(), before)
        self.assertEqual(self.h.spent(), 0)


TINY = dict(dc.CONFIG, warmup_cycles=2, continuation_flops=400_000,
            eval_per_unseen_key=1, eval_seen_contexts=4, eval_samples=20,
            n_samples=60)


class ExperimentTest(unittest.TestCase):
    def test_world_split_is_disjoint_and_covering(self):
        for kind in dc.KINDS:
            w = dc.SignatureCyber(dc.ENGINEERING_SEEDS[0], kind)
            seen = {tuple(sorted(s.items())) for s in w.train_signatures}
            unseen = {tuple(sorted(s.items())) for s in w.unseen_signatures}
            self.assertFalse(seen & unseen)
            for part in (w.train_signatures, w.unseen_signatures):
                for name, n in dc.ATTRIBUTES:
                    self.assertEqual({s[name] for s in part}, set(range(n)))
            for ctx in w.eval_contexts("unseen"):
                self.assertIn(tuple(sorted(ctx["sig"].items())), unseen)
            self.assertEqual(w.train_context(3), w.train_context(3))

    def test_structured_family_is_a_function_of_sensor_only(self):
        w = dc.SignatureCyber(dc.ENGINEERING_SEEDS[0], "structured")
        for s in range(6):
            fams = {w.family({"sensor": s, "site": t, "vendor": v}, "x", i)
                    for t in range(4) for v in range(3) for i in range(2)}
            self.assertEqual(len(fams), 1)

    def test_conjunctive_marginals_carry_every_family(self):
        w = dc.SignatureCyber(dc.ENGINEERING_SEEDS[0], "conjunctive")
        for s in range(6):
            self.assertEqual({w.family({"sensor": s, "site": 0, "vendor": v}, "x", 0)
                              for v in range(3)}, set(dc.FAMILY_IDS))

    def test_tiny_run_matches_budgets_and_shares_warm_start(self):
        run = dc.run_world(dc.ENGINEERING_SEEDS[0], "structured", TINY)
        arms = run["arms"]
        self.assertEqual(set(arms), set(dc.REPORTED))
        for name, row in arms.items():
            budget = row.get("budget", TINY["continuation_flops"])
            self.assertLessEqual(row["continuation_spent"], budget, name)
            self.assertTrue(row["audit_balanced"], name)
            self.assertGreater(row["cycles"], 0, name)
        # Same trained Forest: identical training spend; only the deploy
        # fallback for keys without remembered evidence differs.
        self.assertEqual(arms["raw-key"]["continuation_spent"],
                         arms["raw-factored"]["continuation_spent"])
        self.assertIn("measure", arms["adapt"]["adapter_charged"])
        self.assertEqual(arms["raw-forest"]["adapter_charged"], {})
        summary = dc.summarize([run])
        self.assertIn("raw-model-sgd", summary["structured"]["unseen"]["contrasts"])


if __name__ == "__main__":
    unittest.main()
