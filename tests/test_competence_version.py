"""ADR 0021 S2: competence version from Forest.

Acceptance: every weight mutation path moves the version; a read-only use
never moves it; A -> B -> A is a new version; rollback never lowers it;
restart restores the version with the weights; training between compute
and commit refuses promotion; a Forest-backed worker cannot be relabelled
through descriptor params.
"""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))

from brainos.app.runtime import Runtime  # noqa: E402
from brainos.ecology import population_state  # noqa: E402
from brainos.ecology.forest import Forest  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.organization import Organization  # noqa: E402
from brainos.kernel.authority import Authority  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402
from observatory.runtime_bridge import ForestCell, _make_cell  # noqa: E402

DATA = [([0.1, 0.2, 0.3, 0.4], 1.0), ([0.4, 0.3, 0.2, 0.1], -1.0)]


def net(seed=1):
    return TinyNet("n0", 4, 6, seed)


class TinyNetVersionTest(unittest.TestCase):
    def test_each_mutation_path_moves_the_version(self):
        n = net()
        seen = [n.competence_version()]

        def moved():
            v = n.competence_version()
            self.assertNotIn(v, seen)
            seen.append(v)
        n.train(DATA, 1, 0.1)
        moved()
        n.grow(2, 3)
        moved()
        n.shrink(1)
        moved()
        n.restore(net(seed=9).snapshot())     # import / inheritance
        moved()
        n.w2[0] += 1.0                          # outside the class
        n.changed()
        moved()
        n.made_available()
        moved()

    def test_read_only_use_never_moves_the_version(self):
        n = net()
        v = n.competence_version()
        n.predict(DATA[0][0])
        n.evaluate(DATA)
        n.snapshot()
        n.restore(n.snapshot())                 # same state: no change
        self.assertEqual(n.competence_version(), v)

    def test_aba_is_a_new_version(self):
        n = net()
        a = n.snapshot()
        va = n.competence_version()
        n.train(DATA, 1, 0.1)
        n.restore(a)
        self.assertEqual(n.snapshot()["w2"], a["w2"])
        self.assertNotEqual(n.competence_version(), va)

    def test_partial_training_failure_moves_the_version(self):
        n = net()
        v = n.competence_version()
        with self.assertRaises(TypeError):
            n.train([([0.1, 0.2, 0.3, 0.4], None)], 1, 0.1)
        self.assertNotEqual(n.competence_version(), v)

    def test_resume_restores_the_saved_version_with_its_weights(self):
        n = net()
        n.train(DATA, 2, 0.1)
        saved, state, v = n.snapshot(), n.competence_state(), n.competence_version()
        fresh = TinyNet("n0", 4, 6, 0)
        fresh.resume(saved, state)
        self.assertEqual(fresh.competence_version(), v)
        other = TinyNet("n0", 4, 6, 0)
        other.restore(saved)                    # import is not continuation
        self.assertNotEqual(other.competence_version(), v)

    def test_snapshot_digest_is_unchanged_by_versioning(self):
        self.assertNotIn("revision", net().snapshot())
        self.assertNotIn("lineage", net().snapshot())


class ForestVersionTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.store = Store(str(Path(d) / "s.db"))
        budgets = Budgets(self.store)
        bid = budgets.create("operator", {"flops": 10 ** 9})
        self.forest = Forest(self.store, Authority(self.store), budgets, bid,
                             "operator", n_nets=2, seed=5)

    def tearDown(self):
        self.store.close()

    def test_rollback_never_lowers_revision(self):
        f = self.forest
        n = f.nets[0]
        saved = population_state.snapshot(f)
        v0 = n.competence_version()
        n.train(DATA, 1, 0.1)
        v1 = n.competence_version()
        population_state.restore(f, saved)
        self.assertNotIn(n.competence_version(), (v0, v1))
        self.assertGreater(n.revision, 1)

    def test_availability_change_moves_the_version(self):
        f = self.forest
        n = f.nets[1]
        v = n.competence_version()
        f.remove_net(n.id)
        f.add_net(n)
        self.assertNotEqual(n.competence_version(), v)

    def test_serial_training_promotion_moves_live_version(self):
        f = self.forest
        n = f.nets[0]
        v = n.competence_version()
        train, probe = f.seasons.train_block("stationary", 11)
        _, promoted, ran = f._train_slot(n, train, probe)
        self.assertTrue(ran)
        self.assertEqual(promoted, n.competence_version() != v)

    def test_replacement_with_identical_arguments_is_a_new_lineage(self):
        f = self.forest
        old = f.nets[1]
        stale = old.competence_version()
        f.remove_net(old.id)
        twin = TinyNet(old.id, old.n_in, old.n_hidden, 0)
        twin.restore(old.snapshot())            # same id, args and weights
        clone = TinyNet(old.id, old.n_in, old.n_hidden, 0)
        self.assertEqual(clone.lineage, twin.lineage)   # before registration
        f.add_net(twin)
        self.assertNotEqual(twin.lineage, clone.lineage)
        self.assertNotEqual(twin.competence_version(), stale)

    def _journal_kinds(self):
        import json
        return [json.loads(b).get("kind") for (b,) in
                self.store.db.execute("SELECT body FROM events")]

    def test_serial_publication_refuses_a_moved_base(self):
        f = self.forest
        live = f.nets[0]
        train, probe = f.seasons.train_block("stationary", 11)
        cls, orig = type(live), type(live).train

        def racing(self_, *a, **k):
            live.w2[0] += 1.0                   # the owner moves meanwhile
            live.changed()
            return orig(self_, *a, **k)
        cls.train = racing
        try:
            _, promoted, ran = f._train_slot(live, train, probe)
        finally:
            cls.train = orig
        moved = live.snapshot()["w2"][0]
        self.assertTrue(ran)
        self.assertFalse(promoted)
        self.assertIn("slot-stale-base", self._journal_kinds())
        self.assertEqual(live.snapshot()["w2"][0], moved)  # change kept

    def test_wave_publication_refuses_a_moved_base(self):
        from unittest.mock import patch
        from brainos.ecology import training_wave
        f = self.forest
        live = f.nets[0]
        train, probe = f.seasons.train_block("stationary", 11)
        compute = training_wave._compute

        def racing(candidate, *a):
            live.w2[0] += 1.0
            live.changed()
            return compute(candidate, *a)
        with patch.object(training_wave, "_compute", racing):
            out = list(training_wave.train_wave(f, [live.id], train, probe))
        moved = live.w2[0]
        self.assertEqual(out[0][1], 0.0)
        self.assertIn("slot-stale-base", self._journal_kinds())
        self.assertEqual(live.w2[0], moved)

    def test_structural_mutation_moves_the_version(self):
        org = Organization(lambda i, n, h, s: TinyNet(i, n, h, s),
                           lambda key, tag, k: DATA, 4)
        org.add_cell(6, 2, ["k"])
        cid = sorted(org.cells)[0]
        base = org.cells[cid].competence_version()
        child = org.mutate(cid, seed=3)["cell"]
        self.assertNotEqual(org.cells[child].competence_version(), base)


def bump(context):
    return dict(value=1)


class ActivitiesOwnerVersionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "a.db"
        self.rt = Runtime(self.path, capacity={"units": 100}, clock=lambda: 0)
        self.net = net()
        self.rt.scheduler.add_cell(_make_cell(self.net, 0))
        self.a = self.rt.open_activities({"read": bump})
        self.a.intention("p", purpose="use a neural cell", resolution="read")
        self.a.activity("act", "p")
        self.a.bind("act", "act", "n0")

    def tearDown(self):
        self.rt.close()
        self.tmp.cleanup()

    def run_job(self, key, handler):
        self.a.handlers[key] = handler
        self.a.submit(key, "act", key, cost={"units": 1})
        return self.rt.scheduler.step_jobs()[0]

    def test_binding_records_the_owner_version(self):
        rec = self.rt.store.get("activity-competence", "n0")
        self.assertEqual(rec["version"], self.net.competence_version())

    def test_read_only_job_completes_and_leaves_the_version(self):
        v = self.net.competence_version()
        self.assertEqual(self.run_job("look", bump)["status"], "completed")
        self.assertEqual(self.net.competence_version(), v)
        self.assertEqual(self.rt.store.get("activity-competence", "n0")["version"], v)

    def test_training_between_compute_and_commit_refuses_promotion(self):
        def racing(context):
            self.net.train(DATA, 1, 0.1)       # the owner moves mid-job
            return dict(value=2)
        self.assertEqual(self.run_job("race", racing)["status"], "failed")

    def test_descriptor_params_cannot_relabel_owner_competence(self):
        def relabel(context):
            params = dict(context["params"], n_hidden=99)
            return dict(value=3, params=params)
        self.assertEqual(self.run_job("relabel", relabel)["status"], "failed")

    def test_attach_refuses_different_weights_after_restart(self):
        self.assertIsInstance(self.rt.scheduler.cells["n0"], ForestCell)
        self.a.attach("n0")                     # same weights: accepted
        replaced = net(seed=7)
        cell = self.rt.scheduler.cells["n0"]
        cell.net = replaced
        from brainos.kernel.contracts import Refused
        with self.assertRaises(Refused):
            self.a.attach("n0")
        cell.net = copy.deepcopy(self.net)      # same lineage and state
        self.a.attach("n0")


if __name__ == "__main__":
    unittest.main()
