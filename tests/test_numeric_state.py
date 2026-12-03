"""Numerical-state regression suite: unknown vs diverged measurements.

Failing-first contract for the cycle-247 crash-loop repair:
- Unknown measurements (unevaluated nets, missing history) are None at
  every persistence/serialization boundary, never float("inf").
- Diverged candidates (non-finite held-probe losses) are rejected and
  rolled back; the journal only ever carries finite values.
- The trusted kernel keeps strict JSON (allow_nan=False) throughout.
- QUAL seeds are never touched: all seeds here are >= 1001.

Background: at cycle 247 a proposed edge's interface fit diverged,
consult losses came out inf, and the engine's own strict-JSON journal
rejected the event -- aborting run_cycle before the observatory ever
saw a snapshot. Sanitizing display output alone cannot fix that: the
guard must sit at candidate evaluation, and unknowns must be None
at every boundary the observatory owns.
"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))

DEMO_SEED = 1001


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-test-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


def make_forest(n_nets=3, seed=DEMO_SEED):
    from brainos.kernel.authority import Authority
    from brainos.ecology.forest import Forest
    from brainos.kernel.resources import Budgets
    from brainos.kernel.store import Store
    store = Store(str(Path(tempfile.mkdtemp()) / "num.db"))
    auth = Authority(store)
    bud = Budgets(store)
    bid = bud.create("operator", {"flops": 10 ** 9})
    f = Forest(store, auth, bud, bid, "operator", seed=seed,
               n_nets=n_nets, hidden=4, arm="F-E", edge_mode="learn")
    return f, store


def journal_bodies(store):
    rows = store.db.execute(
        "SELECT body FROM events ORDER BY seq").fetchall()
    return [json.loads(b) for (b,) in rows]  # strict parse: no Infinity


class DivergentCandidateTest(unittest.TestCase):
    def test_extreme_probe_losses_rejected_without_crash(self):
        """phase1 must reject (not journal, not crash on) non-finite
        held-probe losses: restore the candidate, mark it dormant with
        a finite reason, and let the cycle continue."""
        f, store = make_forest()
        train, probe = f.seasons.train_block("stationary", DEMO_SEED)
        xs = [x for x, _ in probe]
        # Finite predictions, astronomically large targets: squaring the
        # residual overflows to inf inside consult_loss -- the same shape
        # as the observed interface-fit divergence, via real engine math.
        extreme = [(x, 1e308) for x in xs]
        before = {e.id: e.snapshot() for e in f.edges.values()}
        try:
            f.phase1(train, extreme)  # must not raise
        finally:
            bodies = journal_bodies(store)  # strict journal must parse
        for e in f.edges.values():
            if e.id not in before:
                continue
            snap = before[e.id]
            self.assertEqual(e.state, "dormant")
            for k in ("a", "b", "w"):
                self.assertTrue(math.isfinite(getattr(e, k)),
                                f"{e.id}.{k} left non-finite")
                self.assertEqual(getattr(e, k), snap[k])
        kinds = [b["kind"] for b in bodies]
        self.assertIn("edge-divergent", kinds)
        for b in bodies:
            if b["kind"] == "edge-divergent":
                self.assertTrue(math.isfinite(b["flops"]))
                self.assertGreaterEqual(b["flops"], 0)
        store.close()

    def test_consult_loss_finite_on_finite_inputs(self):
        """Characterization: ordinary engine math stays finite."""
        f, store = make_forest()
        train, probe = f.seasons.train_block("stationary", DEMO_SEED)
        f.phase1(train, probe)
        for e in f.edges.values():
            for v in e.evidence.values():
                if v is not None:
                    self.assertTrue(math.isfinite(v))
        store.close()


class UnknownBoundaryTest(unittest.TestCase):
    def test_fresh_snapshot_serializes_with_unknown_mse(self):
        """Unevaluated nets are unknown (None), never inf, on every
        observatory response path."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=2, capacity=100000)
        try:
            snap = e.readouts.snapshot("stationary", [], {})
            raw = json.dumps(snap)  # strict: must not raise
            back = json.loads(raw)
            for n in back["nets"]:
                self.assertTrue(n["mse"] is None
                                or math.isfinite(n["mse"]))
        finally:
            e.store.close()

    def test_net_detail_unknowns_are_none(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=2, capacity=100000)
        try:
            d = e.readouts.net_detail("n0")
            json.dumps(d)
            self.assertTrue(d["mse"] is None or math.isfinite(d["mse"]))
        finally:
            e.store.close()


