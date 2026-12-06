"""ForestDevelopment: the general DevelopmentLoop governing a live Forest."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from brainos.app.runtime import Runtime  # noqa: E402
from brainos.ecology.forest_development import ForestDevelopment  # noqa: E402
from brainos.ecology.seasons import Seasons  # noqa: E402


class ForestDevelopmentFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(str(Path(self.tmp.name) / "fd.db"), capacity={"ticks": 100})
        self.forest, self.bid = self.rt.open_forest(
            n_nets=3, hidden=6, capacity={"flops": 50_000_000}, seed=11,
            seasons=Seasons())
        self.regimes = sorted(set(self.forest.seasons.schedule()))

    def tearDown(self):
        self.rt.store.close()
        self.tmp.cleanup()

    def data(self, key, tag, n, window):
        seed = 5000 + 17 * window + {"dev-train": 1, "dev-eval": 2}.get(tag, 3)
        train, probe = self.forest.seasons.train_block(key, seed)
        return (train if tag == "dev-train" else probe)[:n]

    def dev(self, **kw):
        d = ForestDevelopment(self.forest, self.rt, self.data, probe_n=20, **kw)
        d.note_ids(n.id for n in self.forest.nets)
        return d

    def overloaded(self):
        ids = [n.id for n in self.forest.nets]
        return {r: [ids[0]] for r in self.regimes}


class ForestDevelopmentTest(ForestDevelopmentFixture):
    def test_diagnostic_progress_survives_checkpoint_without_resolving_unseen_need(self):
        d = self.dev(integrated=True, max_window_flops=1)
        owners = {r: [n.id for n in self.forest.nets] for r in self.regimes}
        first, second = [n.id for n in self.forest.nets[:2]]
        for cid in (first, second):
            d.note_need(cid, self.regimes[0], 1, source='health', evidence={'mse': .5})
        report = d.step(1, owners)
        self.assertEqual(report['entry']['diagnosis']['status'], 'interrupted')
        self.assertEqual(d.needs[0]['status'], 'blocked')
        self.assertEqual(d.needs[1]['status'], 'awaiting-diagnosis')
        restored = self.dev(integrated=True)
        restored.restore_state(d.snapshot_state())
        self.assertEqual(restored.loop.diagnosis_cursor, 1)
        self.assertEqual(restored.needs, d.needs)
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])

    def test_trial_acceptance_is_not_reported_as_refused_publication(self):
        from unittest.mock import patch
        d = self.dev(integrated=True)
        entry = dict(window=1, needs=[], kept=('grow', self.forest.nets[0].id),
                     opportunities=[dict(operation='grow', status='trial-accepted')])
        def refuse(org, report):
            report['refused'] = 'publication refused'
        with patch.object(d.loop, 'step', return_value=entry), patch.object(d, '_commit', side_effect=refuse):
            report = d.step(1, self.overloaded())
        self.assertIsNone(report['entry']['kept'])
        self.assertEqual(report['entry']['opportunities'][0]['status'], 'publication-blocked')
        self.assertEqual(report['stage'], 'promotion')

    def test_need_observations_survive_refusal_and_checkpoint(self):
        d = self.dev(max_window_flops=1)
        target = self.forest.nets[0].id
        first = d.note_need(target, self.regimes[0], 10, source='routing',
                            evidence={'error': .4})
        duplicate = d.note_need(target, self.regimes[0], 10, source='routing',
                                evidence={'error': .4})
        self.assertEqual(first, duplicate)
        self.assertEqual(len(d.needs), 1)
        report = d.step(1, self.overloaded())
        self.assertEqual(report['refused'], 'development reserve exhausted')
        self.assertEqual(d.needs[0]['status'], 'blocked')
        self.assertEqual(report['stage'], 'diagnosis')
        again = self.dev()
        again.restore_state(d.snapshot_state())
        self.assertEqual(again.needs, d.needs)
        self.assertEqual(again.history[-1]['stage'], 'diagnosis')
        self.assertTrue(self.rt.budgets.audit(self.bid)['balanced'])


    def test_window_is_charged_and_budget_stays_balanced(self):
        d = self.dev()
        before = self.rt.store.get("budget", self.bid)["spent"].get("flops", 0)
        report = d.step(0, self.overloaded())
        self.assertTrue(report["ran"])
        spent = self.rt.store.get("budget", self.bid)["spent"].get("flops", 0)
        self.assertGreater(spent, before)
        self.assertEqual(d.flops_charged + d.flops_unfunded, report["flops"])
        self.assertTrue(self.rt.budgets.audit(self.bid)["balanced"])
        self.assertEqual(self.rt.store.find("holding")
                         and [h for h in self.rt.store.find("holding")
                              if h["state"] == "HELD"], [])

    def test_structure_changes_only_through_governed_api_with_new_ids(self):
        d = self.dev(persist=1)
        owners, seen = self.overloaded(), {n.id for n in self.forest.nets}
        changed = []
        for w in range(6):
            r = d.step(w, owners)
            owners = r["owners"] or owners
            changed += r["spawned"] + r["retired"]
            for cid in r["spawned"]:
                self.assertNotIn(cid, seen)          # ids never reused
                seen.add(cid)
                self.assertIn(cid, self.forest.by_id)
            for cid in r["retired"]:
                self.assertNotIn(cid, self.forest.by_id)
                self.assertTrue(self.rt.store.get("archive", cid))
            self.assertTrue(set().union(*owners.values()) <= set(self.forest.by_id))
        self.assertTrue(changed, "an overloaded single owner must develop")
        events = [e for (e,) in self.rt.store.db.execute("SELECT body FROM events")]
        self.assertTrue(any("cell-spawned" in e or "cell-retired" in e for e in events))
        self.assertTrue(self.rt.budgets.audit(self.bid)["balanced"])

    def test_refused_reserve_runs_nothing(self):
        d = self.dev(budget_fraction=1.0)
        rec = self.rt.store.get("budget", self.bid)
        hold = self.rt.budgets.hold(self.bid, self.rt.principal,
                                    {"flops": rec["available"]["flops"]})
        report = d.step(0, self.overloaded())
        self.assertFalse(report["ran"])
        self.assertIsNotNone(report["refused"])
        self.rt.budgets.release(hold)

    def test_state_round_trip(self):
        d = self.dev()
        d.step(0, self.overloaded())
        state = d.snapshot_state()
        again = self.dev()
        again.restore_state(state)
        self.assertEqual(again.snapshot_state(), state)


class DevelopmentGovernanceTest(ForestDevelopmentFixture):
    """Doc 128 items 0.1-0.3: admission, no unpaid promotion, atomic
    promotion. Shared setup contains no inherited test cases."""

    def setUp(self):
        super().setUp()

    def _held(self):
        return [h for h in (self.rt.store.find("holding") or [])
                if h["state"] == "HELD"]

    def _spent(self):
        return self.rt.store.get("budget", self.bid)["spent"].get("flops", 0)

    def test_window_never_computes_past_its_reserve(self):
        # A reserve far below one trial: the window must stop before the
        # operation that would cross it, charge <= cap, and promote nothing.
        d = self.dev(persist=1, max_window_flops=3_000)
        ids_before = sorted(self.forest.by_id)
        report = d.step(0, self.overloaded())
        self.assertTrue(report["ran"])
        self.assertEqual(report["refused"], "development reserve exhausted")
        self.assertLessEqual(report["flops"], 3_000)
        self.assertEqual(d.flops_unfunded, 0)
        self.assertEqual(sorted(self.forest.by_id), ids_before)
        self.assertEqual(report["spawned"] + report["retired"]
                         + report["updated"], [])
        self.assertEqual(self._held(), [])
        self.assertTrue(self.rt.budgets.audit(self.bid)["balanced"])

    def test_no_window_ever_reports_unfunded_work(self):
        d = self.dev(persist=1)
        owners = self.overloaded()
        for w in range(5):
            r = d.step(w, owners)
            owners = r["owners"] or owners
            if r["ran"]:
                self.assertEqual(d.flops_charged + d.flops_unfunded,
                                 sum(h["flops"] for h in d.history
                                     if h["ran"]))
        self.assertEqual(d.flops_unfunded, 0)

    def test_promotion_failure_rolls_back_every_registry(self):
        from unittest.mock import patch
        from brainos.ecology import structure
        d = self.dev(persist=1)
        owners = self.overloaded()
        real = structure.spawn_cell
        calls = []

        def failing(*a, **kw):
            calls.append(1)
            real(*a, **kw)              # the first step succeeds ...
            raise RuntimeError("injected failure after registration")

        f = self.forest
        before = (sorted(f.by_id), sorted(f.rho), sorted(f.edges),
                  list(f._discovery))
        lineage_before = len(self.rt.store.find("lineage") or [])
        with patch.object(structure, "spawn_cell", failing):
            raised = None
            for w in range(8):
                spent0 = self._spent()
                try:
                    r = d.step(w, owners)
                    owners = r["owners"] or owners
                except RuntimeError as exc:
                    raised = exc
                    break
        self.assertIsNotNone(raised, "development never tried to spawn")
        self.assertEqual((sorted(f.by_id), sorted(f.rho), sorted(f.edges),
                          list(f._discovery)), before)
        self.assertEqual(len(self.rt.store.find("lineage") or []),
                         lineage_before)
        # The attempted structural cost is kept, on top of window compute.
        self.assertGreaterEqual(self._spent() - spent0,
                                ForestDevelopment.SPAWN_COST)
        self.assertEqual(self._held(), [])
        self.assertTrue(self.rt.budgets.audit(self.bid)["balanced"])

    def test_promotion_refused_when_budget_cannot_pay_structure(self):
        d = self.dev(persist=1)
        owners = self.overloaded()
        ids_before = None
        for w in range(8):
            ids_before = sorted(self.forest.by_id)
            # Leave just enough for the window but not for any structure.
            with unittest.mock.patch.object(ForestDevelopment, "SPAWN_COST",
                                            10 ** 12):
                r = d.step(w, owners)
            if r["refused"] and r["refused"].startswith("promotion refused"):
                self.assertEqual(sorted(self.forest.by_id), ids_before)
                self.assertEqual(r["spawned"] + r["retired"], [])
                self.assertEqual(self._held(), [])
                return
            owners = r["owners"] or owners
        self.skipTest("no window produced a structural change to refuse")

    def test_mirror_failure_releases_window_reserve(self):
        from unittest.mock import patch
        d = self.dev()
        with patch.object(d, '_mirror', side_effect=RuntimeError('mirror failed')):
            with self.assertRaisesRegex(RuntimeError, 'mirror failed'):
                d.step(0, self.overloaded())
        self.assertEqual(self._held(), [])

    def test_partial_training_failure_keeps_admitted_work_paid(self):
        from unittest.mock import patch
        from brainos.ecology.nets import TinyNet
        d = self.dev(persist=1)
        def fail(net, *args, **kwargs):
            net.b2 += 1
            raise RuntimeError('training interrupted before counter update')
        before = self._spent()
        with patch.object(TinyNet, 'train', fail):
            with self.assertRaisesRegex(RuntimeError, 'training interrupted'):
                d.step(0, self.overloaded())
        self.assertGreater(self._spent(), before)
        self.assertEqual(self._held(), [])

    def test_settlement_charge_fault_does_not_refund_attempted_work(self):
        from unittest.mock import patch
        d = self.dev()
        hold = self.rt.budgets.hold(self.bid, 'operator', {'flops': 100})
        charge = self.rt.budgets.charge
        attempts = []
        def fail_once(*args, **kwargs):
            if not attempts:
                attempts.append(1)
                raise RuntimeError('charge interrupted')
            return charge(*args, **kwargs)
        with patch.object(self.rt.budgets, 'charge', fail_once):
            with self.assertRaisesRegex(RuntimeError, 'charge interrupted'):
                d._settle(hold, 40, 100, 0)
        self.assertEqual(self._spent(), 40)
        self.assertEqual(d.flops_charged, 40)
        self.assertEqual(self._held(), [])

    def test_charge_error_after_commit_is_not_charged_twice(self):
        from unittest.mock import patch
        d = self.dev()
        hold = self.rt.budgets.hold(self.bid, 'operator', {'flops': 100})
        charge = self.rt.budgets.charge
        def fail_after_commit(*args, **kwargs):
            charge(*args, **kwargs)
            raise RuntimeError('after charge committed')
        with patch.object(self.rt.budgets, 'charge', fail_after_commit):
            with self.assertRaisesRegex(RuntimeError, 'after charge committed'):
                d._settle(hold, 40, 100, 0)
        self.assertEqual(self._spent(), 40)
        self.assertEqual(d.flops_charged, 40)
        self.assertEqual(self._held(), [])

    def test_distillation_failure_debits_admitted_teacher_work(self):
        from unittest.mock import patch
        from brainos.ecology.forest_development import _Meter
        d = self.dev()
        meter = _Meter(100000)
        d.window = 0
        org = d._mirror(self.overloaded(), meter)
        teacher = org.cells['n0']
        with patch.object(teacher, 'predict', side_effect=RuntimeError('teacher failed')):
            with self.assertRaisesRegex(RuntimeError, 'teacher failed'):
                org._distill_set('n0', self.regimes[:1], 2, 'dev-eval')
        self.assertGreater(meter.total, 0)
        self.assertEqual(meter.total, org.flops)

    def test_surviving_weight_failure_rolls_back_population_and_weights(self):
        from unittest.mock import patch
        from brainos.ecology.forest_development import _Meter
        d = self.dev()
        owners = self.overloaded()
        org = d._mirror(owners, _Meter())
        child = org.clone('n0')['cell']
        for cid in ('n0', 'n1'):
            org.cells[cid].b2 += 1
        report = dict(window=0, entry={}, spawned=[], retired=[], updated=[], owners=owners)
        before = {n.id: n.snapshot() for n in self.forest.nets}
        net = self.forest.by_id['n1']
        restore = net.restore
        attempts = []

        def fail_once(snap):
            restore(snap)
            if not attempts:
                attempts.append(1)
                raise RuntimeError('weight promotion failed')

        with patch.object(net, 'restore', fail_once):
            with self.assertRaisesRegex(RuntimeError, 'weight promotion failed'):
                d._commit(org, report)
        self.assertEqual({n.id: n.snapshot() for n in self.forest.nets}, before)
        self.assertNotIn(child, self.forest.by_id)
        self.assertFalse(any(r['child'] == child for r in self.rt.store.find('lineage')))
        self.assertEqual(report['spawned'] + report['updated'], [])
        self.assertEqual(self._held(), [])


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
