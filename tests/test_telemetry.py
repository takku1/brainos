"""Telemetry overhaul: collector, diagnostics, coverage, Goal-0 probe,
and HTTP endpoints. Live DB untouched (temp work dirs / temp stores)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import telemetry as T  # noqa: E402


def fake_snap(**over):
    snap = {"cycle": 10, "regime": "g1", "env": "seasons",
            "running": True, "fault": None, "fail_streak": 0,
            "nets": [{"id": "n1", "mse": 0.5, "flops": 100, "slots": 3,
                      "idle_cycles": 0, "status": "learning", "skips": 0,
                      "rho": 0.1, "gains": [0.2]},
                     {"id": "n2", "mse": None, "flops": 900, "slots": 0,
                      "idle_cycles": 20, "status": "starving", "skips": 2,
                      "rho": None, "gains": []}],
            "edges": [{"id": "e1", "state": "active", "w": 0.5}],
            "metrics": {"avg_mse": 0.5, "best_mse": 0.5,
                        "active_edges": 1, "deliveries": 4, "spent": 1000,
                        "compute_pct": 10.0, "diversity": 0.1,
                        "concentration": 0.82, "total_params": 50,
                        "measured_flops": 10},
            "resources": {"reserves": 10, "reserve_cap": 100000,
                          "income": 0, "burn": {"cell_train": 5,
                                                "edge_total": 1,
                                                "measured": 2},
                          "audit": {"balanced": False, "detail": {}},
                          "store_records": {"cell": 3}},
            "intent": None, "science": {}, "science_cycle": 9,
            "freeze": {"frozen": True, "cycles_since_learning": 7},
            "stability": {"div_waste_flops": 42, "div_by_regime": {}},
            "events": [{"kind": "promoted"}, {"kind": "promoted"}]}
    snap.update(over)
    return snap


class CollectorTest(unittest.TestCase):
    def test_record_diagnoses_whats_wrong(self):
        c = T.TelemetryCollector(capacity=5)
        rec = c.record_snapshot(fake_snap(),
                                {"effects_pending": 2, "journal_events": 9,
                                 "db_bytes": 123,
                                 "store_records": {"cell": 3}})
        codes = {d["code"] for d in rec["diagnostics"]}
        for expected in ("budget_imbalanced", "effects_pending",
                         "nets_starving", "probe_nonfinite",
                         "compute_concentrated", "learning_frozen",
                         "reserves_low", "divergence_waste"):
            self.assertIn(expected, codes)
        self.assertEqual(rec["kernel"]["effects_pending"], 2)
        json.dumps(rec)  # exportable / serializable

    def test_ring_buffer_bounds_and_exports(self):
        c = T.TelemetryCollector(capacity=3)
        for i in range(5):
            c.record_snapshot(fake_snap(cycle=i))
        self.assertEqual(len(c.history(10)), 3)
        self.assertEqual(c.dropped, 2)
        self.assertEqual(c.summary()["last_cycle"], 4)
        self.assertIn("cycle", c.export_csv().splitlines()[0])
        self.assertEqual(len(c.export_jsonl().splitlines()), 3)
        self.assertEqual(len(json.loads(c.export_json())["records"]), 3)

    def test_coverage_is_honest_about_wiring(self):
        cov = {r["module"]: r["status"] for r in T.coverage()}
        self.assertEqual(cov["scheduler (Scheduler)"], "live")
        self.assertEqual(cov["runtime (Runtime)"], "live")
        self.assertEqual(cov["medium (Medium)"], "live")
        self.assertEqual(cov["lifecycle (Lifecycle)"], "live")
        self.assertEqual(cov["forest"], "live")
        self.assertEqual(cov["cognition.epistemic"], "not-wired")
        self.assertIn("goal0_seq (SequentialGoal0)", cov)
        self.assertTrue(any("DEPRECATED" in m for m in cov))

    def test_mse_regression_is_same_regime_only(self):
        # Cross-regime spike must NOT fire (live run cried wolf 19x
        # during regime rotations); same-regime regression must.
        def rec(regime, mse):
            r = T.record_from_snapshot(fake_snap(regime=regime))
            r["avg_mse"] = mse
            return r
        cross = [rec("phishing", 0.6) for _ in range(10)]
        out = T.diagnose(rec("baseline", 0.05), cross)
        self.assertNotIn("mse_regressing", {d["code"] for d in out})
        same = [rec("baseline", 0.05) for _ in range(10)]
        out = T.diagnose(rec("baseline", 0.20), same)
        self.assertIn("mse_regressing", {d["code"] for d in out})

    def test_clean_snapshot_has_no_crit_findings(self):
        snap = fake_snap()
        snap["resources"]["audit"] = {"balanced": True, "detail": {}}
        snap["resources"]["reserves"] = 90000
        snap["freeze"] = {"frozen": False, "cycles_since_learning": 0}
        snap["metrics"]["concentration"] = 0.2
        snap["stability"] = {"div_waste_flops": 0, "div_by_regime": {}}
        for n in snap["nets"]:
            n["idle_cycles"], n["mse"] = 0, 0.4
        rec = T.record_from_snapshot(snap)
        self.assertFalse([d for d in rec["diagnostics"]
                          if d["severity"] == "crit"])


class Goal0ProbeTest(unittest.TestCase):
    def test_probe_governed_bounded_and_diagnosed(self):
        probe = T.run_goal0_probe(seeds=range(500, 502),
                                  arms=("G0-none", "G1", "G2"),
                                  cells=("quiet", "shift"), force=True)
        self.assertTrue(probe["budget_audit_balanced"])
        self.assertIn("G2", probe["arms_agg"])
        for row in probe["rows"]:
            self.assertLessEqual(len(row["investigations"]), 3)
            self.assertLessEqual(row["invest_spend"], 2500)
            self.assertNotIn(row["seed"], (9021, 9022))
        self.assertIn("deprecated", probe["deprecated_note"].lower())
        self.assertIsInstance(probe["diagnostics"], list)
        json.dumps(probe)


class HttpTelemetryTest(unittest.TestCase):
    def test_endpoints(self):
        import observatory_server as O
        from http.server import ThreadingHTTPServer
        import threading
        import urllib.request
        tmp = Path(tempfile.mkdtemp(prefix="obs-tel-"))
        O.WORK, O.DB_PATH, O.CKPT_DIR = tmp, tmp / "live.db", tmp / "ck"
        e = O.Engine(nets=4, capacity=1000000, env_name="seasons")
        O.ENGINE = e
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), O.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            for _ in range(3):
                e.step_one()
            base = "http://127.0.0.1:%d" % httpd.server_address[1]

            def get(p):
                with urllib.request.urlopen(base + p, timeout=30) as r:
                    return r.status, r.read()
            self.assertEqual(get("/api/telemetry")[0], 200)
            body = json.loads(get("/api/telemetry")[1])
            self.assertGreaterEqual(body["summary"]["records"], 3)
            self.assertTrue(body["coverage"])
            hist = json.loads(get("/api/telemetry/history?limit=2")[1])
            self.assertLessEqual(len(hist), 2)
            self.assertEqual(get("/api/telemetry/export?format=csv")[0], 200)
            self.assertEqual(get("/api/telemetry/export?format=jsonl")[0], 200)
            diag = json.loads(get("/api/diagnostics")[1])
            self.assertIn("diagnostics", diag)
            cov = json.loads(get("/api/coverage")[1])
            self.assertTrue(any(r["status"] == "not-wired" for r in cov))
            snap = json.loads(get("/api/snapshot")[1])
            self.assertIn("telemetry", snap)
            self.assertIn("coverage", snap)
            html = get("/")[1].decode()
            self.assertIn('data-v="telemetry"', html)
            self.assertIn("telemetrypanel", html)
        finally:
            httpd.shutdown()
            e.store.close()


if __name__ == "__main__":
    unittest.main()
