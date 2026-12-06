"""Observatory economics + health diagnosis: the communication cap
holds messages back without touching Forest's default (unlimited)
behaviour; the economics control works; the health block is
well-formed, ranked, and JSON-safe."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def engine(**kw):
    import observatory_server as O
    t = Path(tempfile.mkdtemp(prefix="obs-health-"))
    O.WORK, O.DB_PATH, O.CKPT_DIR = t, t / "live.db", t / "ck"
    return O.Engine(nets=3, env_name="cyber", edge_mode="dynamic", **kw)


class HealthTest(unittest.TestCase):
    def test_reserve_outcome_labels_direction_and_unknown_causal_value(self):
        from observatory.self_regulation import OrganismRegulator, _format_outcome
        regulator = OrganismRegulator()
        regulator.pending['reserve-depletion'] = dict(cycle=1, before=.986, op='throttle')
        regulator._eval_pending(6, {'reserve-depletion': .956})
        result = regulator.outcomes['reserve-depletion']
        self.assertEqual(result['status'], 'improved')
        self.assertIsNone(result['causal_value'])
        self.assertIn('fraction of reserve cap depleted', _format_outcome(result))
        self.assertIn('lower is better', _format_outcome(result))
        self.assertIn('causal benefit unqualified', _format_outcome(result))

    def test_health_handoff_uses_development_owner_and_is_observational_on_read(self):
        from copy import deepcopy
        e = engine()
        try:
            e.forest.cycle = e.dev_every
            cid = e.forest.nets[0].id
            context = e.forest.seasons.schedule()[0]
            e.router.owners = {context: [cid]}
            e.organ_reg.auto_regulate = True
            health = dict(spend={}, budget={'fraction': 1},
                          activity={'learning_fraction': 1}, communication={},
                          organization={}, cycles=[1, e.dev_every],
                          learning=[dict(regime=context, late=.5, change=0)])
            result = e.organ_reg.step(e, health)
            record = next(n for n in e.develop.needs
                          if n['source'] == 'health:campaign-stagnation')
            self.assertEqual(record['status'], 'awaiting-diagnosis')
            self.assertEqual(record['evidence']['causal_status'], 'unresolved')
            condition = next(c for c in result['conditions'] if c['id'] == 'campaign-stagnation')
            self.assertEqual(condition['developmental_needs'][0]['id'], record['id'])
            before = deepcopy(e.develop.snapshot_state())
            e.organ_reg.block(e)
            e.organ_reg.step(e, health)  # same-cycle gate
            self.assertEqual(e.develop.snapshot_state(), before)
        finally:
            e.store.close()

    def test_lifetime_refusals_and_mask_similarity_are_not_current_failures(self):
        from unittest.mock import patch
        e = engine()
        try:
            records = [dict(cycle=1, diversity=0., event_kinds={}),
                       dict(cycle=2, diversity=0., event_kinds={})]
            with patch.object(e.monitor.telemetry, 'history', return_value=records):
                health = e.readouts.health([dict(id='n1', skips=14000, mse=.1)])
            rows = {r['key']: r for r in health['functional_health']}
            self.assertEqual(rows['repeated_failures']['status'], 'ok')
            self.assertEqual(rows['redundant_compute']['status'], 'not_measured')
            self.assertEqual(health['refusals']['lifetime_slot_skips'], 14000)
            self.assertEqual(health['refusals']['window_slot_skips'], 0)
        finally:
            e.store.close()

    def test_learning_health_labels_owner_denominator_and_keeps_zero(self):
        e = engine()
        try:
            e.router.enabled = True
            e.router.owner_cycles = 10
            for trained, expected_status, text in (
                    (9, 'ok', '90% owner opportunities learning'),
                    (0, 'warn', '0% owner opportunities learning')):
                with self.subTest(trained=trained):
                    e.router.owner_trained = trained
                    health = e.readouts.health([])
                    row = next(r for r in health['functional_health']
                               if r['key'] == 'learning_starvation')
                    self.assertEqual(row['status'], expected_status)
                    self.assertIn(text, row['evidence'])
                    self.assertIsNone(health['activity']['all_cells_fraction'])
        finally:
            e.store.close()

    def test_learning_health_without_measurements_stays_unknown(self):
        e = engine()
        try:
            e.router.enabled = False
            health = e.readouts.health([])
            row = next(r for r in health['functional_health']
                       if r['key'] == 'learning_starvation')
            self.assertEqual(row['status'], 'not_measured')
            self.assertIn('not measured', row['evidence'])
        finally:
            e.store.close()

    def test_forest_default_is_unlimited(self):
        e = engine()
        try:
            # Before the live demo applies its policy (first cycle),
            # a Forest is unlimited: frozen experiments never set it.
            self.assertIsNone(e.forest.comm_cap)
            self.assertEqual(e.forest.comm_skipped, 0)
        finally:
            e.store.close()

    def test_cap_holds_messages_back(self):
        e = engine()
        e.router.enabled = False   # tests the cap, not routing (doc 90)
        try:
            for _ in range(10):
                e.step_one()
            e.control("economics", {"comm_share": 0.0})
            before = e.forest.comm_skipped
            for _ in range(4):
                e.step_one()
            self.assertEqual(e.forest.comm_cap, 0)
            if any(x.state == "active" for x in e.forest.edges.values()):
                self.assertGreater(e.forest.comm_skipped, before)
            e.control("economics", {"comm_share": None,
                                    "science_every": 2})
            e.step_one()
            self.assertIsNone(e.forest.comm_cap)
            self.assertEqual(e.measurement.science_every, 2)
        finally:
            e.store.close()

    def test_evidence_cap_leaves_room_for_training(self):
        """Regression (live run, cycles ~10950+): phase-1 edge evidence
        work (revalidation + candidate gating) spent the whole cycle's
        income, so no cell trained and every slot was budget-skipped.
        Under the live cap phase-1 evidence spend stays within its
        share, deferral is counted, and cells still train."""
        # Legacy development arm: its early structural ops (cooperate,
        # division) guarantee pending edge evidence work in cycles 6-10,
        # which is what this regression needs to observe deferral.
        e = engine(development="legacy")
        e.router.enabled = False
        try:
            self.assertIsNone(e.forest.evidence_cap)  # Forest default
            for _ in range(6):
                e.step_one()
            e.evidence_share = 0.0   # starve evidence work entirely
            trained_before = sum(e.forest.slot_counts.values())
            deferred_before = e.forest.evidence_deferred
            for _ in range(4):
                e.step_one()
                self.assertEqual(e.forest.evidence_cap, 0)
                self.assertEqual(e.forest.evidence_spent_cycle, 0)
            if e.forest.edges:
                self.assertGreater(e.forest.evidence_deferred,
                                   deferred_before)
            self.assertGreater(sum(e.forest.slot_counts.values()),
                               trained_before)
            e.evidence_share = None
            e.step_one()
            self.assertIsNone(e.forest.evidence_cap)
        finally:
            e.store.close()

    def test_edge_burn_is_charged_not_measured(self):
        """Regression: burn.edge_total summed per-edge flop counters,
        which also count measurement-budget inference, so measurement
        was reported twice and showed up as 'communication crowding out
        learning'. edge_total is now the charged edge spend."""
        e = engine()
        try:
            for _ in range(8):
                e.step_one()
            f = e.forest
            before = dict(f.charged)
            snap = e.step_one()
            want = sum(v - before.get(k, 0) for k, v in f.charged.items()
                       if k.startswith("edge-"))
            self.assertEqual(snap["resources"]["burn"]["edge_total"], want)
            # Measurement-budget inference never lands in the charged
            # (training) tally.
            charged = dict(f.charged)
            meas = f.measure_flops
            for net in f.nets:
                f._contrib(net, [x for x, _ in f.seasons.train_block(
                    e._regime(), 1, salt=0)[1]], meter="measure")
            self.assertEqual(f.charged, charged)
            if any(x.state == "active" for x in f.edges.values()):
                self.assertGreater(f.measure_flops, meas)
        finally:
            e.store.close()

    def test_concentration_uses_recent_spend(self):
        """Regression: concentration (HHI) used LIFETIME flop shares, so
        the oldest surviving cell 'dominated spend' by age alone. It is
        now computed on the recent spend window."""
        e = engine()
        try:
            for _ in range(6):
                e.step_one()
            f = e.forest
            old = f.nets[0]
            old.flops += 10 ** 12          # huge lifetime, no recent spend
            snap = e.step_one()
            rec = e.spend.recent_shares()
            self.assertIsNotNone(rec)
            self.assertAlmostEqual(sum(rec.values()), 1.0, places=6)
            want = sum(s * s for s in rec.values())
            self.assertAlmostEqual(snap["metrics"]["concentration"], want, places=9)
            self.assertLessEqual(len(e.spend.recent_cell_spend), e.spend.WINDOW)
        finally:
            e.store.close()

    def test_health_block_well_formed(self):
        e = engine()
        try:
            for _ in range(12):
                snap = e.step_one()
            h = snap["health"]
            for k in ("spend", "budget", "activity", "learning",
                      "organization", "communication", "churn",
                      "findings"):
                self.assertIn(k, h)
            sh = h["spend"]["share"]
            self.assertAlmostEqual(sum(sh.values()), 1.0, places=6)
            order = {"high": 0, "medium": 1, "low": 2}
            sev = [order[f["severity"]] for f in h["findings"]]
            self.assertEqual(sev, sorted(sev))
            for f in h["findings"]:
                self.assertTrue(f["evidence"] and f["lever"])
            json.dumps(snap)
        finally:
            e.store.close()

    def test_findings_flag_comm_crowding_and_exhaustion(self):
        from observatory.readouts import Readouts
        h = {"spend": {"share": {"cell_train": 0.07, "edge_total": 0.49,
                                 "measured": 0.44},
                       "science_every": 5},
             "budget": {"reserves": 5000, "cap": 8_000_000,
                        "fraction": 5000 / 8e6,
                        "deficit_per_cycle": 500_000},
             "activity": {"learning_fraction": 0.3},
             "learning": [{"regime": "insider", "early": 0.45,
                           "late": 0.42, "change": -0.06},
                          {"regime": "ransomware", "early": 0.32,
                           "late": 0.32, "change": 0.0}],
             "organization": {"diversity": 6e-5, "cells": 8},
             "communication": {"no_value": 2, "valued": 20,
                               "no_value_flops": 3e6},
             "churn": {"cell-added": 10, "cell-removed": 10,
                       "operator-devop-compete-kept-both": 15}}
        titles = [f["title"] for f in Readouts.findings(h)]
        self.assertEqual(titles[0], "Communication is crowding out learning")
        self.assertIn("Budget exhausted", titles)
        self.assertIn("Campaigns not improving", titles)
        self.assertIn("Input masks are similar", titles)
        self.assertNotIn("Cells are near-clones", titles)


if __name__ == "__main__":
    unittest.main()
