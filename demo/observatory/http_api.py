"""HTTP surface of the Observatory: static front end, read endpoints, SSE
stream and the control endpoint (stdlib only).

The handler owns no engine state. It reads the engine through public
service surfaces (operator_snapshot, tally, monitor, readouts, viewers)
and sends every command through engine.control. handler_for() binds a
handler class to an engine accessor, so the server module decides which
engine is live (and tests can swap it) without this module holding a
global.
"""
import json
import queue
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ._shared import _clean

WEB = Path(__file__).resolve().parent.parent / "web"   # index.html, css, js
STATIC_TYPES = {".css": "text/css; charset=utf-8",
                ".js": "text/javascript; charset=utf-8"}
EVENTS_PAGE = 200      # journal events per /api/events page
SSE_HEARTBEAT_S = 15   # idle seconds before an SSE heartbeat comment


def static_asset(rel):
    """Resolve a /static/ path inside WEB, or None. Only known asset
    types are served and the resolved path must stay inside WEB (no
    traversal, no absolute paths, no other files)."""
    if not rel or "\\" in rel or rel.startswith("/"):
        return None
    path = (WEB / rel).resolve()
    root = WEB.resolve()
    if root not in path.parents or path.suffix not in STATIC_TYPES \
            or not path.is_file():
        return None
    return path


def handler_for(get_engine):
    """A request handler class whose requests act on get_engine()."""

    class Handler(ObservatoryHandler):
        engine = property(lambda self: get_engine())

    return Handler


