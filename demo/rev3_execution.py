"""Deterministic Rev3 Phase 0 control: one learner, raw paid operations.

    python demo/rev3_execution.py --out results/rev3-execution

No live Observatory state or sealed scientific seeds are used. Fixed policies
and scripted arrivals test execution contracts, not learned intelligence.
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]

from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused, digest


class SimulationOperation:
    """Private evaluator state never enters the learner context or receipts."""
    def __init__(self, store, operation):
        self.store, self.operation = store, operation
        self.pending = {}

    def __call__(self, c):
        world = self.store.get('rev3-world', 'estate')
        endpoint = c['args'].get('endpoint', 'u')
        if self.operation == 'search':
            return {'value': {'endpoints': sorted(world['disturbance']), 'sources': ['r0']}}
        if self.operation == 'query':
            return {'value': {'endpoint': endpoint, 'source': 'r0',
                              'reading': world['disturbance'][endpoint],
                              'version': world['versions'][endpoint]}}
        observation = c['evidence'][c['args']['evidence']]
        if observation['version'] != world['versions'][endpoint]:
            raise Refused('stale endpoint observation; reacquire before intervention')
        action = int(observation['reading'] * c['params']['gain'])
        before = world['disturbance'][endpoint]
        world['disturbance'][endpoint] = max(0, before - action)
        world['versions'][endpoint] += 1
        self.pending[c['job_id']] = (self.store.get('rev3-world', 'estate'), world)
        return {'value': {'endpoint': endpoint, 'action': action,
                          'improvement': before - world['disturbance'][endpoint]},
                'working_state': {'last_action': action}}

    def commit(self, c, result):
        if self.operation == 'execute':
            before, after = self.pending.pop(c['job_id'])
            if digest(self.store.get('rev3-world', 'estate')) != digest(before):
                raise Refused('stale staged environment transition')
            self.store.put('rev3-world', 'estate', after)


def _semantic(value):
    """Normalize opaque kernel UUIDs, retaining all causal references."""
    aliases = {}
    def visit(v):
        if isinstance(v, dict):
            return {k: visit(v[k]) for k in sorted(v)}
        if isinstance(v, (list, tuple)):
            return [visit(x) for x in v]
        if isinstance(v, str) and re.fullmatch('[0-9a-f]{32}', v):
            return aliases.setdefault(v, 'opaque-%d' % len(aliases))
        return v
    return visit(value)


def run_case(path, *, workload='independent', mode='interleaved', polls=0):
    if workload not in ('independent', 'shared-evidence', 'conflicting'):
        raise ValueError('unknown workload')
    if mode not in ('serial', 'interleaved') or polls not in (0, 1, 100):
        raise ValueError('unknown control or observer setting')
    rt = Runtime(path, clock=lambda: 0, capacity={'units': 20})
    try:
        with rt.store.transaction():
            rt.store.put('rev3-world', 'estate', {
                'disturbance': {'u': 1, 'v': 1}, 'versions': {'u': 0, 'v': 0}})
        rt.scheduler.add_cell(Cell('learner', 1, params={'gain': 1}))
        handlers = {op: SimulationOperation(rt.store, op) for op in ('search', 'query', 'execute')}
        a = rt.open_activities(handlers)
        a.intention('service', purpose='maintain endpoint service', resolution='independent outcomes verified')
        for name in ('sources', 'a', 'b'):
            a.activity(name, 'service')
            a.bind(name, name, 'learner')
        a.submit('search', 'sources', 'search', cost={'units': 1})
        endpoint_b = 'v' if workload == 'independent' else 'u'
        query_owner = 'sources' if workload == 'shared-evidence' else 'a'
        a.submit('query-a', query_owner, 'query', args={'endpoint': 'u'},
                 cost={'units': 2}, depends=['search'])
        if workload != 'shared-evidence':
            a.submit('query-b', 'b', 'query', args={'endpoint': endpoint_b},
                     cost={'units': 2}, depends=['search'])
        for name, endpoint in (('a', 'u'), ('b', endpoint_b)):
            evidence = 'query-a' if workload == 'shared-evidence' else 'query-' + name
            a.submit('execute-' + name, name, 'execute', cost={'units': 3},
                     args={'endpoint': endpoint, 'evidence': evidence}, depends=[evidence])
        trace = []
        for _ in range(20):
            for _ in range(polls):
                a.snapshot()
                a.ready_jobs()
            if mode == 'interleaved':
                receipts = rt.scheduler.step_jobs()
            else:
                a.reconcile()
                ready = a.ready_jobs()
                # Conventional run-to-completion preference once prerequisites resolve.
                order = {'sources': 0, 'a': 1, 'b': 2}
                receipts = [a.execute(min(ready, key=lambda j: (order[j['activity']], j['order']))['id'])] if ready else []
            if not receipts:
                break
            trace.extend({'job': r['id'], 'status': r['status']} for r in receipts)
        state = a.snapshot()
        events = [json.loads(body) for body, in rt.store.db.execute('SELECT body FROM events ORDER BY seq')]
        semantic = _semantic({'state': state, 'events': events})
        budget = rt.store.get('budget', rt.budget_id)
        improvements = sum((j['result'] or {}).get('value', {}).get('improvement', 0)
                           for j in state['job'] if j['status'] == 'completed')
        # Only the evaluator inspects private world state.
        remaining = sum(rt.store.get('rev3-world', 'estate')['disturbance'].values())
        public_text = json.dumps(semantic)
        if 'disturbance' in public_text:
            raise AssertionError('private simulator labels leaked into public records')
        return dict(workload=workload, mode=mode, polls=polls, trace=trace,
                    semantic_hash=digest(semantic), spent=budget['spent'],
                    audit_balanced=rt.budgets.audit(rt.budget_id)['balanced'],
                    improvement=improvements, remaining=remaining,
                    state=semantic['state'], events=semantic['events'])
    finally:
        rt.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=ROOT / 'results/rev3-execution')
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    for workload in ('independent', 'shared-evidence', 'conflicting'):
        for mode in ('serial', 'interleaved'):
            group = []
            for polls in (0, 1, 100):
                case = args.out / ('%s-%s-polls%d' % (workload, mode, polls))
                row = run_case(str(case) + '.db', workload=workload, mode=mode, polls=polls)
                case.with_suffix('.json').write_text(json.dumps(row, indent=2), encoding='utf8')
                rows.append(row)
                group.append(row['semantic_hash'])
            if len(set(group)) != 1:
                raise AssertionError('observer count changed semantic execution')
    if not all(r['audit_balanced'] for r in rows):
        raise AssertionError('budget imbalance')
    summary = [{k: v for k, v in row.items() if k not in ('state', 'events')} for row in rows]
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
