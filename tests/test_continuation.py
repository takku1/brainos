"""Common-cut continuation and cross-owner retirement, on disposable databases."""

import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from brainos.app.continuation import (
    Continuation,
    LogicalClock,
    register_execution,
    register_forest,
    retire_population,
    spawn_population,
)
from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell
from brainos.ecology.edges import EdgeAdapter
from brainos.ecology.exchange import Exchange
from brainos.ecology.forest import Forest
from brainos.ecology.nets import TinyNet
from brainos.ecology.responsibility import ResponsibilityRouter
from brainos.kernel.contracts import Refused


def tick(state, params, messages):
    state["count"] = state.get("count", 0) + 1
    return state, [{"topic": "work", "value": state["count"]}]


def edge_factory(entry):
    e = EdgeAdapter(entry["id"], entry["source"], entry["target"], fixed=entry["fixed"])
    e.restore(entry["snapshot"])
    e.evidence = deepcopy(entry["snapshot"]["evidence"])
    return e


def build(path, config=None):
    clock = LogicalClock()
    rt = Runtime(
        path,
        clock=clock,
        **(
            {"resume_budget_id": config["budget"]}
            if config
            else {"capacity": {"ticks": 200, "flops": 10000}}
        ),
    )
    if config is None:
        bid = rt.budgets.create("operator", {"flops": 10**7})
        mid = rt.budgets.create("operator", {"flops": 10**7})
        config = {"budget": rt.budget_id, "forest": bid, "measure": mid}
    forest = Forest(
        rt.store,
        rt.authority,
        rt.budgets,
        config["forest"],
        "operator",
        n_nets=2,
        hidden=2,
        epochs_per_slot=1,
        measure_bid=config["measure"],
        clock=clock,
        edge_mode="none",
    )
    router = ResponsibilityRouter()
    exchange = Exchange(rt)
    activities = rt.open_activities({"work": lambda ctx: {"value": 1}})
    profile = Continuation(rt, "test-population-v1")
    register_execution(
        profile,
        clock,
        {"generic": lambda cid, s: Cell(cid, s["period"], tick)},
        edge_factory,
        durable_competence=True,
    )
    register_forest(profile, forest, router)
    profile.register(
        "environment", 1, lambda: vars(forest.seasons), lambda s: vars(forest.seasons).update(s)
    )
    profile.bind_jobs()
    return rt, clock, forest, router, exchange, activities, profile, config


class ContinuationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (
            self.rt,
            self.clock,
            self.forest,
            self.router,
            self.exchange,
            self.activities,
            self.profile,
            self.config,
        ) = build(self.root / "live.db")
        for cid in ("n0", "n1"):
            self.rt.scheduler.add_cell(Cell(cid, 1, tick))
            self.exchange.join(cid)
        self.rt.scheduler.sunlight.rng = random.Random(193)
        self.rt.scheduler.add_edge(EdgeAdapter("e01", "n0", "n1"))
        self.router.owners = {"work": ["n0"]}
        self.router.pending = [
            {
                "regime": "work",
                "prev": ["n1"],
                "new": ["n0"],
                "baseline": 0.2,
                "after": [],
                "cycle": 0,
                "op": "adopt",
            }
        ]
        a = self.activities
        a.intention("i", purpose="test", resolution="done")
        a.activity("a", "i")
        a.bind("b", "a", "n0")
        a.submit("j", "b", "work", cost={"ticks": 1})
        self.tokens = {
            "dorm_token": self.rt.permit("lifecycle", "n0", "dorm-cell"),
            "retire_token": self.rt.permit("lifecycle", "n0", "retire-cell"),
        }
        self.request = self.exchange.attach("n1").request("n0", "epistemic", {"question": 1})
        self.hold = self.rt.budgets.hold(self.rt.budget_id, "operator", {"ticks": 3})
        self.spawn_token = self.rt.permit("lifecycle", "n2", "spawn-cell")
        with self.profile.metadata_transition("initial"):
            pass

    def tearDown(self):
        self.rt.close()
        self.tmp.cleanup()

    def retire(self, fault=lambda point: None):
        retire_population(
            self.profile, self.forest, self.router, self.exchange, "n0", fault=fault, **self.tokens
        )

    def spawn(self, fault=lambda point: None):
        spawn_population(
            self.profile,
            self.forest,
            self.router,
            self.exchange,
            TinyNet("n2", 4, 2, 99),
            "n0",
            token=self.spawn_token,
            make_cell=lambda net: Cell(net.id, 1, tick),
            assignments=["work"],
            fault=fault,
        )

    def test_spawn_failure_at_each_owner_restores_parent_and_pending_work(self):
        for point in (
            "admission",
            "population",
            "attachment",
            "responsibility",
            "messages",
            "receipt",
        ):
            with self.subTest(point=point):
                before, head = self.profile._snapshot(), self.profile._head()

                def fail(actual, expected=point):
                    if actual == expected:
                        raise RuntimeError(expected)

                with self.assertRaisesRegex(RuntimeError, point):
                    self.spawn(fail)
                self.assertEqual(before, self.profile._snapshot())
                self.assertEqual(head, self.profile._head())
                self.assertIsNone(self.exchange._identity("n2"))

    def test_spawn_transfers_only_named_responsibility_and_preserves_parent(self):
        self.spawn()
        self.assertEqual(set(self.forest.by_id), {"n0", "n1", "n2"})
        self.assertEqual(set(self.rt.scheduler.cells), {"n0", "n1", "n2"})
        self.assertEqual(self.router.owners["work"], ["n2"])
        self.assertEqual(self.router.pending, [])
        self.assertTrue(self.exchange._identity("n2")["active"])
        self.assertEqual(self.activities._get("binding", "b")["status"], "ready")
        self.assertEqual(self.rt.store.get("lineage", "n2")["parent"], "n0")

    def test_failure_at_each_retirement_boundary_rolls_back_all_owners(self):
        for point in ("admission", "detach", "population", "responsibility", "messages", "receipt"):
            with self.subTest(point=point):
                before = self.profile._snapshot()
                records = self.rt.store.db.execute(
                    "SELECT * FROM records ORDER BY kind,id"
                ).fetchall()
                head = self.profile._head()

                def fail(actual, expected=point):
                    if actual == expected:
                        raise RuntimeError(expected)

                with self.assertRaisesRegex(RuntimeError, point):
                    self.retire(fail)
                self.assertEqual(before, self.profile._snapshot())
                self.assertEqual(head, self.profile._head())
                self.assertEqual(
                    records,
                    self.rt.store.db.execute("SELECT * FROM records ORDER BY kind,id").fetchall(),
                )

    def test_retirement_commits_without_ghosts_or_resetting_funds(self):
        before = self.rt.budgets.audit(self.rt.budget_id)
        self.retire()
        self.assertNotIn("n0", self.rt.scheduler.cells)
        self.assertNotIn("n0", self.forest.by_id)
        self.assertEqual(self.router.owners, {"work": ["n1"]})
        self.assertEqual(self.router.pending, [])
        self.assertFalse(self.exchange._identity("n0")["active"])
        self.assertEqual(self.exchange.attach("n1").awaiting(), [])
        self.assertEqual(self.activities._get("binding", "b")["status"], "invalidated")
        self.assertEqual(self.rt.budgets.audit(self.rt.budget_id), before)
        self.assertEqual(self.rt.store.get("cell", "n0")["state"], "retired")
        self.assertEqual(self.rt.store.get("archive", "n0")["id"], "n0")
        self.assertEqual(self.rt.store.get("population-archive", "n0")["principal"], "operator")
        self.assertEqual(self.rt.store.get("holding", self.hold)["state"], "HELD")
        self.profile.restore_committed()
        self.assertNotIn("n0", self.rt.scheduler.cells)

    def test_wrong_authority_rolls_back(self):
        self.tokens["retire_token"] = self.tokens["dorm_token"]
        before = self.profile._snapshot()
        with self.assertRaisesRegex(Refused, "scope"):
            self.retire()
        self.assertEqual(self.profile._snapshot(), before)

    def test_running_attempt_must_settle_before_retirement(self):
        with self.rt.store.transaction():
            self.rt.store.put("governed-job", "active", {"target": "n0", "status": "running"})
        with self.assertRaisesRegex(Refused, "must settle"):
            self.retire()
        self.assertIn("n0", self.rt.scheduler.cells)

    def test_last_neuron_removal_restores_prior_detach_and_bindings(self):
        self.forest.remove_net("n1")
        before = self.profile._snapshot()
        with self.assertRaisesRegex(Refused, "last net"):
            self.retire()
        self.assertEqual(self.profile._snapshot(), before)
        self.assertEqual(self.activities._get("binding", "b")["status"], "ready")

    def test_common_cut_continuation_matches_neural_scheduler_and_budget_state(self):
        self.clock.now = 2
        self.rt.scheduler.step(slots=1, cost_per_tick={"ticks": 1})
        self.forest.run_cycle(self.forest.seasons.schedule()[0], 53)
        cut = self.root / "cut"
        self.profile.capture(cut)
        frame = Continuation.inspect(cut)
        restored_path = self.root / "restored.db"
        shutil.copyfile(cut / "runtime.db", restored_path)
        rt, clock, forest, _, _, activities, profile, _ = build(restored_path, self.config)
        try:
            profile.restore_capture(frame)
            self.assertEqual(profile._snapshot(), self.profile._snapshot())
            self.assertEqual(activities.snapshot(), self.activities.snapshot())
            for cycle in range(3, 8):
                self.clock.now = clock.now = cycle
                left = self.rt.scheduler.step(slots=1, cost_per_tick={"ticks": 1})
                right = rt.scheduler.step(slots=1, cost_per_tick={"ticks": 1})
                self.assertEqual(left, right)
                regime = forest.seasons.schedule()[cycle % len(forest.seasons.schedule())]
                forest.run_cycle(regime, 100 + cycle)
                self.forest.run_cycle(regime, 100 + cycle)
                self.assertEqual(profile._snapshot(), self.profile._snapshot())
                for bid in (self.config["budget"], self.config["forest"], self.config["measure"]):
                    self.assertEqual(rt.store.get("budget", bid), self.rt.store.get("budget", bid))
                    self.assertTrue(rt.budgets.audit(bid)["balanced"])
        finally:
            rt.close()

    def test_capture_is_immutable_and_detects_mismatched_database(self):
        cut = self.root / "cut"
        self.profile.capture(cut)
        with self.assertRaisesRegex(Refused, "already exists"):
            self.profile.capture(cut)
        with open(cut / "runtime.db", "ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(Refused, "checksum"):
            Continuation.inspect(cut)

    def test_owner_set_schema_and_newer_ledger_are_refused(self):
        frame = self.rt.store.get("continuation", self.profile.profile)
        frame["owners"]["execution"]["schema"] = 2
        with self.assertRaisesRegex(Refused, "schema"):
            self.profile.restore_capture(frame)
        frame["owners"].pop("execution")
        with self.assertRaisesRegex(Refused, "owner set"):
            self.profile.restore_capture(frame)
        self.rt.store.event("later-work")
        with self.assertRaisesRegex(Refused, "advanced"):
            self.profile.restore_committed()

    def test_capture_failure_publishes_nothing(self):
        self.profile.register("bad", 1, lambda: float("nan"), lambda s: None)
        with self.assertRaises(ValueError):
            self.profile.capture(self.root / "cut")
        self.assertFalse((self.root / "cut").exists())
        self.assertEqual(list(self.root.glob(".cut-*")), [])

    def test_known_environment_owner_cannot_be_omitted(self):
        self.profile.owners.pop("environment")
        with self.assertRaisesRegex(Refused, "required owner"):
            self.profile.capture(self.root / "cut")

    def test_forest_with_an_independent_clock_is_refused(self):
        self.forest.clock = LogicalClock(100)
        with self.assertRaisesRegex(Refused, "governance owners"):
            register_forest(Continuation(self.rt, "wrong-clock"), self.forest, self.router)

    def test_paid_promotion_frame_uses_committed_competence_before_attachment(self):
        self.activities.handlers["work"] = lambda ctx: {"value": 1, "params": {"learned": 7}}
        self.rt.scheduler.step_jobs()
        self.rt.close()
        rt, _, _, _, _, a, profile, _ = build(self.root / "live.db", self.config)
        try:
            profile.restore_committed()
            self.assertEqual(rt.scheduler.cells["n0"].params, {"learned": 7})
            self.assertEqual(a._get("job", "j")["status"], "completed")
            self.assertEqual(rt.store.get("budget", rt.budget_id)["spent"]["ticks"], 1)
        finally:
            rt.close()

    def test_process_death_during_paid_job_settles_once_without_replay(self):
        config = self.root / "config.json"
        config.write_text(json.dumps(self.config))
        self.rt.close()
        script = (
            "import json,os,sys; from pathlib import Path; from tests.test_continuation import build; "
            "d=json.loads(Path(sys.argv[2]).read_text()); "
            "rt,c,f,r,e,a,p,_=build(sys.argv[1],d); p.restore_committed(); "
            "a.handlers['work']=lambda ctx: os._exit(75); rt.scheduler.step_jobs()"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(self.root / "live.db"), str(config)],
            capture_output=True,
            timeout=30,
            check=False,
            cwd=Path(__file__).resolve().parents[1],
        )
        self.assertEqual(result.returncode, 75, result.stderr.decode(errors="replace"))
        rt, _, _, _, _, a, profile, _ = build(self.root / "live.db", self.config)
        try:
            profile.restore_committed()
            a.handlers["work"] = lambda ctx: self.fail("interrupted job replayed")
            a.reconcile()
            self.assertEqual(a._get("job", "j")["status"], "unknown")
            self.assertEqual(rt.scheduler.step_jobs(), [])
            a.reconcile()
            self.assertEqual(rt.store.get("budget", rt.budget_id)["spent"]["ticks"], 1)
            self.assertEqual(rt.store.get("holding", self.hold)["state"], "HELD")
            self.assertTrue(rt.budgets.audit(rt.budget_id)["balanced"])
            profile.restore_committed()
        finally:
            rt.close()

    def test_process_death_before_commit_recovers_previous_frame(self):
        config = self.root / "config.json"
        config.write_text(json.dumps({"config": self.config, "tokens": self.tokens}))
        # Six actual process deaths inside SQLite transactions, not mocked exceptions.
        self.rt.close()
        script = (
            "import json,os,sys; from pathlib import Path; "
            "from tests.test_continuation import build; "
            "from brainos.app.continuation import retire_population; "
            "data=json.loads(Path(sys.argv[2]).read_text()); "
            "rt,c,f,r,e,a,p,_=build(sys.argv[1],data['config']); "
            "p.restore_committed(); "
            "retire_population(p,f,r,e,'n0',**data['tokens'],"
            "fault=lambda point: os._exit(73) if point==sys.argv[3] else None)"
        )
        for point in ("admission", "detach", "population", "responsibility", "messages", "receipt"):
            result = subprocess.run(
                [sys.executable, "-c", script, str(self.root / "live.db"), str(config), point],
                capture_output=True,
                timeout=30,
                check=False,
                cwd=Path(__file__).resolve().parents[1],
            )
            self.assertEqual(result.returncode, 73, result.stderr.decode(errors="replace"))
            rt, _, forest, router, exchange, activities, profile, _ = build(
                self.root / "live.db", self.config
            )
            try:
                profile.restore_committed()
                self.assertIn("n0", rt.scheduler.cells)
                self.assertIn("n0", forest.by_id)
                self.assertEqual(router.owners["work"], ["n0"])
                self.assertTrue(exchange._identity("n0")["active"])
                self.assertEqual(activities._get("binding", "b")["status"], "ready")
                rt.store.verify()
                self.assertTrue(rt.budgets.audit(rt.budget_id)["balanced"])
            finally:
                rt.close()

    def test_process_death_after_commit_restores_retired_membership(self):
        config = self.root / "config.json"
        config.write_text(json.dumps({"config": self.config, "tokens": self.tokens}))
        self.rt.close()
        script = (
            "import json,os,sys; from pathlib import Path; from tests.test_continuation import build; "
            "from brainos.app.continuation import retire_population; "
            "d=json.loads(Path(sys.argv[2]).read_text()); "
            "rt,c,f,r,e,a,p,_=build(sys.argv[1],d['config']); p.restore_committed(); "
            "retire_population(p,f,r,e,'n0',**d['tokens']); os._exit(74)"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(self.root / "live.db"), str(config)],
            capture_output=True,
            timeout=30,
            check=False,
            cwd=Path(__file__).resolve().parents[1],
        )
        self.assertEqual(result.returncode, 74, result.stderr.decode(errors="replace"))
        rt, _, forest, _, exchange, activities, profile, _ = build(
            self.root / "live.db", self.config
        )
        try:
            profile.restore_committed()
            self.assertNotIn("n0", rt.scheduler.cells)
            self.assertNotIn("n0", forest.by_id)
            self.assertFalse(exchange._identity("n0")["active"])
            self.assertEqual(activities._get("binding", "b")["status"], "invalidated")
            self.assertTrue(rt.budgets.audit(rt.budget_id)["balanced"])
        finally:
            rt.close()


if __name__ == "__main__":
    unittest.main()
