"""Bounded read-only capture of the running Observatory's developmental state.

Never calls controls, goal0, a semantic provider or the live Store directly.
Captured endpoints are sequential observations, not an atomic cross-owner cut.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('audit redirects are forbidden')


def summarize(snapshot):
    research = (snapshot.get('framework') or {}).get('research') or {}
    discovery = snapshot.get('concept_discovery') or {}
    concepts = discovery.get('concepts') or {}
    rows = [row for group in concepts.values() for row in group]
    recent = research.get('recent') or []
    return dict(cycle=snapshot.get('cycle'), profile=snapshot.get('config'),
        population=len(snapshot.get('nets') or []), schedule=snapshot.get('schedule'),
        fault=snapshot.get('fault'),
        research=dict(mode=research.get('mode'), completed=research.get('completed'),
            verification=research.get('verification'),
            recent_key_families=dict(Counter(str(row.get('key', '')).split(':', 1)[0] for row in recent))),
        discovery=dict(steps=discovery.get('steps'), routes=discovery.get('routes'),
            observed_source_use=discovery.get('source_use'), concept_scopes=list(concepts),
            concept_provenance=dict(Counter(row.get('provenance', 'unreported') for row in rows))),
        training_audit=(snapshot.get('resources') or {}).get('audit'),
        loaded_revision='unattested unless explicitly reported by server',
        limits=['Source concentration does not prove research failure.',
                'Counts do not establish semantic or neural competence.',
                'Endpoint captures may describe adjacent cycles.'])


def capture(base, output, *, samples=3, interval=1):
    parsed = urlsplit(base)
    if (parsed.scheme != 'http' or parsed.hostname not in {'127.0.0.1', 'localhost', '::1'}
            or parsed.username or parsed.password or parsed.path not in ('', '/')
            or parsed.query or parsed.fragment or parsed.port is None):
        raise ValueError('explicit loopback HTTP endpoint required')
    if type(samples) is not int or not 1 <= samples <= 8 or not 0 <= interval <= 5:
        raise ValueError('bounded sample count and interval required')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    manifest = dict(started=datetime.now(timezone.utc).isoformat(), endpoint=base,
                    read_only=True, captures=[], summaries=[])
    for index in range(samples):
        for name, route in [('snapshot', '/api/snapshot'), ('framework', '/api/framework'),
                            ('diagnostics', '/api/diagnostics')]:
            record = dict(sample=index, endpoint=route, collected_at=datetime.now(timezone.utc).isoformat())
            try:
                with opener.open(base.rstrip('/') + route, timeout=20) as response:
                    raw = response.read(8 * 1024 * 1024 + 1)
                if len(raw) > 8 * 1024 * 1024:
                    raise ValueError('audit response exceeds bound')
                value = json.loads(raw)
                filename = f'{index:02}-{name}.json'
                (output / filename).write_bytes(raw)
                record.update(file=filename, sha256=hashlib.sha256(raw).hexdigest())
                if name == 'snapshot':
                    manifest['summaries'].append(summarize(value))
            except Exception as error:
                record['error'] = str(error)
            manifest['captures'].append(record)
        if index + 1 < samples:
            time.sleep(interval)
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8077')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--samples', type=int, default=3)
    args = parser.parse_args()
    result = capture(args.base, args.output, samples=args.samples)
    print(json.dumps(dict(output=str(args.output), cycles=[s['cycle'] for s in result['summaries']],
        errors=[r for r in result['captures'] if 'error' in r]), indent=2))


if __name__ == '__main__':
    main()
