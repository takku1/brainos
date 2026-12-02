"""HTTP smoke test for the observatory surface (no browser needed).

Spins the real request handlers against a scratch engine: page HTML
contains the INTENT view, snapshot carries the intent block, events
and entity endpoints serve, and every control op round-trips,
including checkpoint save/restore. The live database is untouched.
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))


def tmpwork():
    import observatory_server as O
    tmp = Path(tempfile.mkdtemp(prefix="obs-http-"))
    O.WORK = tmp
    O.DB_PATH = tmp / "live.db"
    O.CKPT_DIR = tmp / "checkpoints"
    return O


def start_server(O, **kwargs):
    e = O.Engine(nets=4, capacity=1000000, **kwargs)
    O.ENGINE = e
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), O.Handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return e, httpd, port


def get(port, path):
    try:
        with urllib.request.urlopen(
                "http://127.0.0.1:%d%s" % (port, path),
                timeout=120) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def post(port, path, payload):
    req = urllib.request.Request(
        "http://127.0.0.1:%d%s" % (port, path),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


class HttpSmokeTest(unittest.TestCase):
    def test_intent_surface_end_to_end(self):
        O = tmpwork()
        e, httpd, port = start_server(O, env_name="intent",
                                      edge_mode="dynamic")
        try:
            for _ in range(5):
                e.step_one()
            status, body = get(port, "/")
            self.assertEqual(status, 200)
            html = body.decode("utf-8")
            self.assertIn('data-v="intent"', html)
            self.assertIn("intentpanel", html)
            self.assertIn("bDec", html)
            status, body = get(port, "/api/snapshot")
            self.assertEqual(status, 200)
            snap = json.loads(body)
            self.assertIsNotNone(snap["intent"])
            self.assertIn("availability", snap["intent"])
            self.assertIn("reference", snap["intent"])
            self.assertTrue(all("intent_contrib" in n
                                for n in snap["nets"]))
            status, body = get(port, "/api/events?since=0")
            self.assertEqual(status, 200)
            self.assertIsInstance(json.loads(body), list)
            status, body = get(port, "/api/net/n0")
            self.assertEqual(status, 200)
            status, body = get(port, "/api/history/n0")
            self.assertEqual(status, 200)
            for op, args in [("pause", {}), ("resume", {}),
                             ("step", {}), ("reclaim", {}),
                             ("save", {"name": "smoke"}),
                             ("restore", {"name": "smoke"}),
                             ("fresh", {"env": "intent"})]:
                status, body = post(port, "/api/control",
                                    {"op": op, **args})
                self.assertEqual(status, 200, (op, body[:200]))
                self.assertTrue(json.loads(body)["ok"])
            status, body = get(port, "/api/checkpoints")
            self.assertEqual(status, 200)
            self.assertIn("smoke", json.loads(body))
            status, _ = post(port, "/api/control",
                             {"op": "pin", "regime": "nope"})
            self.assertEqual(status, 400)
            status, _ = get(port, "/nope")
            self.assertEqual(status, 404)
        finally:
            httpd.shutdown()
            e.store.close()

    def test_seasons_surface_still_serves(self):
        O = tmpwork()
        e, httpd, port = start_server(O, env_name="seasons")
        try:
            e.step_one()
            status, body = get(port, "/api/snapshot")
            self.assertEqual(status, 200)
            snap = json.loads(body)
            self.assertIsNone(snap["intent"])
            self.assertIn("strip", snap)
            self.assertIn("avg_mse", snap["strip"])
        finally:
            httpd.shutdown()
            e.store.close()

    def test_research_request_reports_status_over_http(self):
        O = tmpwork()
        e, httpd, port = start_server(O, env_name="cyber")
        # The regulator may queue the same measurement itself; keep the
        # operator as the only requester so statuses are deterministic.
        e.auto_regulate = False
        e.organ_reg.auto_regulate = False
        try:
            e.step_one()
            regime = e._current_regime
            results = []
            for _ in range(2):
                status, body = post(port, "/api/control",
                                    {"op": "research_request", "regime": regime})
                self.assertEqual(status, 200)
                results.append(json.loads(body)["result"]["status"])
            self.assertEqual(results, ["queued", "coalesced"])
            status, body = post(port, "/api/control",
                                {"op": "research_request", "regime": "nope"})
            self.assertEqual(status, 400)
            self.assertIn("unknown research regime", json.loads(body)["error"])
            status, body = get(port, "/api/framework")
            self.assertEqual(json.loads(body)["research"]["queued"], 1)
        finally:
            httpd.shutdown()
            e.store.close()

    def test_front_end_assets_served_and_traversal_refused(self):
        import re
        O = tmpwork()
        e, httpd, port = start_server(O, env_name="seasons")
        try:
            code, page = get(port, "/")
            self.assertEqual(code, 200)
            page = page.decode("utf-8")
            refs = re.findall(r'(?:src|href)="(/static/[^"]+)"', page)
            self.assertIn("/static/observatory.css", refs)
            self.assertTrue(any(r.endswith("/app.js") for r in refs))
            for ref in refs:
                code, body = get(port, ref)
                self.assertEqual(code, 200, ref)
                self.assertTrue(body)
            for bad in ("/static/../observatory_server.py",
                        "/static/%2e%2e/observatory_server.py",
                        "/static/js/../../observatory_server.py",
                        "/static/index.html", "/static/",
                        "/static/js/missing.js"):
                code, _ = get(port, bad)
                self.assertEqual(code, 404, bad)
        finally:
            httpd.shutdown()
            e.store.close()


if __name__ == "__main__":
    unittest.main()