class ObservatoryHandler(BaseHTTPRequestHandler):
    server_version = "Observatory/0.1"
    engine = None   # bound by handler_for

    def log_message(self, *a):
        pass

    def handle_one_request(self):
        # Browsers routinely abort idle keep-alive/SSE connections;
        # that is not a server event worth a traceback.
        try:
            super().handle_one_request()
        except (ConnectionAbortedError, ConnectionResetError,
                BrokenPipeError):
            self.close_connection = True

    def _send(self, code, body, ctype="application/json"):
        raw = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj))

    # ---------------- GET ----------------
    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        path = url.path
        try:
            route = self.ROUTES.get(path)
            if route is not None:
                route(self, q)
            elif path.startswith("/static/"):
                self._static(path[len("/static/"):])
            elif path.startswith("/api/net/"):
                self._json(self.engine.readouts.net_detail(
                    path.rsplit("/", 1)[-1]))
            elif path.startswith("/api/history/"):
                self._json(self.engine.entity_history(path.rsplit("/", 1)[-1]))
            elif path.startswith("/api/cycle/"):
                cyc = int(path.rsplit("/", 1)[-1])
                self._json(_clean(self.engine.readouts.cycle_history(cyc)))
            else:
                self._json({"error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001 — demo surface, report it
            self._json({"error": str(exc)}, 500)

    def _index(self, q):
        self._send(200, (WEB / "index.html").read_bytes(),
                   "text/html; charset=utf-8")

    def _static(self, rel):
        asset = static_asset(rel)
        if asset is None:
            self._json({"error": "not found"}, 404)
        else:
            self._send(200, asset.read_bytes(), STATIC_TYPES[asset.suffix])

    def _snapshot(self, q):
        e = self.engine
        with e.lock:
            snap = e.operator_snapshot()
        self._json(snap)

    def _events(self, q):
        e = self.engine
        with e.lock:
            since = int(q.get("since", [e.tally.last_seq])[0])
            out = e.tally.page(since, EVENTS_PAGE)
        self._json(out)

    def _stream(self, q):
        e = self.engine
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        sub = queue.Queue(maxsize=2)
        e.viewers.subscribe(sub)
        try:
            with e.lock:
                first = e.operator_snapshot()
            self.wfile.write(
                ("data: " + json.dumps(
                    {"type": "snapshot", "snapshot": first}) +
                 "\n\n").encode("utf-8"))
            self.wfile.flush()
            while True:
                try:
                    raw = sub.get(timeout=SSE_HEARTBEAT_S)
                    self.wfile.write(("data: " + raw + "\n\n").encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionError):
            pass
        finally:
            e.viewers.unsubscribe(sub)

    def _telemetry(self, q):
        e = self.engine
        mon = e.monitor
        with e.lock:
            body = {"summary": mon.telemetry.summary(),
                    "coverage": mon.coverage(),
                    "kernel": mon.kernel_extra(),
                    "goal0_cached": mon.goal0_cache is not None,
                    "goal0_status": mon.goal0_status}
        self._json(_clean(body))

    def _telemetry_history(self, q):
        limit = int(q.get("limit", ["120"])[0])
        self._json(_clean(self.engine.monitor.telemetry.history(limit)))

    def _telemetry_export(self, q):
        tel = self.engine.monitor.telemetry
        fmt = q.get("format", ["jsonl"])[0]
        if fmt == "csv":
            self._send(200, tel.export_csv(), "text/csv")
        elif fmt == "json":
            self._send(200, tel.export_json())
        else:
            self._send(200, tel.export_jsonl(), "text/plain")

    def _diagnostics(self, q):
        mon = self.engine.monitor
        last = mon.telemetry.latest() or {}
        self._json(_clean({
            "diagnostics": last.get("diagnostics") or [],
            "goal0": (mon.goal0_cache or {}).get("diagnostics") or [],
            "cycle": last.get("cycle")}))

    def _coverage(self, q):
        self._json(self.engine.monitor.coverage())

    def _framework(self, q):
        e = self.engine
        with e.lock:
            block = e.framework.block()
        self._json(block)

    def _overview(self, q):
        with self.engine.lock:
            block = self.engine.readouts.overview()
        self._json(block)

    def _goal0(self, q):
        mon = self.engine.monitor
        if q.get("run", ["0"])[0] == "1":
            self._json({'error':'GET cannot launch work; use POST /api/control with op goal0_run'},400)
            return
        if mon.goal0_cache is None:
            self._send(202, json.dumps(
                {"status": mon.goal0_status,
                 "note": "No result cached. Start explicitly with the operator goal0_run command; "
                         "GET only observes status."}))
        else:
            probe = dict(mon.goal0_cache)
            probe["status"] = mon.goal0_status
            if q.get("rows", ["0"])[0] != "1":
                probe.pop("rows", None)  # summary by default
            self._json(_clean(probe))

    def _checkpoints(self, q):
        self._json(sorted(p.stem for p in
                          self.engine.ckpt_dir.glob("*.json")))

    ROUTES = {
        "/": _index,
        "/api/snapshot": _snapshot,
        "/api/events": _events,
        "/api/stream": _stream,
        "/api/telemetry": _telemetry,
        "/api/telemetry/history": _telemetry_history,
        "/api/telemetry/export": _telemetry_export,
        "/api/diagnostics": _diagnostics,
        "/api/coverage": _coverage,
        "/api/framework": _framework,
        "/api/overview": _overview,
        "/api/goal0": _goal0,
        "/api/checkpoints": _checkpoints,
    }

    # ---------------- POST ----------------
    def do_POST(self):
        url = urlparse(self.path)
        if not self._command_origin_allowed():
            self._json({'error':'operator commands require a same-origin loopback request'},403)
            return
        try:
            if url.path == "/api/control":
                length = int(self.headers.get("Content-Length", 0))
                if not 0 <= length <= 65536:
                    self._json({'error':'operator command exceeds body limit'},413)
                    return
                args = json.loads(self.rfile.read(length) or b"{}")
                snap = self.engine.control(args.get("op", ""), args)
                self._json({"ok": True, "cycle": snap["cycle"],
                            "result": snap.get("control_result")})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001 — demo surface, report it
            self._json({"error": str(exc)}, 400)

    def _command_origin_allowed(self):
        """Browser-origin fencing; local non-browser operator clients remain supported."""
        origin = self.headers.get('Origin')
        if origin is None:
            return True
        try:
            source = urlparse(origin)
            target = urlparse('http://' + self.headers.get('Host',''))
            loopback = {'localhost','127.0.0.1','::1'}
            port = self.server.server_address[1]
            return (source.scheme == 'http' and not source.path and not source.query
                    and not source.fragment and source.username is None and source.password is None
                    and target.username is None and target.password is None
                    and source.hostname in loopback and target.hostname in loopback
                    and source.hostname == target.hostname
                    and source.port == target.port == port)
        except ValueError:
            return False
