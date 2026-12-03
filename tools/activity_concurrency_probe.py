"""Discriminate Store-wide serialization from independent-cell completion.

Isolated runtime, no model calls. The paused handler is always released before
cleanup; a timeout is an observed serialization result, not a killed process.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor,TimeoutError
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell


def probe(*,concurrent=False,joint=True):
    with tempfile.TemporaryDirectory(prefix='activity-concurrency-probe-') as directory:
        runtime=Runtime(Path(directory)/'runtime.db',capacity={'units':10},clock=lambda:1000)
        try:
            for name in ('a','b'):
                runtime.scheduler.add_cell(Cell(name,1,params={'weight':1}))
            started,release=threading.Event(),threading.Event()
            observed={}
            def slow(context):
                observed['store_mutex_owned_in_handler']=runtime.store.mutex._is_owned()
                started.set()
                if not release.wait(5): raise RuntimeError('probe release timed out')
                return dict(value='slow-completed')
            handlers={'slow':slow,'fast':lambda context:dict(value='fast-completed')}
            activities=runtime.open_activities(handlers,**({'concurrent':True} if concurrent else {}))
            activities.intention('purpose',purpose='two independent investigations',resolution='both complete')
            if joint:
                activities.activity('joint','purpose')
            for name in ('a','b'):
                if not joint:
                    activities.activity(name,'purpose')
                activities.bind(name,'joint' if joint else name,name)
            activities.submit('slow','a','slow',cost={'units':1})
            activities.submit('fast','b','fast',cost={'units':1})
            with ThreadPoolExecutor(max_workers=2) as pool:
                first=pool.submit(activities.execute,'slow')
                if not started.wait(5): raise RuntimeError('first handler did not start')
                second=pool.submit(activities.execute,'fast')
                try:
                    early=second.result(timeout=1)
                    independent=early['status']=='completed'
                except TimeoutError:
                    independent=False
                finally:
                    release.set()
                states=[first.result(timeout=5)['status'],second.result(timeout=5)['status']]
            return dict(concurrent_requested=concurrent,joint_activity=joint,
                independent_cell_completed_while_other_paused=independent,
                **observed,terminal_states=states,
                spent=runtime.store.get('budget',runtime.budget_id)['spent'],
                balanced=runtime.budgets.audit(runtime.budget_id)['balanced'])
        finally:
            runtime.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--concurrent',action='store_true')
    parser.add_argument('--separate-activities',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists(): raise SystemExit('refusing to overwrite concurrency evidence')
    report=probe(concurrent=args.concurrent,joint=not args.separate_activities)
    report['source_sha256']={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in (Path(__file__),ROOT/'src/brainos/cognition/activities.py')}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as stream: json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
