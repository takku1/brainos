"""Recovery from arbitrary interruption (doc 124, doc 121 package 1).

Kernel: the undo-to-cut log keeps the first image per record, rewinds
everything but money, settles money forward and never removes history.
Engine: a crash at any write after a recovery cut recovers to a store whose
records equal the cut's, with spend kept, reserves not refilled, the clock
monotonic and a deterministic continuation. One drill uses real process
exits (``os._exit``) on both sides of a commit, as ADR 0011 requires.
"""
import contextlib
import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))
sys.path.insert(0, str(ROOT / "src"))

import observatory_server as O  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402
from brainos.kernel.recovery import RecoveryLog  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402
from brainos.kernel.authority import Authority  # noqa: E402

MONEY = ("budget", "holding")


class Crash(BaseException):
    """Escapes every ``except Exception``; Store rolls back the open
    transaction, as a dead process loses its uncommitted work."""


def _records(store, exclude=MONEY):
    return {(k, i): c for k, i, c in store.db.execute(
        "SELECT kind, id, checksum FROM records WHERE kind NOT IN (?, ?)",
        exclude)}


class RecoveryLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "k.db")
        self.budgets = Budgets(self.store)
        self.log = RecoveryLog(self.store)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def _put(self, kind, key, rec):
        with self.store.transaction():
            self.store.put(kind, key, rec)

    def test_unarmed_before_first_cut(self):
        self._put("cell", "a", {"v": 1})
        self.assertEqual(self.log.tail(), None)
        n = self.store.db.execute("SELECT COUNT(*) FROM recovery_undo").fetchone()[0]
        self.assertEqual(n, 0)

    def test_first_image_wins_under_insert_or_replace(self):
        self._put("cell", "a", {"v": 1})
        self.log.commit_cut("{}", {})
        for v in (2, 3, 4):     # Store.put is INSERT OR REPLACE
            self._put("cell", "a", {"v": v})
        self.log.recover(self.budgets)
        self.assertEqual(self.store.get("cell", "a"), {"v": 1})

    def test_created_removed_and_deleted_restored(self):
        self._put("cell", "keep", {"v": 1})
        self._put("permit", "p", {"expires": 1})
        self.log.commit_cut("{}", {})
        self._put("cell", "new", {"v": 9})
        self.store.delete("cell", "keep")
        with self.store.transaction():  # bulk SQL delete, as Authority.reclaim
            self.store.db.execute("DELETE FROM records WHERE kind='permit'")
        report = self.log.recover(self.budgets)
        self.assertEqual(self.store.get("cell", "keep"), {"v": 1})
        self.assertEqual(self.store.get("permit", "p"), {"expires": 1})
        with self.assertRaises(Refused):
            self.store.get("cell", "new")
        self.assertEqual((report["rewound"], report["removed"]), (2, 1))

    def test_money_moves_forward_metadata_back(self):
        pool = self.budgets.create("operator", {"flops": 100})
        self.log.commit_cut("{}", {})
        h = self.budgets.hold(pool, "operator", {"flops": 10})
        self.budgets.charge(h, {"flops": 10})         # spend after the cut
        self.budgets.fund(pool, "operator", {"flops": 5})   # income after it
        open_hold = self.budgets.hold(pool, "operator", {"flops": 7})
        self.budgets.start(open_hold)                 # lost work that began
        never_began = self.budgets.hold(pool, "operator", {"flops": 4})
        child = self.budgets.carve(pool, "operator", {"flops": 20})
        with self.store.transaction():                # an orphan sweep
            rec = self.store.get("budget", pool)
            rec["retired"] = True
            self.store.put("budget", pool, rec)
        report = self.log.recover(self.budgets)
        rec = self.store.get("budget", pool)
        self.assertEqual(rec["spent"], {"flops": 17})   # 10 + settled 7
        self.assertEqual(rec["capacity"], {"flops": 105})
        self.assertEqual(rec["available"], {"flops": 68})
        self.assertFalse(rec.get("retired"))          # metadata rewound
        self.assertEqual(self.store.get("holding", open_hold)["state"], "SPENT")
        # ADR 0021: a reservation whose work never began is released, not spent.
        self.assertEqual(self.store.get("holding", never_began)["state"], "RELEASED")
        self.assertTrue(self.store.get("budget", child)["retired"])
        self.assertEqual(report["retired_budgets"], [child])
        self.assertEqual({s["holding"]: s["charged"] for s in report["settled_holdings"]},
                         {open_hold: {"flops": 7}, never_began: {}})
        self.assertTrue(self.budgets.audit(pool)["balanced"])
        self.assertEqual(self.store.find("holding", state="HELD"), [])

    def test_history_is_never_removed(self):
        self.log.commit_cut("{}", {})
        for i in range(5):
            self.store.event("work", i=i)
        head = self.store.event_count()
        report = self.log.recover(self.budgets)
        self.assertEqual(self.store.event_count(), head + 1)
        self.assertEqual(report["abandoned_events"], 5)
        self.store.verify(full=True)

    def test_progress_is_never_rewound(self):
        self.log.commit_cut("{}", {})
        self.log.note_progress({"step": 4, "clock": 9.0})
        self.log.recover(self.budgets)
        self.assertEqual(self.log.progress(), {"step": 4, "clock": 9.0})

    def test_failed_cut_keeps_previous_cut_and_log(self):
        self.log.commit_cut('{"n": 1}', {"n": 1})
        self._put("cell", "a", {"v": 1})
        real = Store._event_tx

        def fail(store, kind, **fields):
            if kind == "recovery-cut":
                raise Crash()
            return real(store, kind, **fields)
        with patch.object(Store, "_event_tx", fail):
            with self.assertRaises(Crash):
                self.log.commit_cut('{"n": 2}', {"n": 2})
        self.assertEqual(self.log.load()[1], '{"n": 1}')
        self.assertEqual(self.log.tail()["records"], 1)

    def test_failed_recovery_changes_nothing(self):
        pool = self.budgets.create("operator", {"flops": 100})
        self._put("cell", "a", {"v": 1})
        self.log.commit_cut("{}", {})
        self._put("cell", "a", {"v": 2})
        self.budgets.start(self.budgets.hold(pool, "operator", {"flops": 7}))
        with patch.object(Budgets, "charge", side_effect=Crash()):
            with self.assertRaises(Crash):
                self.log.recover(self.budgets)
        self.assertEqual(self.store.get("cell", "a"), {"v": 2})
        self.assertEqual(self.log.tail()["records"], 3)   # cell, hold, pool
        self.log.recover(self.budgets)                 # and it is repeatable
        self.assertEqual(self.store.get("cell", "a"), {"v": 1})

    def test_load_refuses_tampered_or_unanchored_payload(self):
        self.log.commit_cut('{"a": 1}', {})
        with self.store.transaction():
            self.store.db.execute(
                "UPDATE recovery_cut SET payload = '{\"a\": 2}'")
        with self.assertRaises(Refused):
            self.log.load()
        with self.store.transaction():
            sha = self.store.db.execute(
                "SELECT sha256 FROM recovery_cut").fetchone()[0]
            self.store.db.execute(
                "UPDATE recovery_cut SET sha256 = ?, payload = ?",
                (hashlib.sha256(b'{"a": 2}').hexdigest(), '{"a": 2}'))
        self.assertNotEqual(sha, self.log.cut()["sha256"])
        with self.assertRaises(Refused):    # hash not the one journaled
            self.log.load()

    def test_install_refused_inside_a_transaction(self):
        other = Store(Path(self.tmp.name) / "k2.db")
        try:
            with other.transaction():
                with self.assertRaises(Refused):
                    RecoveryLog(other)
        finally:
            other.close()

    def test_rewound_permit_refused_after_epoch_kept(self):
        auth = Authority(self.store, clock=lambda: 1.0)
        self.log.commit_cut("{}", {})
        from brainos.kernel.authority import Scope
        token = auth.issue(Scope("task", "t", "operator", "op"))
        self.log.recover(self.budgets)
        with self.assertRaises(Refused):      # the lost work's permit is gone
            auth.check(token, "operator", "task", "t", "op")


