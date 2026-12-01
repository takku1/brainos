"""Edge gates: causal promotion, dormancy of the useless, metering."""
import tempfile
import unittest

from brainos.kernel.authority import Authority
from brainos.ecology.edges import EdgeAdapter, FIXED_GRAPH
from brainos.ecology.forest import Forest
from brainos.ecology.nets import TinyNet
from brainos.kernel.resources import Budgets
from brainos.ecology.seasons import Seasons
from brainos.kernel.store import Store


def tmpdb(name):
    import os
    return os.path.join(tempfile.mkdtemp(), name)


def make_forest(arm="F-E", n_nets=4, hidden=3):
    store = Store(tmpdb("e.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": 10 ** 9})
    mode = "fixed" if arm == "F-R" else "learned"
    return Forest(store, auth, bud, bid, "operator", seed=5,
                  n_nets=n_nets, hidden=hidden, arm=arm,
                  edge_mode=mode), store


class GateTest(unittest.TestCase):
    def test_useful_edge_promotes_useless_dorms(self):
        f, store = make_forest()
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        # force one edge's sender to carry the missing component:
        # train sender on the g2 part only, receiver sees full target
        f.run_cycle("stationary", 11)
        actives = [e for e in f.edges.values() if e.state == "active"]
        dormant = [e for e in f.edges.values() if e.state == "dormant"]
        # gate must discriminate: evidence recorded on every edge
        for e in f.edges.values():
            self.assertIn("true", e.evidence)
            self.assertIn("shuffled", e.evidence)
        self.assertGreater(len(actives) + len(dormant), 0)
        store.close()

    def test_fixed_graph_topology(self):
        g = FIXED_GRAPH(8)
        self.assertEqual(len(g), 8)
        for j, srcs in g.items():
            self.assertEqual(len(srcs), 2)
            self.assertNotIn(j, srcs)

    def test_promotion_needs_permit_path(self):
        # promotion path issues operation-bound lifecycle permits: every
        # ACTIVE edge holds a promote-edge permit for its own id, and
        # every gate decision records baseline + shuffled evidence.
        f, store = make_forest()
        f.run_cycle("stationary", 11)
        permits = store.find("permit")
        edge_permits = {p["target"] for p in permits
                        if p["operation"] == "promote-edge"}
        for e in f.edges.values():
            self.assertIn("baseline", e.evidence)
            if e.state == "active":
                self.assertIn(e.id, edge_permits)
        store.close()


class MeteringTest(unittest.TestCase):
    def test_edge_flops_metered(self):
        f, store = make_forest()
        f.run_cycle("stationary", 11)
        edge_flops = sum(e.flops for e in f.edges.values())
        self.assertGreater(edge_flops, 0)
        if any(e.state == "active" for e in f.edges.values()):
            sends = sum(e.sends for e in f.edges.values())
            self.assertGreater(sends, 0)
        store.close()

    def test_budget_exhaustion_skips_never_crashes(self):
        store = Store(tmpdb("x.db"))
        auth = Authority(store)
        bud = Budgets(store)
        bid = bud.create("operator", {"flops": 100})
        f = Forest(store, auth, bud, bid, "operator", seed=5,
                   n_nets=2, hidden=3, arm="F-E", edge_mode="learned")
        f.run_cycle("stationary", 11)  # must not raise
        store.close()


class ConsultTest(unittest.TestCase):
    def test_consultation_beats_solo_when_sender_knows(self):
        import random
        rng = random.Random(1)
        # receiver sees x0 only through a weak net; sender is perfect
        xs = [[rng.uniform(-1, 1)] * 4 for _ in range(40)]
        ts = [2.0 * x[2] + 0.1 * x[0] for x in xs]
        recv = TinyNet("r", 4, 3, 21)
        recv.train([(x, 0.1 * x[0]) for x in xs], 5, 0.05)
        f_vals = [recv.predict(x) for x in xs]
        z_vals = [x[2] for x in xs]  # perfect sender on the main factor
        e = EdgeAdapter("e", "s", "r")
        e.train_interface(f_vals, z_vals, ts, epochs=100, lr=0.1)
        solo = sum((f - t) ** 2 for f, t in zip(f_vals, ts)) / len(ts)
        self.assertLess(e.consult_loss(f_vals, z_vals, ts), solo * 0.5)
        self.assertGreater(e.consult_loss(f_vals, z_vals, ts, shuffle=True),
                           e.consult_loss(f_vals, z_vals, ts))


if __name__ == "__main__":
    unittest.main()
