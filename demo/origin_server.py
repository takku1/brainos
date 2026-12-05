"""Live monitor for the isolated O1 engineering slice, never a fixture reset.

Run: python -m demo.origin_server --work-dir demo/.observatory-origin-20261205
The single generalist explores until its bounded frontier or budget is exhausted.
No node growth, neural learning or scientific qualification is implied.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from urllib.parse import urlparse

from demo.origin_development import OriginApplication


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BrainOS · Origin</title>
<style>
:root{color-scheme:light;font-family:system-ui,sans-serif;color:#23302d;background:#f5f5ef}
*{box-sizing:border-box}body{margin:0}main{max-width:1120px;margin:auto;padding:44px 28px}
header{display:flex;justify-content:space-between;align-items:start;gap:24px;border-top:3px solid #23302d;padding-top:22px}
.eyebrow{font:12px ui-monospace,monospace;text-transform:uppercase;letter-spacing:.12em;color:#52645d}
h1{font-size:clamp(30px,5vw,56px);letter-spacing:-.055em;margin:12px 0;font-weight:500}p{max-width:760px;line-height:1.6}
button{font:inherit;border:1px solid #9ba79e;background:transparent;padding:10px 17px;cursor:pointer;min-height:44px}
button:hover{background:#e3eadf}button:focus-visible{outline:3px solid #20765e;outline-offset:3px}button:disabled{opacity:.5}
.stats{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid #aeb8ad;border-bottom:1px solid #aeb8ad;margin:30px 0}
.stat{padding:22px 16px 22px 0}.number{font-size:38px;display:block;font-variant-numeric:tabular-nums}.label{font-size:13px;color:#53645b}
.notice{padding:16px 20px;background:#e7eddf;border-left:3px solid #607b51;line-height:1.6}
h2{font-size:19px;font-weight:500;margin-top:36px}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;border-bottom:1px solid #d3d9ce;padding:13px 10px 13px 0;vertical-align:top}th{font-weight:500;color:#53645b}
code{font:12px ui-monospace,monospace;overflow-wrap:anywhere}.muted{color:#637266;font-size:13px}#status{font:13px ui-monospace,monospace}#error{color:#a13c2e;white-space:pre-wrap}
@media(max-width:650px){main{padding:24px 18px}.stats{grid-template-columns:repeat(2,1fr)}header{display:block}table{font-size:12px}.number{font-size:30px}}
</style><main>
<header><div><div class="eyebrow">BrainOS / O1 engineering monitor</div><h1>One generalist.<br>An expanding frontier.</h1></div><button id="toggle" type="button">Pause research</button></header>
<p>Research begins with unknown observed properties. Its results can reveal further questions. Components are knowledge targets; discovering one does not create a cell.</p>
<div id="status" role="status">Connecting to the organism…</div><p id="error" role="alert"></p>
<div class="stats"><div class="stat"><span class="number" id="cells">—</span><span class="label">Generalist cells</span></div><div class="stat"><span class="number" id="known">—</span><span class="label">Components discovered</span></div><div class="stat"><span class="number" id="retained">—</span><span class="label">Retained competences</span></div><div class="stat"><span class="number" id="spent">—</span><span class="label">Metered FLOPs spent</span></div></div>
<div class="notice">Initial experiment: generated write-validation components, exact declarations and references. Neural development and autonomous functional specialization remain unimplemented here. The historical cybersecurity fixture is archived separately.</div>
<h2>Observed frontier</h2><table><thead><tr><th>Component</th><th>Knowledge</th><th>Discovered through</th></tr></thead><tbody id="components"></tbody></table>
<h2>Research objectives</h2><p class="muted">Every objective links to an observation receipt. Unknown expected benefit remains unknown.</p>
<table><thead><tr><th>Objective</th><th>Origin</th><th>Evidence</th></tr></thead><tbody id="goals"></tbody></table>
<p class="muted" id="identity"></p></main>
<script>
let state=null;const el=id=>document.getElementById(id);
function cell(row,value,mono=false){const td=document.createElement('td');const node=mono?document.createElement('code'):td;node.textContent=value;if(mono)td.append(node);row.append(td)}
function rows(id,items,render){el(id).replaceChildren();for(const item of items){const tr=document.createElement('tr');render(tr,item);el(id).append(tr)}}
async function refresh(){try{const response=await fetch('/api/snapshot',{cache:'no-store'});if(!response.ok)throw Error('Snapshot unavailable');state=await response.json();el('cells').textContent=state.cells;el('known').textContent=state.known;el('retained').textContent=state.retained;el('spent').textContent=(state.spent.flops||0).toLocaleString();el('status').textContent=state.status;el('error').textContent=state.error||'';el('toggle').textContent=state.running?'Pause research':'Resume research';el('identity').textContent='Run budget '+state.budget_id+' · Research cycles '+state.cycles;
rows('components',state.components,(tr,c)=>{cell(tr,c.id.slice(0,12),true);cell(tr,c.knowledge);cell(tr,c.parent?'Prior research':'Initial observation')});
rows('goals',state.goals,(tr,g)=>{cell(tr,'Acquire behavior of '+g.component.slice(0,12));cell(tr,g.parent?'Research result':'Unknown observed properties');cell(tr,g.evidence,true)})
}catch(e){el('error').textContent=e.message}}
el('toggle').addEventListener('click',async()=>{el('toggle').disabled=true;try{const response=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:state&&state.running?'pause':'resume'})});if(!response.ok)throw Error('Control request refused');await refresh()}catch(e){el('error').textContent=e.message}finally{el('toggle').disabled=false}});
refresh();setInterval(refresh,2500);
</script></html>"""