def _fingerprint(e):
    f = e.forest
    return {
        "cycle": f.cycle,
        "nets": {n.id: hashlib.sha256(json.dumps(
            n.snapshot(), sort_keys=True, default=str).encode()).hexdigest()
            for n in f.nets},
        "edges": sorted((k, v.state, v.version, round(v.w, 12))
                        for k, v in f.edges.items()),
        "probe": {k: (round(v, 12) if v == v else None)
                  for k, v in f.probe.items()},
        "reserves": e.treasury.reserves(),
        "clock": e._rt_clock,
    }


class EngineRecoveryTest(unittest.TestCase):
    CUT = 12

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _engine(self, root, **kw):
        with patch.multiple(O, WORK=root, DB_PATH=root / "live.db",
                            CKPT_DIR=root / "ck"):
            e = O.Engine(**dict(dict(nets=1, env_name="cyber",
                                     edge_mode="dynamic"), **kw))
        e.running = True
        return e

    def _crash_after_cut(self, root, kill_put, extra=2):
        """Run to the cut, a few more cycles, then die at the kill_put-th
        main-thread record write. Returns (cut records, cut meta, the
        progress mark the dead run left)."""
        e = self._engine(root)
        try:
            for _ in range(self.CUT):
                e.advance()
            e.recovery.commit()
            cut_records = _records(e.store)
            for _ in range(extra):
                e.advance()
            count = [0]
            real = Store.put
            main = threading.main_thread()

            def put(store, *a):
                if threading.current_thread() is main:
                    count[0] += 1
                    if count[0] == kill_put:
                        raise Crash()
                return real(store, *a)
            with patch.object(Store, "put", put):
                with self.assertRaises(Crash):
                    for _ in range(50):
                        e.advance()
            return cut_records, e.recovery.cut()["meta"], e.recovery.log.progress()
        finally:
            e.store.close()

    def _ledger(self, e):
        return {r["id"]: r for r in e.store.find("budget")}

    def test_crash_at_any_write_recovers_a_consistent_organism(self):
        for kill_put in (1, 40, 333):
            with self.subTest(kill_put=kill_put):
                run = self.root / ("run%d" % kill_put)
                cut_records, meta, prog = self._crash_after_cut(run, kill_put)
                copy = run.with_name(run.name + "-copy")
                shutil.copytree(run, copy)
                prints = []
                for where in (run, copy):
                    e = self._engine(where)
                    try:
                        before = self._ledger(e)
                        report = e.recovery.rewind()
                        # Common cut: every non-money record is the cut's.
                        self.assertEqual(_records(e.store), cut_records)
                        e.recovery.restore_cut()
                        settled, released = {}, {}
                        for s in report["settled_holdings"]:
                            for into, amount in ((settled, s["charged"]),
                                                 (released, s["released"])):
                                for k, v in amount.items():
                                    into[(s["budget"], k)] = into.get(
                                        (s["budget"], k), 0) + v
                        for bid, rec in before.items():
                            now = e.store.get("budget", bid)
                            # Spend stays spent; only never-started reservations
                            # return (ADR 0021).
                            self.assertEqual(now["available"], {
                                k: v + released.get((bid, k), 0)
                                for k, v in rec["available"].items()})
                            self.assertEqual(now["capacity"], rec["capacity"])
                            self.assertEqual(now["spent"], {
                                k: v + settled.get((bid, k), 0)
                                for k, v in rec["spent"].items()})
                        self.assertEqual(e.store.find("holding", state="HELD"), [])
                        self.assertIn(e.budget_id, meta["budget_ids"])
                        self.assertIn(e.runtime.budget_id, meta["budget_ids"])
                        self.assertEqual(e.forest.cycle, meta["cycle"])
                        self.assertEqual(e._rt_clock, max(meta["clock"],
                                                          prog["clock"] + 1.0))
                        self.assertGreaterEqual(e._rt_clock, meta["clock"])
                        out = []
                        for _ in range(4):
                            e.advance()
                            self.assertTrue(e.treasury.audit()["balanced"])
                            out.append(_fingerprint(e))
                        steps = [json.loads(b)["step"] for (b,) in e.store.db.execute(
                            "SELECT body FROM events WHERE body LIKE"
                            " '%\"operator-sunlight\"%'")]
                        self.assertEqual(len(steps), len(set(steps)))
                        e.store.verify(full=True)
                        prints.append(out)
                    finally:
                        e.store.close()
                self.assertEqual(prints[0], prints[1])   # deterministic

    def test_empty_tail_recovery_equals_uninterrupted_run(self):
        horizon = 5
        a = self._engine(self.root / "a")
        try:
            for _ in range(self.CUT):
                a.advance()
            a.recovery.commit()
        finally:
            a.store.close()       # abandoned right after the cut committed
        r = self._engine(self.root / "ref")
        try:
            for _ in range(self.CUT):
                r.advance()
            want = []
            for _ in range(horizon):
                r.advance()
                want.append(_fingerprint(r))
        finally:
            r.store.close()
        b = self._engine(self.root / "a")
        try:
            b.recovery.recover()
            got = []
            for _ in range(horizon):
                b.advance()
                got.append(_fingerprint(b))
        finally:
            b.store.close()
        self.assertEqual(len(got), horizon)
        self.assertEqual(got, want)

    def test_reexecuted_steps_are_not_funded_twice(self):
        cut_records, meta, prog = self._crash_after_cut(self.root / "r", 50,
                                                        extra=3)
        e = self._engine(self.root / "r")
        try:
            e.recovery.recover()
            for _ in range(5):
                e.advance()
            kinds = {}
            for (b,) in e.store.db.execute(
                    "SELECT body FROM events WHERE body LIKE '%operator-sunlight%'"):
                ev = json.loads(b)
                if ev.get("step") is not None:
                    kinds.setdefault(ev["kind"], []).append(ev["step"])
            lost = range(meta["steps"], prog["income_through"] + 1)
            self.assertEqual(sorted(kinds["operator-sunlight-withheld"]),
                             list(lost))
            funded = kinds["operator-sunlight"]
            self.assertEqual(len(funded), len(set(funded)))
        finally:
            e.store.close()

    def test_named_json_checkpoint_still_restores_and_is_funded(self):
        e = self._engine(self.root / "j")
        try:
            for _ in range(6):
                e.advance()
            e._save_checkpoint("named")
            for _ in range(3):
                e.advance()
            clock = e._rt_clock
            e._restore_checkpoint("named")
            self.assertEqual(e.forest.cycle, 6)
            self.assertGreaterEqual(e._rt_clock, clock)   # never backward
            seq = e.store.event_count()
            e.advance()
            kinds = [json.loads(b)["kind"] for (b,) in e.store.db.execute(
                "SELECT body FROM events WHERE seq > ?", (seq,))]
            self.assertNotIn("operator-sunlight-withheld", kinds)
        finally:
            e.store.close()


