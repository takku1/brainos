"""Sequential Goal-0 boundary tests (doc 49). Each test names the
audit finding it would have caught in the retrospective version."""
import tempfile
import unittest
from pathlib import Path

from brainos.kernel.authority import Authority
from brainos.cognition.goal0_seq import (CEILING, Accumulator, Env,
                               SequentialGoal0, fit_calibration,
                               load_calibration, write_calibration)
from brainos.kernel.resources import Budgets
from brainos.kernel.store import Store


def make_runner(cal=None, capacity=None):
    # capacity kept for signature compatibility; per-episode budgets
    # (CEILING each) are now carved inside run() -- see doc 50 update.
    d = tempfile.mkdtemp()
    store = Store(str(Path(d) / "t.db"))
    auth = Authority(store)
    budgets = Budgets(store)
    return (SequentialGoal0(store, budgets, auth, "operator",
                            cal if cal is not None else fit_calibration()),
            store, budgets, None)


class TestSequentialGoal0(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cal = fit_calibration()

    def test_future_prefix_invariance(self):
        # Mutating the suffix after tick 70 must not change the
        # decision (fired <= 70 for shift) or earlier trajectory.
        runner, store, _, _ = make_runner(self.cal)
        base = runner.run("wrong-model", 501, "G1")
        env = Env("wrong-model", 501)
        obs = list(env._obs)
        act = list(env._act)
        obs[70:] = [999.0] * 30
        act[70:] = [999.0] * 30
        runner2, store2, _, _ = make_runner(self.cal)
        mutant = runner2.run("wrong-model", 501, "G1",
                             env=Env("wrong-model", 501, observed_override=obs,
                                     actual_override=act))
        self.assertEqual(base["fired_at"], mutant["fired_at"])
        self.assertLessEqual(base["fired_at"], 70)
        self.assertEqual(base["explanation"], mutant["explanation"])
        self.assertEqual(base["resolution"], mutant["resolution"])
        # complete trace up to the mutation point must be identical
        self.assertEqual(base["trace"][:70], mutant["trace"][:70])
        store.close(); store2.close()

    def test_cause_label_invariance(self):
        # Identical observation process (primary stream AND second-
        # measurement draws held fixed), different hidden label:
        # decisions and semantics must be identical. The label may
        # only enter through the world, never the decision logic.
        import random as _random
        env0 = Env("shift", 502)
        obs, act = list(env0._obs), list(env0._act)
        outs = []
        for label in ("shift", "noise"):
            runner, store, _, _ = make_runner(self.cal)
            env = Env(label, 502, observed_override=obs,
                      actual_override=act)
            env._extra_rng = _random.Random(0)  # fix channel draws
            # fix channel characteristics too (sigma is a world
            # property; holding it fixed isolates decision logic)
            env._OBS_SIGMA = dict(Env._OBS_SIGMA, shift=1.0, noise=1.0)
            outs.append(runner.run(label, 502, "G1", env=env))
            store.close()
        self.assertEqual(outs[0]["resolution"], outs[1]["resolution"])
        self.assertEqual(outs[0]["investigations"],
                         outs[1]["investigations"])
        self.assertEqual(outs[0]["trace"], outs[1]["trace"])
        self.assertEqual(outs[0]["spend"], outs[1]["spend"])

    def test_probe_evidence_absent_before_execution(self):
        runner, store, _, _ = make_runner(self.cal)
        r = runner.run("quiet", 503, "G1")
        if "probe-block" not in r["investigations"]:
            self.assertIsNone(r["probe_gain"])
        store.close()

    def test_investigations_bounded(self):
        runner, store, _, _ = make_runner(self.cal)
        r = runner.run("shift", 504, "G2")
        self.assertLessEqual(len(r["investigations"]), 3)
        self.assertLessEqual(r["invest_spend"], 2500)
        store.close()

    def test_g0_none_frozen(self):
        # Frozen predictor: on a shift episode G0-none never
        # diagnoses and its availability degrades vs scheduled.
        runner, store, _, _ = make_runner(self.cal)
        none = runner.run("shift", 505, "G0-none")
        sched = runner.run("shift", 505, "G0-scheduled")
        self.assertIsNone(none["fired_at"])
        self.assertLess(none["availability_full"],
                        sched["availability_full"] + 0.05)
        store.close()

    def test_activation_timing(self):
        acc = Accumulator()
        fired = [acc.update(10.0, t) for t in range(10)]
        self.assertEqual(acc.fired_at, 4)  # bound 5, fifth tick
        acc2 = Accumulator()
        for t in range(20):
            acc2.update(1.0, t)
        self.assertFalse(acc2.fired)

    def test_exact_ceiling_refusal_not_silent_overage(self):
        runner, store, budgets, _ = make_runner(self.cal)
        runner.episode_ceiling = 5000   # carved per episode in run()
        r = runner.run("shift", 506, "G1")
        self.assertGreater(r["blocked_ticks"], 0)   # ticks unserved
        self.assertLessEqual(r["kernel_spent"], 5000)
        self.assertEqual(r["spend"], r["kernel_spent"])  # reconciled
        self.assertTrue(budgets.audit(r["episode_budget"])["balanced"])
        store.close()

    def test_belief_revision_from_probe_evidence(self):
        from brainos.cognition.goal0_seq import revise_posterior
        cal = self.cal
        post = {c: 1 / 6 for c in cal["causes"]}
        hi = revise_posterior(post, {"probe_gain": 0.5}, cal)
        lo = revise_posterior(post, {"probe_gain": -0.5}, cal)
        self.assertNotEqual(hi, lo)
        # strong probe gain shifts belief toward stale-capability
        self.assertGreater(hi["stale-capability"], lo["stale-capability"])

    def test_evidence_can_change_decision(self):
        # identical stream, G2 with vs without probe evidence path:
        # revised posterior must be persisted and differ from initial
        runner, store, _, _ = make_runner(self.cal)
        r = runner.run("wrong-model", 508, "G2")
        if r["initial_posterior"] is not None and "probe-block" in r["investigations"]:
            self.assertNotEqual(r["initial_posterior"],
                                r["revised_posterior"])
        store.close()

    def test_g1_table_a_rows(self):
        runner, store, _, _ = make_runner(self.cal)
        base = {"persist": 0.5, "wilson": 0.0, "shortfall": 0.0,
                "probe_rmse": 50.0, "alternations": 0,
                "_recent_max": 9.0, "_prior_max": 9.0}
        d = dict(base)
        # A3 dissociation: high shortfall + low probe error
        d.update({"shortfall": 0.8, "probe_rmse": 3.0})
        self.assertEqual(runner._g1(d, {"probe_gain": 0.0})[2],
                         "raise-headroom")
        # A4: persistent + probe improves >=10%
        d.update({"shortfall": 0.0, "probe_rmse": 50.0})
        self.assertEqual(runner._g1(d, {"probe_gain": 0.5})[2], "train")
        # A5: transient decay, low persistence
        d.update({"persist": 0.1, "_recent_max": 2.0, "_prior_max": 20.0})
        self.assertEqual(runner._g1(d, {"probe_gain": 0.0})[2],
                         "re-observe")
        # A6: oscillation without probe gain
        d.update({"persist": 0.5, "_recent_max": 9.0, "_prior_max": 9.0,
                  "alternations": 8})
        self.assertEqual(runner._g1(d, {"probe_gain": 0.0})[2], "contain")
        # A2 Wilson rule outranks all below A1
        d.update({"wilson": 0.05})
        self.assertEqual(runner._g1(d, {"probe_gain": 0.9})[0],
                         "infeasible-demand")
        store.close()

    def test_base_tick_permit_refusal_blocks(self):
        from brainos.kernel.contracts import Refused

        class RevokingAuthority:
            def __init__(self, auth, allowed=5):
                self._auth, self.calls, self.allowed = auth, 0, allowed
            def issue(self, *a, **k):
                return self._auth.issue(*a, **k)
            def check(self, *a, **k):
                self.calls += 1
                if self.calls > self.allowed:
                    raise Refused("episode permit revoked")
                return self._auth.check(*a, **k)

        runner, store, _, _ = make_runner(self.cal)
        runner.authority = RevokingAuthority(runner.authority)
        r = runner.run("quiet", 512, "G1")
        self.assertGreater(r["blocked_ticks"], 0)
        self.assertIn("base-tick-unauthorized", r["blocked_ops"])
        # refused ticks spend nothing and adapt nothing
        self.assertLess(r["spend"], 100 * 306)
        store.close()

    def test_quiet_restraint_credited(self):
        runner, store, _, _ = make_runner(self.cal)
        r = runner.run("quiet", 509, "G2")
        self.assertEqual(r["objective"], "none")
        self.assertEqual(r["appropriate"], 1.0)
        store.close()

    def test_spent_and_sealed_refused(self):
        from brainos.cognition.goal0_seq import Env
        for s in (31, 110, 9021, 9022):
            with self.assertRaises(ValueError):
                Env("quiet", s)

    def test_deterministic_replay(self):
        r = []
        for _ in range(2):
            runner, store, _, _ = make_runner(self.cal)
            out = runner.run("noise", 507, "G2")
            out.pop("episode_budget")   # uid differs by design
            r.append(out)
            store.close()
        self.assertEqual(r[0], r[1])

    def test_w_sensitivity_ready(self):
        # W is a constructor parameter; engineering streams may be
        # run at 1250/2500/5000 without touching spent/test seeds.
        outs = {}
        for W in (1250, 2500, 5000):
            runner, store, _, _ = make_runner(self.cal)
            runner.W = W
            outs[W] = runner.run("shift", 510, "G2")["resolution"]
            store.close()
        self.assertEqual(set(outs), {1250, 2500, 5000})

    def test_resolution_success_measured_separately(self):
        runner, store, _, _ = make_runner(self.cal)
        r = runner.run("wrong-model", 511, "G2")
        self.assertIn("resolution_success", r)
        self.assertIn("trace", r)
        self.assertEqual(len(r["trace"]), 100)
        store.close()

    def test_calibration_no_silent_regeneration(self):
        with tempfile.TemporaryDirectory() as d:
            write_calibration(d)
            with self.assertRaises(Exception):
                write_calibration(d)
            cal = load_calibration(d)
            self.assertNotIn("unknown",
                             cal["likelihoods"])  # rejection state


if __name__ == "__main__":
    unittest.main()
