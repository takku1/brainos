"""E2 dynamic topology: discovery, retirement, reactivation.

FIXED_GRAPH remains the experimental baseline for learned/fixed
modes; dynamic mode starts empty and discovers pairs. Retirement is
terminal (retire-then-propose is the redirect path).
"""
import unittest


def make_dynamic(n_nets=3, hidden=3, flops=10 ** 9, seed=5):
    import tempfile
    from pathlib import Path
    from brainos.kernel.authority import Authority
    from brainos.ecology.forest import Forest
    from brainos.kernel.resources import Budgets
    from brainos.kernel.store import Store
    store = Store(str(Path(tempfile.mkdtemp()) / "d.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": flops})
    f = Forest(store, auth, bud, bid, "operator", seed=seed,
               n_nets=n_nets, hidden=hidden, arm="F-E",
               edge_mode="dynamic")
    return f, store


def block(f, seed=11):
    from brainos.ecology.seasons import Seasons
    s = Seasons(n_train=60, n_qual=20)
    return s.train_block("stationary", seed)


class DiscoveryTest(unittest.TestCase):
    def test_starts_empty_and_discovers(self):
        f, store = make_dynamic()
        self.assertEqual(f.edges, {})
        train, probe = block(f)
        f.run_custom_cycle(train, probe)
        self.assertGreater(len(f.edges), 0)
        self.assertLessEqual(len(f.edges), 4)  # discovery bound
        store.close()

    def test_discovers_beyond_fixed_graph(self):
        from brainos.ecology.edges import FIXED_GRAPH
        f, store = make_dynamic()
        train, probe = block(f)
        f.run_custom_cycle(train, probe)
        f.run_custom_cycle(train, probe)
        fixed = {"en%d->n%d" % (s, j)
                 for j, srcs in FIXED_GRAPH(3).items() for s in srcs}
        novel = [eid for eid in f.edges if eid not in fixed]
        self.assertTrue(novel, "dynamic mode must try non-fixed pairs")
        # cascade stage 0: one summary event, not per-proposal spam
        kinds = [r["kind"] for r in self._events(store)]
        self.assertIn("edge-discovery", kinds)
        self.assertNotIn("edge-proposed", kinds)
        store.close()

    def test_fixed_modes_unaffected(self):
        import tempfile
        from pathlib import Path
        from brainos.kernel.authority import Authority
        from brainos.ecology.edges import FIXED_GRAPH
        from brainos.ecology.forest import Forest
        from brainos.kernel.resources import Budgets
        from brainos.kernel.store import Store
        store2 = Store(str(Path(tempfile.mkdtemp()) / "l.db"))
        auth = Authority(store2)
        bud = Budgets(store2)
        bid = bud.create("operator", {"flops": 10 ** 9})
        f2 = Forest(store2, auth, bud, bid, "operator", seed=5,
                    n_nets=3, hidden=3, arm="F-E", edge_mode="learned")
        fixed = {"en%d->n%d" % (s, j)
                 for j, srcs in FIXED_GRAPH(3).items() for s in srcs}
        self.assertEqual(set(f2.edges), fixed)
        self.assertEqual(f2._discovery, [])
        train, probe = block(f2)
        f2.run_custom_cycle(train, probe)
        # learned mode proposes nothing new, retires nothing
        self.assertEqual(set(f2.edges), fixed)
        kinds = [r["kind"] for r in self._events(store2)]
        self.assertNotIn("edge-proposed", kinds)
        self.assertNotIn("edge-retired", kinds)
        store2.close()

    def _events(self, store):
        import json
        return [json.loads(b) for (b,) in
                store.db.execute("SELECT body FROM events").fetchall()]


class RetirementTest(unittest.TestCase):
    def test_useless_edges_retire_after_streaks(self):
        from brainos.ecology.forest import RETIRE_STREAK
        f, store = make_dynamic()
        train, probe = block(f)
        f.run_custom_cycle(train, probe)  # proposals enter
        # freeze every receiver at perfection: no message can help
        for net in f.nets:
            net.w2 = [0.0] * net.n_hidden
            net.b2 = 0.0
        for _ in range(RETIRE_STREAK + 1):
            f.run_custom_cycle(train, probe)
        kinds = [r["kind"] for r in self._events(store)]
        self.assertIn("edge-retired", kinds)
        retired = [e for e in f.edges.values() if e.state == "retired"]
        self.assertTrue(retired)
        for e in retired:
            self.assertGreaterEqual(e.dormant_streak, RETIRE_STREAK)
        store.close()

    def test_retired_never_reproposed(self):
        from brainos.ecology.forest import RETIRE_STREAK
        f, store = make_dynamic()
        train, probe = block(f)
        for net in f.nets:
            net.w2 = [0.0] * net.n_hidden
            net.b2 = 0.0
        for _ in range(RETIRE_STREAK + 2):
            f.run_custom_cycle(train, probe)
        before = set(f.edges)
        f.run_custom_cycle(train, probe)
        self.assertEqual(set(f.edges), before)
        for eid in f._retired:
            self.assertEqual(f.edges[eid].state, "retired")
        store.close()

    def _events(self, store):
        import json
        return [json.loads(b) for (b,) in
                store.db.execute("SELECT body FROM events").fetchall()]


class LineageTest(unittest.TestCase):
    def test_history_for_returns_verdict_chain(self):
        f, store = make_dynamic()
        train, probe = block(f)
        for _ in range(3):
            f.run_custom_cycle(train, probe)
        eid = sorted(f.edges)[0]
        hist = f.history_for(eid)
        self.assertTrue(hist)
        kinds = {r["kind"] for r in hist}
        self.assertTrue(kinds <= {"edge-discovery", "edge-promoted",
                                  "edge-dormant", "edge-retained",
                                  "edge-demoted", "edge-divergent",
                                  "edge-retired", "edge-skipped-budget",
                                  "edge-proposed"})
        for r in hist:
            self.assertEqual(r.get("edge"), eid)
        # unknown entities have empty lineage, not an error
        self.assertEqual(f.history_for("enone->nnone"), [])
        store.close()


class ReactivationTest(unittest.TestCase):
    def test_dormant_edges_are_revaluated(self):
        f, store = make_dynamic()
        train, probe = block(f)
        f.run_custom_cycle(train, probe)
        dormant = [e for e in f.edges.values()
                   if e.state == "dormant"]
        self.assertTrue(dormant)
        first = {e.id: (e.evidence.get("true"),
                        e.evidence.get("baseline")) for e in dormant}
        train2, probe2 = block(f, seed=12)
        f.run_custom_cycle(train2, probe2)
        for e in f.edges.values():
            if e.id in first and e.state == "dormant":
                now = (e.evidence.get("true"),
                       e.evidence.get("baseline"))
                # fresh observations each block: re-gated, not cached
                self.assertNotEqual(now, first[e.id])
                break
        else:
            self.fail("no dormant edge survived to be re-gated")
        store.close()


if __name__ == "__main__":
    unittest.main()
