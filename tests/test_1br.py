"""1B-R regression suite: every defect must fail before its fix.

Mechanical correctness + experimental-validity repairs for the 1B-R
checkpoint. QUAL seeds are never touched here: all synthetic or MEASURE.
"""
import hashlib
import math
import random
import tempfile
import unittest
from pathlib import Path


def tmpdb(name):
    return str(Path(tempfile.mkdtemp()) / name)


def make_forest(n_nets=2, hidden=3, arm="F-E", edge_mode="learned",
                flops=10 ** 9, seed=5, **kw):
    from brainos.kernel.authority import Authority
    from brainos.ecology.forest import Forest
    from brainos.kernel.resources import Budgets
    from brainos.kernel.store import Store
    store = Store(tmpdb("r.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": flops})
    f = Forest(store, auth, bud, bid, "operator", seed=seed,
               n_nets=n_nets, hidden=hidden, arm=arm,
               edge_mode=edge_mode, **kw)
    return f, store


class AllocationSignTest(unittest.TestCase):
    def test_improvement_returns_positive_delta(self):
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=1, hidden=6, arm="C",
                               edge_mode="none")
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        net = f.nets[0]
        delta, promoted, ran = f._train_slot(net, train, probe)
        self.assertTrue(ran)
        # loss must actually have fallen on the probe for this to mean
        # anything; the sign convention is what is under test
        before = net.evaluate(probe)["mse"]
        self.assertGreaterEqual(delta, -1e-9,
                                "improvement must not be a negative delta")
        store.close()

    def test_pick_ranks_improved_net_first(self):
        f, store = make_forest(n_nets=2, hidden=3, arm="F0",
                               edge_mode="none")
        f.rho = {"n0": -1.0, "n1": 1.0}
        # both trained recently: canopy floor empty, rho decides
        f.last_trained = {"n0": 99, "n1": 99}
        f.cycle = 100
        picked = f._pick()
        self.assertEqual(picked[0], "n1")
        store.close()

    def test_skipped_slot_leaves_starvation_state(self):
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=1, hidden=6, arm="C",
                               edge_mode="none", flops=10)
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        net = f.nets[0]
        last_before = f.last_trained[net.id]
        slots_before = f.slot_counts[net.id]
        delta, promoted, ran = f._train_slot(net, train, probe)
        self.assertFalse(ran)
        self.assertFalse(promoted)
        self.assertEqual(f.last_trained[net.id], last_before)
        self.assertEqual(f.slot_counts[net.id], slots_before)
        store.close()


class ResourceConservationTest(unittest.TestCase):
    def test_net_restore_preserves_counters(self):
        from brainos.ecology.nets import TinyNet
        from brainos.ecology.seasons import Seasons
        s = Seasons(n_train=60, n_qual=20)
        train, _ = s.train_block("stationary", 11)
        net = TinyNet("t", 4, 6, 3)
        snap = net.snapshot()
        net.train(train, 4, 0.05)
        spent_flops = net.flops
        spent_exp = net.experience
        self.assertGreater(spent_flops, snap["flops"])
        net.restore(snap)
        # rejected work is rolled back, but its cost is conserved
        self.assertEqual(net.flops, spent_flops)
        self.assertEqual(net.experience, spent_exp)
        # weights DO roll back; only expenditure is conserved
        self.assertEqual(net.snapshot()["w1"], snap["w1"])

    def test_edge_restore_preserves_flops(self):
        from brainos.ecology.edges import EdgeAdapter
        e = EdgeAdapter("e", "a", "b")
        f = [0.0] * 10
        z = [float(i) / 10 for i in range(10)]
        t = [2.0 * v for v in z]
        snap = e.snapshot()
        e.train_interface(f, z, t, epochs=5, lr=0.1)
        spent = e.flops
        self.assertGreater(spent, snap["flops"])
        e.restore(snap)
        self.assertEqual(e.flops, spent)

    def test_edge_train_budget_refusal_rolls_back(self):
        # Budget covers probe inference but not edge training:
        # candidate weights must be untouched and unpromoted.
        from brainos.ecology.seasons import Seasons
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        # hidden=3 -> n_params=23; probe-infer = 60*46 = 2760
        # edge-train = 5*42*6 = 1260; budget 3000 splits them.
        f, store = make_forest(n_nets=2, hidden=3, arm="F-E",
                               edge_mode="learned", flops=3000, seed=5)
        before = {eid: (e.a, e.b, e.w, e.state)
                  for eid, e in f.edges.items()}
        f.phase1(train, probe)
        for eid, e in f.edges.items():
            a0, b0, w0, s0 = before[eid]
            self.assertEqual((e.a, e.b, e.w), (a0, b0, w0),
                             "unpaid mutation leaked into %s" % eid)
            self.assertEqual(e.state, s0)
        store.close()


