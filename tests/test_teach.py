"""Peer teaching by distillation with a matched control (E4).

Teaching wins only against BOTH the pre-teaching weights and an
equal-flop self-training control. A data-starved student with a
trained teacher is the positive control; symmetric full training is
expected to show no transfer (consistent with 1B-C redundancy).
"""
import unittest


def rig(n_nets=3, hidden=6, flops=10 ** 9, seed=5, **kw):
    import tempfile
    from pathlib import Path
    from brainos.kernel.authority import Authority
    from brainos.ecology.forest import Forest
    from brainos.kernel.resources import Budgets
    from brainos.ecology.seasons import Seasons
    from brainos.kernel.store import Store
    store = Store(str(Path(tempfile.mkdtemp()) / "t.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": flops})
    f = Forest(store, auth, bud, bid, "operator", seed=seed,
               n_nets=n_nets, hidden=hidden, arm="F0",
               edge_mode="none", **kw)
    s = Seasons(n_train=120, n_qual=60)
    train, probe = s.train_block("stationary", 11)
    return f, store, train, probe


class TeachTest(unittest.TestCase):
    def test_perfect_teacher_transfers_beyond_self_training(self):
        # Positive control for the TRANSFER mechanism (not for peers
        # having something worth transferring -- that is the E4
        # experiment's question). An analytic teacher strips label
        # noise the matched control must fit; transfer must win.
        import random
        from brainos.ecology.seasons import g1, g2, interact
        f, store, _, _ = rig()
        from brainos.ecology.seasons import Seasons
        s = Seasons(n_train=120, n_qual=60, noise=0.05)
        tr, _ = s.train_block("stationary", 12)
        rng = random.Random(1)
        noisy = [(x, t + rng.gauss(0, 0.8)) for x, t in tr]
        _, probe = s.train_block("stationary", 11)
        f.by_id["n0"].predict = lambda x: (
            g1(x[0], x[1]) + g2(x[2], x[3]) + interact(*x))
        student = f.by_id["n1"]
        base = student.evaluate(probe)["mse"]
        verdict = f.teach("n1", noisy, probe, teacher_id="n0",
                          alpha=0.9, epochs=10)
        self.assertEqual(verdict, "taught")
        self.assertLess(student.evaluate(probe)["mse"], base)
        kinds = {r["kind"] for r in self._events(store)}
        self.assertIn("taught", kinds)
        store.close()

    def test_symmetric_training_shows_no_transfer(self):
        # Both nets fully trained on the same data: nothing to transfer.
        # The verdict must be control or held -- never taught.
        f, store, train, probe = rig()
        for n in f.nets:
            n.train(train, 20, 0.05)
        verdict = f.teach("n1", train, probe, teacher_id="n0")
        self.assertIn(verdict, ("control", "held"))
        store.close()

    def test_teach_needs_permit(self):
        # A "taught" verdict must be preceded by an operation-bound
        # teach permit check; a wrong-operation token never suffices.
        import random
        from brainos.kernel.authority import Scope
        from brainos.kernel.contracts import Refused
        from brainos.ecology.seasons import g1, g2, interact, Seasons
        f, store, _, _ = rig()
        s = Seasons(n_train=120, n_qual=60, noise=0.05)
        tr, _ = s.train_block("stationary", 12)
        rng = random.Random(1)
        noisy = [(x, t + rng.gauss(0, 0.8)) for x, t in tr]
        _, probe = s.train_block("stationary", 11)
        f.by_id["n0"].predict = lambda x: (
            g1(x[0], x[1]) + g2(x[2], x[3]) + interact(*x))
        auth = f.authority
        seen = []
        orig = auth.check

        def check(tok, principal, kind, target, op):
            seen.append((kind, target, op))
            return orig(tok, principal, kind, target, op)

        auth.check = check
        try:
            verdict = f.teach("n1", noisy, probe, teacher_id="n0",
                              alpha=0.9, epochs=10)
        finally:
            auth.check = orig
        if verdict == "taught":
            self.assertIn(("lifecycle", "n1", "teach"), seen)
        bad = auth.issue(Scope("lifecycle", "n0", "operator", "promote"))
        with self.assertRaises(Refused):
            auth.check(bad, "operator", "lifecycle", "n0", "teach")
        store.close()

    def test_teach_refuses_bankrupt_budget(self):
        f, store, train, probe = rig(flops=10)
        v = f.teach("n1", train, probe, teacher_id="n0")
        self.assertEqual(v, "skipped")
        store.close()

    def test_no_self_teaching(self):
        from brainos.kernel.contracts import Refused
        f, store, train, probe = rig()
        with self.assertRaises(Refused):
            f.teach("n1", train, probe, teacher_id="n1")
        store.close()

    def _events(self, store):
        import json
        return [json.loads(b) for (b,) in
                store.db.execute("SELECT body FROM events").fetchall()]


if __name__ == "__main__":
    unittest.main()