class RealProcessDrillTest(unittest.TestCase):
    """os._exit inside an uncommitted transaction and right after a COMMIT."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "recovery_drill", ROOT / "tools" / "recovery_drill.py")
        cls.drill = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.drill)

    def test_kills_on_both_sides_of_a_commit(self):
        d = self.drill
        # The drill points the server module at its own work dirs.
        keep = patch.multiple(O, WORK=O.WORK, DB_PATH=O.DB_PATH,
                              CKPT_DIR=O.CKPT_DIR)
        keep.start()
        self.addCleanup(keep.stop)
        for mode, kill_at in (("put", 330), ("commit", 280), ("cut", 2)):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                run = Path(tmp) / "run"
                rc, _ = d._spawn(run, "live", 14, 5, mode, kill_at)
                self.assertEqual(rc, d.KILLED)
                pre = d._ledger(run)
                copy = Path(tmp) / "copy"
                shutil.copytree(run, copy)
                fails, facts, a = d._check_recovery(run, "live", pre, 3, True)
                fails2, _, b = d._check_recovery(copy, "live", pre, 3, False)
                self.assertEqual(fails, [])
                self.assertEqual(fails2, [])
                self.assertEqual(facts["I7"], "checked")
                self.assertEqual(a, b)


class LoopWiringTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.config = patch.multiple(O, WORK=root, DB_PATH=root / "live.db",
                                     CKPT_DIR=root / "ck")
        self.config.start()
        self.e = O.Engine(nets=1, env_name="cyber", edge_mode="dynamic")

    def tearDown(self):
        self.e.store.close()
        self.config.stop()
        self.tmp.cleanup()

    def test_startup_recovers_from_the_in_store_cut(self):
        self.e.recovery.commit()
        with patch.object(O, "Engine", return_value=self.e), \
                patch.object(O, "ThreadingHTTPServer") as server, \
                patch.object(O.sys, "argv", ["observatory_server.py"]), \
                patch.object(O, "run_loop"), \
                patch.object(self.e.recovery, "recover",
                             wraps=self.e.recovery.recover) as recover, \
                contextlib.redirect_stdout(None):
            server.return_value.serve_forever.side_effect = KeyboardInterrupt
            O.main()
        recover.assert_called_once()


if __name__ == "__main__":
    unittest.main()