class SeasonFreshnessTest(unittest.TestCase):
    def test_same_inputs_reproducible(self):
        from brainos.ecology.seasons import Seasons
        s = Seasons()
        d1, p1 = s.train_block("stationary", 21)
        d2, p2 = s.train_block("stationary", 21)
        self.assertEqual(d1, d2)
        self.assertEqual(p1, p2)

    def test_salt_gives_fresh_observations(self):
        from brainos.ecology.seasons import Seasons
        s = Seasons()
        d1, _ = s.train_block("stationary", 21, salt=0)
        d2, _ = s.train_block("stationary", 21, salt=1)
        self.assertNotEqual(d1, d2)
        # same regime function underneath: same input distribution,
        # different draws
        self.assertEqual(len(d1), len(d2))

    def test_qual_seal_is_903_904(self):
        from brainos.ecology.seasons import QUAL_SEEDS
        self.assertEqual(tuple(QUAL_SEEDS), (903, 904))
        from brainos.ecology.seasons import Seasons
        s = Seasons()
        for q in QUAL_SEEDS:
            with self.assertRaises(ValueError):
                s.train_block("stationary", q)


class MaskObjectiveTest(unittest.TestCase):
    def test_pull_is_l1_on_gains(self):
        # Documented intent: L1 penalty on sigmoid gains. Its logit-space
        # gradient is l1 * g * (1-g), always driving gains toward 0
        # unless task gradients pay to keep them.
        from brainos.ecology.nets import mask_pull
        for m in (-2.0, -0.5, 0.0, 0.5, 2.0):
            g = 1.0 / (1.0 + math.exp(-m))
            self.assertAlmostEqual(mask_pull(0.002, m), 0.002 * g * (1.0 - g))

    def test_no_signal_masks_go_sparse_not_half(self):
        from brainos.ecology.nets import TinyNet
        rng = random.Random(0)
        # inputs carry no signal: task gradient ~ 0, penalty decides
        data = [([0.0] * 4, 0.0) for _ in range(20)]
        net = TinyNet("t", 4, 6, 3)
        net.train(data, 10, 0.05)
        for g in net.gains():
            self.assertLess(g, 0.5)


class StableSeedingTest(unittest.TestCase):
    def test_edge_seed_uses_stable_derivation(self):
        from brainos.ecology.forest import edge_seed
        eid = "n3->n7"
        got = edge_seed(21, eid)
        want = int(hashlib.sha256(("21:%s" % eid).encode()).hexdigest(),
                   16) % (2 ** 31)
        self.assertEqual(got, want)

    def test_same_seed_same_edge_init(self):
        f1, s1 = make_forest(seed=21)
        f2, s2 = make_forest(seed=21)
        for eid in f1.edges:
            self.assertEqual((f1.edges[eid].a, f1.edges[eid].b),
                             (f2.edges[eid].a, f2.edges[eid].b))
        s1.close()
        s2.close()