class LegacyCheckpointTest(unittest.TestCase):
    def test_infinity_checkpoint_restores_and_serializes(self):
        """A legacy checkpoint carrying bare Infinity tokens (written by
        pre-sanitize code) must restore to unknowns, not crash."""
        O = tmpwork()
        from observatory_server import Engine
        e = Engine(nets=2, capacity=100000)
        try:
            e.control("save", {"name": "legacy"})
            p = O.CKPT_DIR / "legacy.json"
            text = p.read_text(encoding="utf-8")
            import re
            poisoned, n = re.subn(r": -?\d+\.\d+", ": Infinity", text,
                                  count=1)
            self.assertEqual(n, 1)
            p.write_text(poisoned, encoding="utf-8")
            e.control("restore", {"name": "legacy"})
            snap = e.readouts.snapshot("stationary", [], {})
            json.dumps(snap)
        finally:
            e.store.close()


class RestoreQuarantineTest(unittest.TestCase):
    def test_nonfinite_weights_reinitialized_and_journaled(self):
        """A checkpoint carrying null/NaN weights (sanitized fallout of
        a past divergence) must not brick the next run: the destroyed
        entity is deterministically re-initialized, everything else is
        kept byte-for-byte, and the quarantine is journaled."""
        O = tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000)
        try:
            e.control("save", {"name": "q"})
            p = O.CKPT_DIR / "q.json"
            d = json.loads(p.read_text(encoding="utf-8"))
            eid = sorted(d["edges"])[0]
            d["edges"][eid]["a"] = None
            d["edges"][eid]["b"] = float("nan")
            expect_snap = dict(d["edges"][eid]["snap"])
            p.write_text(json.dumps(d), encoding="utf-8")
            kept = {nid: n.snapshot() for nid, n in
                    ((n.id, n) for n in e.forest.nets)}
            e.control("restore", {"name": "q"})
            ed = e.forest.edges[eid]
            for v in (ed.a, ed.b, ed.w):
                self.assertTrue(isinstance(v, float) and math.isfinite(v))
            self.assertEqual(ed.state, "dormant")
            # Last-known-good wins over day-zero init: the checkpoint's
            # own pre-training snapshot is restored, not fresh weights.
            self.assertEqual(
                (ed.a, ed.b, ed.w),
                (expect_snap["a"], expect_snap["b"], expect_snap["w"]))
            for n in e.forest.nets:
                self.assertEqual(n.snapshot(), kept[n.id])
            self.assertEqual(
                e.tally.gov_counts.get("operator-restore-quarantine"), 1)
            json.dumps(e.readouts.snapshot("stationary", [], {}))
            s = e.step_one()
            json.dumps(s)
        finally:
            e.store.close()

    def test_quarantine_falls_back_to_init_when_snap_poisoned(self):
        """No last-good state available: deterministic day-zero init."""
        O = tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000)
        try:
            e.control("save", {"name": "q2"})
            p = O.CKPT_DIR / "q2.json"
            d = json.loads(p.read_text(encoding="utf-8"))
            eid = sorted(d["edges"])[0]
            d["edges"][eid]["a"] = None
            d["edges"][eid]["snap"]["a"] = float("inf")
            d["edges"][eid]["snap"]["b"] = float("nan")
            d["edges"][eid]["snap"]["w"] = None
            p.write_text(json.dumps(d), encoding="utf-8")
            e.control("restore", {"name": "q2"})
            ed = e.forest.edges[eid]
            # Non-fixed edges re-init to the constructor defaults.
            self.assertEqual((ed.a, ed.b, ed.w), (1.0, 0.0, 0.0))
            self.assertEqual(ed.state, "dormant")
        finally:
            e.store.close()

    def test_joint_edge_quarantine_and_contribute(self):
        """Joint adapters participate in the same numeric contract:
        the bilinear head is quarantined too, and reported
        contributions come from contribute(), never w*m."""
        import math
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000)
        try:
            f = e.forest
            eid = sorted(f.edges)[0]
            ed = f.edges[eid]
            ed.joint, ed.n_in = True, 4
            ed.jv = [0.05, -0.03, 0.02, 0.01]
            ed.jb0 = 0.05
            ed.a, ed.b, ed.w = 1.0, 0.0, 0.5
            ed.state = "active"
            x = [0.5, -0.5, 0.25, 0.1]
            z = 0.3
            self.assertAlmostEqual(ed.contribute(x, ed.a * z + ed.b),
                                   ed._joint_eval(x, ed.a * z + ed.b))
            d = e.readouts.net_detail(ed.target)
            got = [m for m in d["in_messages"] if m["edge"] == eid][0]
            self.assertTrue(got["joint"])
            self.assertNotEqual(got["per_sample"][0]["c"], 0.0)
            # Poison the head in a checkpoint copy: quarantine must
            # re-init (preserving the joint interface kind) and stay
            # finite + journaled.
            e.control("save", {"name": "jq"})
            import observatory_server as O
            p = O.CKPT_DIR / "jq.json"
            dj = json.loads(p.read_text(encoding="utf-8"))
            dj["edges"][eid]["snap"]["jv"][0] = None
            p.write_text(json.dumps(dj), encoding="utf-8")
            e.control("restore", {"name": "jq"})
            ed2 = e.forest.edges[eid]
            self.assertTrue(getattr(ed2, "joint", False))
            self.assertTrue(all(math.isfinite(v) for v in ed2.jv))
            self.assertTrue(math.isfinite(ed2.jb0))
            self.assertEqual(ed2.state, "dormant")
            self.assertEqual(
                e.tally.gov_counts.get("operator-restore-quarantine"), 1)
        finally:
            e.store.close()

    def test_divergence_tally_waste_and_stability_block(self):
        """Divergent attempts are counted per edge/regime with their
        charged cost, and surfaced in one stability block."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=1000000)
        try:
            f = e.forest
            train, probe = f.seasons.train_block("stationary", 1001)
            extreme = [(x, 1e308) for x, _ in probe]
            e._current_regime = "stationary"  # what step_one sets
            f.run_custom_cycle(train, extreme, regime="stationary")
            # Explicitly commit instrumentation for this direct Forest step.
            e.tally.last_events = e.tally.tail()
            snap = e.readouts.snapshot("stationary", [], {})
            json.dumps(snap)  # must serialize despite the divergence
            self.assertTrue(sum(snap["stability"]["div_by_edge"].values())
                            > 0)
            self.assertGreater(snap["stability"]["div_waste_flops"], 0)
            self.assertIn("stationary",
                          snap["stability"]["div_by_regime"])
            self.assertIn("stability", snap)
            self.assertIn("quarantines", snap["stability"])
            self.assertTrue(all(
                math.isfinite(v) for v in
                snap["stability"]["div_by_edge"].values()))
        finally:
            e.store.close()


class StarvedBudgetTest(unittest.TestCase):
    def test_exhaustion_skips_without_overspend(self):
        """A starved population skips slots; the ledger never overspends
        and every snapshot still serializes."""
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=3, capacity=50000)
        try:
            for _ in range(10):
                e.step_one()
            rec = e.store.get("budget", e.budget_id)
            # Income funds the one live budget in place (Budgets.fund), so
            # cumulative spend may pass the initial 50k; it may never pass
            # what was issued, and reserves stay under the reserve cap.
            self.assertLessEqual(rec["spent"]["flops"], rec["capacity"]["flops"])
            self.assertLessEqual(rec["available"]["flops"], e.reserve_cap)
            self.assertTrue(e.budgets.audit(e.budget_id)["balanced"])
            json.dumps(e.readouts.snapshot("stationary", [], {}))
        finally:
            e.store.close()


class RestartRecoveryTest(unittest.TestCase):
    def test_save_restore_preserves_weights(self):
        tmpwork()
        from observatory_server import Engine
        e = Engine(nets=2, capacity=1000000)
        try:
            for _ in range(3):
                e.step_one()
            expect = {n.id: n.snapshot() for n in e.forest.nets}
            cyc = e.forest.cycle
            e.control("save", {"name": "rr"})
            for _ in range(2):
                e.step_one()
            e.control("restore", {"name": "rr"})
            self.assertEqual(e.forest.cycle, cyc)
            for n in e.forest.nets:
                self.assertEqual(n.snapshot(), expect[n.id])
        finally:
            e.store.close()


if __name__ == "__main__":
    unittest.main()