class OriginMonitor:
    def __init__(self, app):
        self.app = app
        self.lock = threading.RLock()
        self.running = True
        self.status = 'Ready to investigate unknown properties'
        self.error = None

    def step(self):
        with self.lock:
            if not self.running:
                return
            try:
                result = self.app.step()
                if result['status'] == 'researched':
                    self.status = 'Research retained; frontier updated'
                elif result['status'] == 'idle':
                    self.status = 'Observed frontier investigated; awaiting new evidence'
                    self.running = False
                else:
                    self.status = 'Research paused: available budget cannot fund the next attempt'
                    self.running = False
            except Exception as exc:
                self.running = False
                self.error = str(exc)
                self.status = 'Research paused after a failed attempt'

    def snapshot(self):
        with self.lock:
            summary = self.app.summary()
            components = []
            retained = 0
            for component, provenance in self.app.state['known'].items():
                entry = self.app.kb.lookup(self.app._question(component), require_verified=True)
                skill = entry and entry['payload']['skill'] is not None
                retained += bool(skill)
                components.append(dict(id=component, parent=provenance['parent'],
                    knowledge='Retained procedural competence' if skill else
                              ('Grounded deficiency' if entry else 'Unknown properties')))
            return dict(summary, running=self.running, status=self.status, error=self.error,
                        retained=retained, components=components)


def handler_for(monitor):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, content, content_type='application/json'):
            payload = (json.dumps(content) if content_type == 'application/json' else content).encode()
            self.send_response(code)
            self.send_header('Content-Type', content_type + '; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == '/':
                self.send(200, PAGE, 'text/html')
            elif self.path == '/api/snapshot':
                self.send(200, monitor.snapshot())
            else:
                self.send(404, {'error': 'not found'})

        def do_POST(self):
            origin = self.headers.get('Origin')
            expected = 'http://' + self.headers.get('Host', '')
            if (urlparse(expected).hostname not in ('localhost', '127.0.0.1', '::1')
                    or (origin is not None and origin != expected)):
                self.send(403, {'error': 'same-origin operator request required'})
                return
            if self.path != '/api/control':
                self.send(404, {'error': 'not found'})
                return
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 4096:
                    raise ValueError('bounded JSON command required')
                command = json.loads(self.rfile.read(length))
                with monitor.lock:
                    if command.get('op') not in ('pause', 'resume'):
                        raise ValueError('unknown command')
                    monitor.running = command['op'] == 'resume'
                    monitor.status = 'Research resumed' if monitor.running else 'Paused by operator'
                self.send(200, {'ok': True})
            except (ValueError, TypeError, AttributeError) as exc:
                self.send(400, {'error': str(exc)})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8077)
    parser.add_argument('--components', type=int, default=24)
    parser.add_argument('--seed', type=int, default=1001)
    parser.add_argument('--interval', type=float, default=15)
    args = parser.parse_args()
    if not 0.1 <= args.interval <= 3600:
        parser.error('interval must be between 0.1 and 3600 seconds')
    args.work_dir.mkdir(parents=True, exist_ok=True)
    profile_path = args.work_dir / 'run.json'
    resume = json.loads(profile_path.read_text())['budget_id'] if profile_path.exists() else None
    app = OriginApplication(args.work_dir / 'origin.db', seed=args.seed,
                            components=args.components, resume=resume)
    server = None
    stop = threading.Event()
    worker = None
    try:
        monitor = OriginMonitor(app)
        server = ThreadingHTTPServer(('127.0.0.1', args.port), handler_for(monitor))
        profile_path.write_text(json.dumps(dict(budget_id=app.runtime.budget_id,
            seed=args.seed, components=args.components, schema=1)), encoding='utf-8')

        def run():
            while not stop.wait(args.interval):
                monitor.step()

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        print(f'BrainOS Origin: http://localhost:{args.port} · state {args.work_dir.resolve()}', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if worker:
            worker.join()
        if server:
            server.server_close()
        app.close()


if __name__ == '__main__':
    main()
