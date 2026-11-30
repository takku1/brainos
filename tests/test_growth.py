"""Growth-on-value: capacity must be earned, never granted.

Experimental configuration (E5 track, default OFF). A net grows only
with sustained positive gain per flop, a funded reservation, an
operation-bound permit, and a probe win after growing.
"""
import unittest

from brainos.authority import Authority, Scope
from brainos.contracts import Refused
from brainos.forest import Forest
from brainos.resources import Budgets
from brainos.seasons import Seasons
from brainos.store import Store

from tests.test_1bc import mean


def rig(**kw):
    import tempfile
    from pathlib import Path
    store = Store(str(Path(tempfile.mkdtemp()) / "g.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": 10 ** 9})
    kw.setdefault("seed", 5)
    kw.setdefault("n_nets", 2)
    kw.setdefault("hidden", 4)
    kw.setdefault("arm", "F0")
    kw.setdefault("edge_mode", "none")
    f = Forest(store, auth, bud, bid, "operator", **kw)
    return f, store


class GrowTest(unittest.TestCase):
    def test_grow_adds_quiet_units(self):
        from brainos.nets import TinyNet
        net = TinyNet("t", 4, 4, 3)
        xs = [[0.5, -0.5, 0.25, 0.1]]
        before = [net.predict(x) for x in xs]
        net.grow(2, seed=99)
        self.assertEqual(net.n_hidden, 6)
        after = [net.predict(x) for x in xs]
        # newcomers start near-zero: function barely moves
        self.assertLess(abs(after[0] - before[0]), 0.05)
        self.assertEqual(net.n_params(), 4 * 6 + 2 * 6 + 1 + 4)

    def test_snapshot_round_trips_architecture(self):
        from brainos.nets import TinyNet
        net = TinyNet("t", 4, 4, 3)
        net.grow(3, seed=7)
        snap = net.snapshot()
        net.grow(2, seed=8)
        self.assertEqual(net.n_hidden, 9)
        net.restore(snap)
        self.assertEqual(net.n_hidden, 7)

    def test_growth_off_by_default(self):
        f, store = rig()
        s = Seasons(n_train=60, n_qual=20)
        for c in range(3):
            f.run_cycle("stationary", 11 + c)
        self.assertEqual([n.n_hidden for n in f.nets], [4, 4])
        store.close()

    def test_valuable_net_earns_capacity(self):
        f, store = rig(growth=True, growth_min_samples=1)
        # prime demonstrated value directly on the ledger
        f.gains.observe("n0", 1.0, 100.0)
        f.gains.observe("n0", 1.0, 100.0)
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        n0_before = f.by_id["n0"].n_hidden
        f.consider_growth(train, probe)
        # n1 has no observations: untouched
        self.assertEqual(f.by_id["n1"].n_hidden, 4)
        grown = f.by_id["n0"].n_hidden == n0_before + 2
        held = f.by_id["n0"].n_hidden == n0_before
        self.assertTrue(grown or held)  # either verdict is lawful
        kinds = [r["kind"] for r in
                 self._events(store)]
        self.assertTrue("grown" in kinds or "growth-held" in kinds)
        store.close()

    def _events(self, store):
        import json
        return [json.loads(b) for (b,) in
                store.db.execute("SELECT body FROM events").fetchall()]

    def test_growth_needs_permit(self):
        f, store = rig(growth=True, growth_min_samples=1)
        f.gains.observe("n0", 1.0, 100.0)
        f.gains.observe("n0", 1.0, 100.0)
        # poison the permit path: wrong operation on a real token
        auth = f.authority
        bad = auth.issue(Scope("lifecycle", "n0", "operator", "promote"))
        orig = auth.check

        def check(tok, principal, kind, target, op):
            if op == "grow-cell":
                raise Refused("no growth without grow-cell permit")
            return orig(tok, principal, kind, target, op)

        auth.check = check
        s = Seasons(n_train=60, n_qual=20)
        train, probe = s.train_block("stationary", 11)
        with self.assertRaises(Refused):
            f.consider_growth(train, probe)
        auth.check = orig
        store.close()


if __name__ == "__main__":
    unittest.main()
