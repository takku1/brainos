"""Engineering pilot only: actual acquisition, independent evaluation, replay.

No comparative seed is qualified by this runner. Outputs are new standalone
artifacts; it never opens the live Observatory database.
"""
import argparse
from contextlib import nullcontext
import hashlib
from itertools import product
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT))

from brainos.capabilities.ollama import OllamaLocal
from brainos.capabilities.semantic import RecordedSemanticProvider
from brainos.kernel.contracts import Refused, encode
from demo.relational_development import (acquire,close_acquisition,observe,open_slice,
    qualify,run_stage)
from tools.semantic_provider_pilot import GPUSamples, disk_bytes


SOURCES=('demo/relational_development.py','demo/relational_inquiry.py','demo/unfamiliar_estate.py',
    'src/brainos/cognition/modelset.py','src/brainos/cognition/inquiry.py',
    'src/brainos/cognition/activities.py','src/brainos/cognition/viability.py',
    'src/brainos/capabilities/semantic.py','src/brainos/capabilities/ollama.py',
    'tools/relational_development_pilot.py')


def source_hashes():
    return {path:hashlib.sha256((ROOT/path).read_bytes()).hexdigest() for path in SOURCES}


def run(output,*,mode='structural',recording=None):
    if output.exists() or output.with_suffix('.db').exists():
        raise Refused('pilot outputs already exist; choose a new artifact name')
    output.parent.mkdir(parents=True,exist_ok=True)
    before=source_hashes()
    transport,pin,metadata=None,None,None
    if mode=='local':
        frozen=json.loads((ROOT/'experiments/semantic_provider_pin.json').read_text())
        transport=OllamaLocal(frozen['identity']['endpoint'])
        pin,metadata=transport.inspect(frozen['identity']['model'])
        if pin!=frozen['identity']:
            raise Refused('installed provider differs from the engineering pin')
    elif mode=='replay':
        previous=json.loads(Path(recording).read_text())
        pin=previous['provider_identity']
        if pin is None:
            raise Refused('recording has no semantic provider')
        transport=RecordedSemanticProvider(previous['semantic_attempts'])
    elif mode!='structural':
        raise Refused('unknown pilot mode')
    report=dict(schema=1,status='engineering-pilot-not-S6-qualified',mode=mode,
        provider_identity=pin,provider_metadata=metadata,external_api_spend=0,
        source_before=before,source_after=None,errors=[],
        limitations=['One reused engineering world, no matched-control efficacy claim.',
            'Supplied two-atom relational grammar; not open-world predicate invention.',
            'Labels on 81 cases from an independent SQLite evaluator, not universal proof.',
            'Recipient without delivery is a delivery ablation, not a strong raw/cache learner.',
            'Declared governed work prices are not hardware FLOP measurements.',
            'GPU samples are machine-wide and not attributable inference cost.',
            'A recorded replay is not an independent fresh inference run.'])
    with tempfile.TemporaryDirectory(prefix='s6-relational-pilot-') as directory:
        path=Path(directory)/'runtime.db'
        composition=open_slice(path,5,pin=pin,transport=transport)
        rt=composition['runtime']
        started=time.monotonic_ns()
        try:
            report['bytes_before']=disk_bytes(path)
            with (GPUSamples() if mode=='local' else nullcontext(None)) as gpu:
                cpu=time.process_time_ns()
                learned=acquire(composition,semantic=pin is not None)
                report['acquisition_cpu_ns']=time.process_time_ns()-cpu
                report['acquisition']=learned
                close_acquisition(composition)
                cases=[list(values) for values in product((None,-5,1,2,3,10,20,30,99),repeat=2)]
                report['qualification']=qualify(composition,learned['skill'],cases,key='pilot-qualified')
                report['gpu_samples']=gpu.samples if gpu is not None else []
            reference=report['qualification']['reference']
            report['recipient_before_delivery']=run_stage(composition,'infer',dict(row=[1,20]),
                cell='recipient',key='before-delivery')
            if reference is not None:
                message=composition['endpoints']['learner'].send('recipient','representational',
                    dict(reference=reference),idempotency_key='pilot-skill')
                composition['endpoints']['recipient'].receive()
                receipt=observe(composition,'catalog','recipient-catalog')
                run_stage(composition,'adopt',dict(message=message,receipt=receipt),
                          cell='recipient',key='adopt')
                evaluations=[]
                for index,values in enumerate(cases):
                    result=run_stage(composition,'infer',dict(row=values),cell='recipient',key='case:'+str(index))
                    evaluations.append(dict(row=values,prediction=result['prediction'],
                                            expected=composition['estate'].oracle(values)))
                report['recipient_evaluation']=evaluations
                report['recipient_errors']=sum(case['prediction']!=case['expected'] for case in evaluations)
            report['semantic_attempts']=rt.store.find('semantic-attempt')
            report['semantic_proposals']=rt.store.find('semantic-proposal')
            report['actual_provider_usage']=[r.get('reply',{}).get('usage') for r in report['semantic_attempts']]
            report['budget']=rt.store.get('budget',rt.budget_id)
            report['audit']=rt.budgets.audit(rt.budget_id)
            report['holdings']=rt.budgets.holding_counts()
            report['bytes_after']=disk_bytes(path)
            report['skill_bytes']=len(encode(learned['skill']).encode('utf-8'))
            report['model_independent_evaluation']=True
            report['events']=[json.loads(body) for (body,) in rt.store.db.execute('SELECT body FROM events ORDER BY seq')]
            with sqlite3.connect(output.with_suffix('.db')) as saved:
                rt.store.db.backup(saved)
        except Exception as error:
            report['errors'].append(type(error).__name__+': '+str(error))
            raise
        finally:
            report['elapsed_ns']=time.monotonic_ns()-started
            report['source_after']=source_hashes()
            report['source_unchanged']=report['source_before']==report['source_after']
            output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            rt.close()
    print(json.dumps(dict(path=str(output),mode=mode,probes=len(report['acquisition']['trace']),
        rules=len(report['acquisition']['skill']['rules']),qualified=report['qualification']['result']['qualified'],
        recipient_errors=report.get('recipient_errors'),balanced=report['audit']['balanced'],
        source_unchanged=report['source_unchanged'])))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--mode',choices=('structural','local','replay'),default='structural')
    parser.add_argument('--recording',type=Path)
    args=parser.parse_args()
    if args.mode=='replay' and args.recording is None: parser.error('--recording required for replay')
    run(args.output,mode=args.mode,recording=args.recording)
