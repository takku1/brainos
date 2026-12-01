"""Compositional edges: joint representation exchange (E3).

A compose edge carries the same scalar message as an additive edge,
but the receiver-side combination is a learned J(x, m) instead of
w*m. These tests validate the mechanism, not its scientific value:
that belongs to the separately preregistered E3 experiment.
"""
import math
import unittest


def product_data(n=120, seed=0):
    import random
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x = [rng.uniform(-1, 1) for _ in range(4)]
        out.append((x, x[0] * x[1]))
    return out


class JointHeadTest(unittest.TestCase):
    def test_joint_learns_product_mapping(self):
        from brainos.ecology.edges import EdgeAdapter
        data = product_data()
        xs = [x for x, _ in data]
        ts = [t for _, t in data]
        f_vals = [0.0] * len(data)  # frozen receiver knows nothing
        z_vals = [x[1] for x in xs]  # sender carries the other factor
        solo = sum(t * t for t in ts) / len(ts)
        self.assertGreater(solo, 0.08)  # ~1/9: genuinely hard alone
        e = EdgeAdapter("e", "s", "r", seed=3, joint=True, n_in=4)
        e.train_interface(f_vals, z_vals, ts, epochs=200, lr=0.1,
                          xs=xs)
        got = e.consult_loss(f_vals, z_vals, ts, xs=xs)
        self.assertLess(got, solo * 0.2)

    def test_joint_needs_receiver_inputs(self):
        from brainos.ecology.edges import EdgeAdapter
        e = EdgeAdapter("e", "s", "r", joint=True)
        with self.assertRaises(ValueError):
            e.train_interface([0.0], [0.0], [0.0], 1, 0.1)
        with self.assertRaises(ValueError):
            e.consult_loss([0.0], [0.0], [0.0])

    def test_contribute_matches_modes(self):
        from brainos.ecology.edges import EdgeAdapter
        e = EdgeAdapter("e", "s", "r", seed=1)
        e.w = 2.0
        self.assertAlmostEqual(e.contribute([0.1] * 4, 0.5), 1.0)
        j = EdgeAdapter("j", "s", "r", seed=1, joint=True, n_in=4)
        m = j.a * 0.5 + j.b
        self.assertAlmostEqual(j.contribute([0.1] * 4, m),
                               j._joint_eval([0.1] * 4, m))

    def test_snapshot_round_trips_joint_weights(self):
        from brainos.ecology.edges import EdgeAdapter
        e = EdgeAdapter("e", "s", "r", seed=1, joint=True, n_in=4)
        data = product_data(40)
        xs = [x for x, _ in data]
        e.train_interface([0.0] * 40, [x[1] for x in xs],
                          [t for _, t in data], epochs=5, lr=0.1,
                          xs=xs)
        snap = e.snapshot()
        e2 = EdgeAdapter("e", "s", "r", joint=True, n_in=4)
        e2.restore(snap)
        self.assertEqual(e2.jv, e.jv)
        self.assertEqual(e2.jb0, e.jb0)
        self.assertEqual(e.interface_params(), 4 + 4)

    def test_shuffle_breaks_joint_pairing(self):
        from brainos.ecology.edges import EdgeAdapter
        data = product_data()
        xs = [x for x, _ in data]
        ts = [t for _, t in data]
        e = EdgeAdapter("e", "s", "r", seed=3, joint=True, n_in=4)
        e.train_interface([0.0] * len(data), [x[1] for x in xs], ts,
                          epochs=200, lr=0.1, xs=xs)
        true = e.consult_loss([0.0] * len(data),
                              [x[1] for x in xs], ts, xs=xs)
        shuf = e.consult_loss([0.0] * len(data),
                              [x[1] for x in xs], ts, shuffle=True,
                              xs=xs)
        self.assertLess(true, 0.02)
        self.assertGreater(shuf, true * 5)


class ComposeForestTest(unittest.TestCase):
    def _forest(self, **kw):
        import tempfile
        from pathlib import Path
        from brainos.kernel.authority import Authority
        from brainos.ecology.controls import Product
        from brainos.ecology.forest import Forest
        from brainos.kernel.resources import Budgets
        from brainos.kernel.store import Store
        store = Store(str(Path(tempfile.mkdtemp()) / "c.db"))
        auth = Authority(store)
        bud = Budgets(store)
        bid = bud.create("operator", {"flops": 10 ** 9})
        kw.setdefault("seasons", Product(n_train=120, n_qual=100))
        kw.setdefault("arm", "F-E")
        kw.setdefault("edge_mode", "learned")
        f = Forest(store, auth, bud, bid, "operator", seed=5,
                   n_nets=4, hidden=4, **kw)
        return f, store

    def test_compose_arms_exist_and_gate(self):
        f, store = self._forest(edge_mode="compose")
        self.assertTrue(all(e.joint for e in f.edges.values()))
        for _ in range(3):
            f.run_cycle("main", 21)
        self.assertGreater(sum(f.slot_counts.values()), 0)
        store.close()

    def test_compose_runs_gates_and_accounts(self):
        # Mechanism check, not an outcome claim: compose arms train,
        # gate, consult, and account. Superiority is the E3
        # experiment's job (preregistered, replicated).
        import json
        from brainos.ecology.seasons import MEASURE_SEEDS
        f, store = self._forest(arm="F-E", edge_mode="compose")
        self.assertTrue(all(e.joint for e in f.edges.values()))
        for c in range(6):
            f.run_cycle("main", 1000 + c)
        kinds = {json.loads(b)["kind"] for (b,) in
                 store.db.execute("SELECT body FROM events").fetchall()}
        self.assertTrue({"edge-promoted", "edge-dormant"} & kinds)
        qual = f.seasons.qual_set(MEASURE_SEEDS[0])
        qual = qual + f.seasons.qual_set(MEASURE_SEEDS[1])
        self.assertTrue(0.0 < f.deploy_routed(qual) < 1.0)
        store.close()


if __name__ == "__main__":
    unittest.main()