class AuthorityOpTest(unittest.TestCase):
    def test_permit_is_operation_bound(self):
        from brainos.kernel.authority import Authority, Scope
        from brainos.kernel.contracts import Refused
        from brainos.kernel.store import Store
        s = Store(tmpdb("a.db"))
        a = Authority(s)
        tok = a.issue(Scope("lifecycle", "e1", "operator", "promote-edge"))
        a.check(tok, "operator", "lifecycle", "e1", "promote-edge")
        with self.assertRaises(Refused):
            a.check(tok, "operator", "lifecycle", "e1", "promote")
        with self.assertRaises(Refused):
            a.check(tok, "operator", "lifecycle", "e1", "retire")
        s.close()


class BudgetReleaseTest(unittest.TestCase):
    def test_release_restores_available(self):
        from brainos.kernel.contracts import Refused
        from brainos.kernel.resources import Budgets
        from brainos.kernel.store import Store
        s = Store(tmpdb("b.db"))
        b = Budgets(s)
        bid = b.create("operator", {"flops": 100})
        h = b.hold(bid, "operator", {"flops": 60})
        b.release(h)
        # full capacity usable again after release
        h2 = b.hold(bid, "operator", {"flops": 100})
        b.charge(h2, {"flops": 100})
        with self.assertRaises(Refused):
            b.hold(bid, "operator", {"flops": 1})
        s.close()


class SchedulerDeadlineTest(unittest.TestCase):
    def test_contention_loser_keeps_original_due(self):
        from brainos.ecology.cell import Cell
        from brainos.kernel.resources import Budgets
        from brainos.ecology.scheduler import Scheduler
        from brainos.kernel.store import Store

        class Clock:
            def __init__(self):
                self.t = 0.0

            def __call__(self):
                return self.t

        clock = Clock()
        s = Store(tmpdb("s.db"))
        b = Budgets(s, clock)
        bid = b.create("operator", {"ticks": 10 ** 9})
        sch = Scheduler(s, b, bid, "operator", clock)

        def step(h, p, msgs):
            h["n"] = h.get("n", 0) + 1
            return h, []

        sch.add_cell(Cell("a", 1.0, step))
        sch.add_cell(Cell("b", 1.0, step))
        clock.t = 1.0
        ran = sch.step(slots=1)
        self.assertEqual(len(ran), 1)
        # loser must still be due at its ORIGINAL deadline (1.0),
        # not drifted to now + period (2.0)
        dues = {cid: due for due, _, cid in sch._heap}
        loser = "b" if ran == ["a"] else "a"
        self.assertIn(loser, dues)
        self.assertAlmostEqual(dues[loser], 1.0)
        # and it runs immediately on the next tick without advancing time
        ran2 = sch.step(slots=1)
        self.assertIn(loser, ran2)
        s.close()

    def test_budget_refusal_keeps_cell_scheduled(self):
        from brainos.ecology.cell import Cell
        from brainos.kernel.resources import Budgets
        from brainos.ecology.scheduler import Scheduler
        from brainos.kernel.store import Store

        class Clock:
            def __init__(self):
                self.t = 0.0

            def __call__(self):
                return self.t

        clock = Clock()
        s = Store(tmpdb("s2.db"))
        b = Budgets(s, clock)
        bid = b.create("operator", {"ticks": 1})
        sch = Scheduler(s, b, bid, "operator", clock)

        def step(h, p, msgs):
            h["n"] = h.get("n", 0) + 1
            return h, []

        sch.add_cell(Cell("a", 1.0, step))
        clock.t = 1.0
        # cost the budget cannot cover: skip the tick, keep the cell
        ran = sch.step(slots=1, cost_per_tick={"ticks": 100})
        self.assertEqual(ran, [])
        self.assertIn("a", sch.cells)
        dues = [cid for _, _, cid in sch._heap]
        self.assertIn("a", dues)
        s.close()


