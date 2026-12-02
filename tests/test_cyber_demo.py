"""Cyber ecosystem demo: threat env, SOC translation, single-founder
self-division. All demo-side; src framework untouched. Temp stores."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-cyber-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


class CyberEnvTest(unittest.TestCase):
    def test_blocks_deterministic_sealed_and_regime_specific(self):
        from cyber_env import CyberSeasons
        env = CyberSeasons()
        self.assertEqual(env.name, "cyber")
        self.assertIn("ransomware", env.schedule())
        tr1, pr1 = env.train_block("phishing", 1001, salt=0)
        tr2, _ = env.train_block("phishing", 1001, salt=0)
        self.assertEqual(tr1, tr2)
        self.assertEqual(len(tr1[0][0]), 4)
        self.assertTrue(tr1 and pr1)
        _, pr_other = env.train_block("baseline", 1001, salt=0)
        self.assertNotEqual([y for _, y in pr1], [y for _, y in pr_other])
        with self.assertRaises(ValueError):
            env.train_block("phishing", 903)  # QUAL sealed

    def test_soc_translation_bounded_and_labelled(self):
        import cyber as CY
        snap = {"env": "cyber", "regime": "ransomware",
                "metrics": {"avg_mse": 0.25, "best_mse": 0.1,
                            "deliveries": 3, "active_edges": 2},
                "nets": [{"id": "n0", "mse": 0.25, "status": "learning",
                          "idle_cycles": 0, "in_msgs": 1, "out_msgs": 2,
                          "flops_share": 1.0}],
                "edges": [], "resources": {"reserves": 5,
                                            "audit": {"balanced": True}},
                "telemetry": {"diagnostics": []}}
        soc = CY.soc_block(snap)
        # severity 5 x (1 - 0.6*detection 0.8) = 2.6 -> elevated
        self.assertEqual(soc["threat_level"], "elevated")
        self.assertIn(soc["threat_level"], CY.THREAT_LEVELS)
        self.assertTrue(0 <= soc["detection_score"] <= 1)
        # Nodes are NOT predefined: no role assigned; with no
        # mask/competence evidence the node is honestly blank.
        self.assertNotIn("role", soc["sensors"][0])
        self.assertEqual(soc["sensors"][0]["formed_identity"]["state"],
                         "blank")
        # Blank identity, known objective (doc 72): the goal column
        # says what the node works toward, never "not yet formed".
        self.assertTrue(soc["sensors"][0]["goal"].startswith("detect the "))
        self.assertTrue(soc["sensors"][0]["intent"])
        self.assertIn("objective", soc["terminology"])
        self.assertIn("not a real-world", soc["scenario"])
        self.assertIsNone(CY.soc_block({"env": "seasons"}))
        snap["metrics"]["avg_mse"] = None
        self.assertIsNone(CY.soc_block(snap)["detection_score"])

    def test_identity_forms_from_measured_evidence_only(self):
        import cyber as CY
        net = {"id": "n0", "gains": [0.9, 0.85, 0.2, 0.15]}
        comp = {"n0": {"phishing": 0.05, "insider": 0.6,
                       "baseline": 0.1}}
        ident = CY.formed_identity(net, comp)
        self.assertEqual(ident["state"], "formed")
        self.assertEqual(ident["best_campaign"], "phishing")
        self.assertEqual(ident["worst_campaign"], "insider")
        self.assertIn("auth anomaly",
                      ident["focus"]["dominant_signal"])
        blank = CY.formed_identity({"id": "n1", "gains": [0.5] * 4},
                                   {"n1": {"baseline": 0.1}})
        self.assertEqual(blank["state"], "blank")


class DivisionTest(unittest.TestCase):
    def test_single_founder_self_divides_on_evidence(self):
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            self.assertEqual(len(e.forest.nets), 1)
            self.assertIsNotNone(e.division)
            grew = False
            for _ in range(30):
                snap = e.step_one()
                json.dumps(snap)
                self.assertIsNotNone(snap["cyber"])
                if len(e.forest.nets) > 1:
                    grew = True
                    break
            self.assertTrue(grew, "founder never divided in 30 cycles")
            self.assertLessEqual(len(e.forest.nets),
                                 e.division.cap())
            child = e.forest.nets[-1]
            # Fully registered in every Forest registry.
            for reg in (e.forest.by_id, e.forest.rho,
                        e.forest.last_trained, e.forest.probe,
                        e.forest.slot_counts):
                self.assertIn(child.id, reg)
            self.assertTrue(e.division.lineage)
            # Growth is now self-directed creation: blank child,
            # no parent (creation supersedes weight-copy division).
            self.assertIsNone(e.division.lineage[0]["parent"])
            self.assertIn("created-for-need",
                          e.division.lineage[0]["reason"])
            # Division is journaled, and population keeps training.
            kinds = [json.loads(b)["kind"] for _, b in e.store.db.execute(
                "SELECT seq, body FROM events")]
            self.assertTrue(any(k.startswith("operator-devop-")
                                for k in kinds), kinds[-8:])
            for _ in range(3):
                e.step_one()
        finally:
            e.store.close()

    def test_no_evidence_no_division_and_checkpoint_keeps_children(self):
        from division import DivisionController
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="dynamic")
        try:
            # Fresh founder: no slots, no finite track record yet.
            self.assertIsNone(e.division.maybe_divide(
                e.forest, {}))
            for _ in range(30):
                e.step_one()
                if len(e.forest.nets) > 1:
                    break
            self.assertGreater(len(e.forest.nets), 1)
            n_before = len(e.forest.nets)
            e.control("save", {"name": "cyberck"})
            e.control("restore", {"name": "cyberck"})
            self.assertEqual(len(e.forest.nets), n_before)
            self.assertTrue(e.division.lineage)
        finally:
            e.store.close()

    def test_lineage_edges_in_learned_mode(self):
        # 1 founder + learned mode: a divided child must not be
        # isolated — it gets real parent<->child EdgeAdapters.
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber", development="legacy",
                     edge_mode="learned")
        try:
            for _ in range(30):
                e.step_one()
                if len(e.forest.nets) > 1:
                    break
            self.assertGreater(len(e.forest.nets), 1)
            child = e.forest.nets[-1].id
            self.assertIn("e%s->%s" % ("n0", child), e.forest.edges)
            self.assertIn("e%s->%s" % (child, "n0"), e.forest.edges)
        finally:
            e.store.close()

    def test_seasons_population_does_not_divide_by_default(self):
        O = tmpwork()
        e = O.Engine(nets=3, capacity=8000000, env_name="seasons")
        try:
            self.assertIsNone(e.division)
        finally:
            e.store.close()


class CyberHttpTest(unittest.TestCase):
    def test_cyber_surface(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        O = tmpwork()
        e = O.Engine(nets=1, capacity=8000000, env_name="cyber",
                     edge_mode="dynamic")
        O.ENGINE = e
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), O.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            for _ in range(4):
                e.step_one()
            base = "http://127.0.0.1:%d" % httpd.server_address[1]
            with urllib.request.urlopen(base + "/", timeout=30) as r:
                html = r.read().decode()
            self.assertIn('data-v="cyber"', html)
            self.assertIn("cyberpanel", html)
            # Panel renderers live in the page's scripts (demo/web/js).
            import re
            assets = ""
            for ref in re.findall(r'src="(/static/[^"]+)"', html):
                with urllib.request.urlopen(base + ref, timeout=30) as r:
                    assets += r.read().decode()
            self.assertIn("CYBER ECOSYSTEM", assets)
            with urllib.request.urlopen(base + "/api/snapshot",
                                        timeout=30) as r:
                snap = json.loads(r.read())
            self.assertEqual(snap["env"], "cyber")
            self.assertIsNotNone(snap["cyber"])
            self.assertIn("lineage", snap)
        finally:
            httpd.shutdown()
            e.store.close()


if __name__ == "__main__":
    unittest.main()