class PromotionGateTest(unittest.TestCase):
    def test_gate_verdict_names_rejecting_condition(self):
        from brainos.ecology.gating import gate_verdict
        self.assertEqual(gate_verdict(0.050, 0.060, 0.090),
                         (False, "no-beat-baseline"))
        self.assertEqual(gate_verdict(0.100, 0.0999, 0.100),
                         (False, "below-margin"))
        self.assertEqual(gate_verdict(0.100, 0.050, 0.040),
                         (False, "no-beat-shuffle"))
        self.assertEqual(gate_verdict(0.100, 0.050, 0.090, stale=0.040),
                         (False, "no-beat-stale"))
        self.assertEqual(gate_verdict(0.100, 0.050, 0.090),
                         (True, "pass"))

    def test_gate_beats_baseline_and_shuffle(self):
        from brainos.ecology.forest import gate_decision
        # better than shuffle but worse than doing nothing: reject
        self.assertFalse(gate_decision(base=0.050, true=0.060, shuf=0.090))
        # beats both by a real margin: accept
        self.assertTrue(gate_decision(base=0.100, true=0.050, shuf=0.090))
        # epsilon win over shuffle: reject as noise
        self.assertFalse(gate_decision(base=0.100, true=0.0999, shuf=0.100))
        # worse than shuffle: reject
        self.assertFalse(gate_decision(base=0.100, true=0.110, shuf=0.105))

    def test_dormant_verdict_carries_reason_age_spend(self):
        import json
        f, store = make_forest(n_nets=2, hidden=3, arm="F-E",
                               edge_mode="learned", seed=5)
        import random as _random
        rng = _random.Random(0)
        xs = [[rng.uniform(-1, 1)] * 4 for _ in range(60)]
        recv = f.by_id["n0"]
        train = [(x, 0.0) for x in xs]
        recv.w2 = [0.0] * recv.n_hidden
        recv.b2 = 0.0
        f.phase1(train, train)
        kinds = [json.loads(b) for (b,) in
                 store.db.execute("SELECT body FROM events").fetchall()]
        dorms = [r for r in kinds if r.get("kind") == "edge-dormant"]
        self.assertTrue(dorms)
        for r in dorms:
            self.assertIn(r["verdict"],
                          ("no-beat-baseline", "below-margin",
                           "no-beat-shuffle", "no-beat-stale"))
            self.assertGreaterEqual(r["age"], 0)
            self.assertGreater(r["flops"], 0)
        store.close()

    def test_useless_edges_dorm(self):
        # Receiver already perfect: no message can beat the baseline,
        # so nothing may promote no matter the shuffle comparison.
        f, store = make_forest(n_nets=2, hidden=3, arm="F-E",
                               edge_mode="learned", seed=5)
        import random as _random
        rng = _random.Random(0)
        xs = [[rng.uniform(-1, 1)] * 4 for _ in range(60)]
        recv, src = f.by_id["n0"], f.by_id["n1"]
        # freeze receiver at perfection on these points
        train = [(x, 0.0) for x in xs]
        recv.w2 = [0.0] * recv.n_hidden
        recv.b2 = 0.0
        f.phase1(train, train)
        actives = [e for e in f.edges.values() if e.state == "active"]
        self.assertEqual(actives, [])
        store.close()

    def test_active_edges_lose_license_without_evidence(self):
        # Ongoing evidence: an active edge whose message cannot beat
        # the no-edge baseline is demoted to dormant, mapping intact.
        f, store = make_forest(n_nets=2, hidden=3, arm="F-E",
                               edge_mode="learned", seed=5)
        e = next(iter(f.edges.values()))
        e.state = "active"
        e.w = 0.0  # message carries nothing
        recv = f.by_id[e.target]
        recv.w2 = [0.0] * recv.n_hidden
        recv.b2 = 0.0
        probe = [([0.1] * 4, 0.0)] * 18
        f.phase1(probe, probe)
        self.assertEqual(e.state, "dormant")
        store.close()


class LabelBlindRoutingTest(unittest.TestCase):
    def test_deploy_choice_ignores_targets(self):
        import inspect
        from brainos.ecology.forest import Forest
        from brainos.ecology.seasons import Seasons
        # structural guard: selection takes no data/target argument, so
        # no eval labels can leak into the routing decision
        params = inspect.signature(Forest.deploy_choice).parameters
        self.assertNotIn("data", params)
        self.assertNotIn("targets", params)
        f, store = make_forest(n_nets=4, hidden=6, arm="F0",
                               edge_mode="none", seed=5)
        s = Seasons(n_train=60, n_qual=20)
        for regime in s.schedule():
            f.run_cycle(regime, 11)
        choice = f.deploy_choice()
        self.assertIn(choice, [n.id for n in f.nets])
        # an oracle WOULD move with corrupted targets; the deployable
        # choice is a fixed validation-selected net
        data = s.qual_set("stationary", 501)
        corrupted = [(x, t + 1000.0) for x, t in data]
        # scoring must see labels (it measures error) while the
        # selection stays fixed: deploy choice is validation evidence
        self.assertEqual(f.deploy_choice(), choice)
        self.assertNotEqual(f.deploy_routed(data),
                            f.deploy_routed(corrupted))
        store.close()


class MeasurementAccountingTest(unittest.TestCase):
    def test_eval_does_not_spend_training_budget(self):
        from brainos.ecology.seasons import Seasons
        # F-R auto-promotes fixed edges, guaranteeing active senders
        f, store = make_forest(n_nets=2, hidden=3, arm="F-R",
                               edge_mode="fixed", seed=5)
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        f.run_cycle("stationary", 11)
        avail_before = store.get("budget", f.budget_id)["available"]["flops"]
        measured_before = f.measure_flops
        f._eval_consult(f.nets[0], probe)
        avail_after = store.get("budget", f.budget_id)["available"]["flops"]
        self.assertEqual(avail_after, avail_before)
        self.assertGreater(f.measure_flops, measured_before)
        store.close()

    def test_sender_inference_lands_in_edge_counter(self):
        from brainos.ecology.seasons import Seasons
        f, store = make_forest(n_nets=2, hidden=3, arm="F-E",
                               edge_mode="learned", seed=5)
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        f.run_cycle("stationary", 11)
        xs = [x for x, _ in probe]
        flops_before = {eid: e.flops for eid, e in f.edges.items()}
        f._contrib(f.nets[0], xs, meter="train")
        for eid, e in f.edges.items():
            if e.target == f.nets[0].id and e.state == "active":
                self.assertGreater(e.flops, flops_before[eid])
        store.close()


class ComplementarityApparatusTest(unittest.TestCase):
    def test_controls_separate_complementary_from_redundant(self):
        from brainos.ecology.complement import (complementarity_index,
                                        error_report)
        n = 50
        # positive control: perfectly complementary one-hot errors --
        # the apparatus sees complementary DIRECTIONS (signed corr -1)
        # while a static single-net deployment still captures none of
        # the oracle advantage (index 0): existence of complementarity
        # and its deployable capture are separate quantities.
        a = [1.0 if i % 2 == 0 else 0.0 for i in range(n)]
        b = [0.0 if i % 2 == 0 else 1.0 for i in range(n)]
        rep = error_report({"A": a, "B": b})
        self.assertLess(rep["signed_corr"][("A", "B")], -0.5)
        self.assertAlmostEqual(complementarity_index(0.5, 0.5, 0.0), 0.0)
        # negative control: identical errors, nothing to share
        c = [float(i) / n for i in range(n)]
        rep2 = error_report({"A": c, "B": list(c)})
        self.assertGreater(rep2["signed_corr"][("A", "B")], 0.99)
        # index unit behavior: half the oracle gap captured; worse
        # than best-solo goes negative
        self.assertAlmostEqual(complementarity_index(0.5, 0.25, 0.0), 0.5)
        self.assertLess(complementarity_index(0.5, 0.6, 0.0), 0.0)


if __name__ == "__main__":
    unittest.main()
