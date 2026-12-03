"""Finite, matched-expenditure instrumentation experiment (doc 127 S5).

Context and likelihood metadata are supplied. Hidden states/noise belong to
the evaluator. No network, external host changes or live Observatory data.
"""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from brainos.cognition.inquiry import finite_probe_value
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed_job
from brainos.kernel.purposes import Purposes

PROTOCOL = ROOT/'experiments/instrumentation_preregistration.json'


def likelihood(accuracy, count):
    """Independent repeated binary observations, not independent evidence roots."""
    return {str(h):{''.join(map(str,bits)):
        math.prod(accuracy if b==h else 1-accuracy for b in bits)
        for bits in itertools.product((0,1),repeat=count)} for h in (0,1)}


def probe_value(accuracy, count, cost, protocol):
    value=finite_probe_value({'0':0.5,'1':0.5},likelihood(accuracy,count),
        {'0':{'0':1,'1':0},'1':{'0':0,'1':1}}, cost=cost*protocol['cost_to_utility'],
        unit=protocol['utility_unit'],pure_observation=True)
    if value['status']!='known':
        raise Refused('finite fixture valuation failed: '+str(value))
    return value


def definitions(protocol, kind):
    accuracy=protocol['null_accuracy'] if kind=='null' else protocol['accuracy']
    return {name:dict(version='1',configure={'flops':protocol['configure_cost']},
        observe={'flops':protocol['observation_cost']},
        maintenance={'flops':protocol['maintenance_per_cycle']},
        parameters={'accuracy':row}) for name,row in accuracy.items()}


class World:
    def __init__(self, seed, protocol, kind='complementary'):
        self.seed, self.protocol, self.kind=seed,protocol,kind
        rng=random.Random(seed)
        self.contexts=[rng.randrange(2) for _ in range(protocol['opportunities'])]
        self._truth=[rng.randrange(2) for _ in self.contexts]

    def read(self, definition, capture, inputs):
        index,replicate=inputs['index'],inputs['replicate']
        identity=f'{self.seed}:{capture["config"]["id"]}:{index}:{replicate}'
        uniform=int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8],'big')/2**64
        accuracy=definition['parameters']['accuracy'][self.contexts[index]]
        return self._truth[index] if uniform<accuracy else 1-self._truth[index]

    def score(self, index, decision):
        return int(decision==self._truth[index])


def plan(contexts, configurations, protocol, fixed=None):
    active=protocol['initial_and_final_configuration']
    names=sorted(configurations) if fixed is None else [fixed]
    choices, increments, switches=[],[],0
    for index,context in enumerate(contexts):
        candidates={}
        for name in names:
            accuracy=configurations[name]['parameters']['accuracy'][context]
            switching=protocol['configure_cost']*(name!=active)
            common=protocol['maintenance_per_cycle']+protocol['decision_cost']+switching
            single=probe_value(accuracy,1,common+protocol['observation_cost'],protocol)
            triple=probe_value(accuracy,3,common+3*protocol['observation_cost'],protocol)
            candidates[name]=(single,triple)
        chosen=max(names,key=lambda name:candidates[name][0]['net'])
        single,triple=candidates[chosen]
        switches+=int(chosen!=active)
        active=chosen
        choices.append(chosen)
        increments.append(triple['evsi']-single['evsi'])
    switches+=int(active!=protocol['initial_and_final_configuration'])
    selection=len(contexts)*len(names)*protocol['selection_cost_per_configuration_and_opportunity']
    base=(selection+protocol['configure_cost']*(1+switches)+len(contexts)*
          (protocol['maintenance_per_cycle']+protocol['observation_cost']+protocol['decision_cost']))
    package_cost=2*protocol['observation_cost']
    remaining=protocol['budget_per_arm']-base
    if remaining<0 or remaining%package_cost or remaining//package_cost>len(contexts):
        raise Refused('fixture cost matching cannot allocate whole informative packages')
    order=sorted(range(len(contexts)),key=lambda i:(-increments[i],i))
    extra=set(order[:remaining//package_cost])
    if any(increments[i]<=0 for i in extra):
        raise Refused('experiment may not fill budget with uninformative packages')
    return dict(configurations=choices,counts=[3 if i in extra else 1 for i in range(len(contexts))],
                selection_cost=selection,planned_cost=base+len(extra)*package_cost,
                switches=switches,extra_packages=len(extra))


def map_decision(signals, accuracy):
    probabilities={h:math.prod(accuracy if value==h else 1-accuracy for value in signals)
                   for h in (0,1)}
    return max((0,1),key=probabilities.get)


def run_arm(world, protocol, directory, *, fixed=None, trace=False):
    name='choose' if fixed is None else 'fixed-'+fixed
    clock=[0]
    runtime=Runtime(Path(directory)/(f'{world.kind}-{world.seed}-{name}.db'),
                    capacity={'flops':protocol['budget_per_arm']},clock=lambda:1000)
    try:
        purposes=Purposes(runtime.store)
        purpose=purposes.authorize('observe',utility_unit=protocol['utility_unit'],
            horizon=len(world.contexts),viability='fixture-read-only',
            constraints=['matched-budget','no-external-effects'],issued_by='operator')
        # Trusted local binding: the fixture has read-only callbacks only. This
        # does not infer a safety guarantee from the names in a purpose record.
        def guard():
            purposes.readonly().resolve('observe',purpose['version'])
        configs=definitions(protocol,world.kind)
        instruments=Instruments(runtime,configs,target='synthetic-host-logs',cycle=lambda:clock[0],check=guard)
        initial=protocol['initial_and_final_configuration']
        instruments.configure(initial,key='initial')
        selection=(len(world.contexts)*(len(configs) if fixed is None else 1)*
                   protocol['selection_cost_per_configuration_and_opportunity'])
        chosen=governed_job(runtime,'select',target='synthetic-host-logs',operation='instrument.select',
            cap={'flops':selection},inputs={'contexts':world.contexts,'definitions':configs,'fixed':fixed},
            do=lambda:plan(world.contexts,configs,protocol,fixed),commit=lambda result:None,check=guard)
        correct=0
        traces=[]
        queries=0
        for index,(context,config,count) in enumerate(zip(world.contexts,chosen['configurations'],chosen['counts'])):
            clock[0]=index
            if instruments.current()['config']['id']!=config:
                instruments.configure(config,key=f'configure-{index}')
            signals=[]
            for replicate in range(count):
                receipt=instruments.observe(f'observe-{index}-{replicate}',
                    {'index':index,'replicate':replicate,'context':context},world.read,
                    event_id=f'event-{index}-{replicate}')
                if receipt['config']!={'id':config,'version':'1'} or receipt['cycle']!=index:
                    raise Refused('observation was attributed to the wrong configuration/cycle')
                signals.append(receipt['data'])
                queries+=1
            accuracy=configs[config]['parameters']['accuracy'][context]
            decision=governed_job(runtime,f'decide-{index}',target='synthetic-host-logs',
                operation='instrument.decide',cap={'flops':protocol['decision_cost']},
                inputs={'signals':signals,'accuracy':accuracy},
                do=lambda:map_decision(signals,accuracy),commit=lambda result:None,check=guard)
            result=world.score(index,decision)
            correct+=result
            if trace:
                traces.append(dict(index=index,context=context,config=config,accuracy=accuracy,
                    signals=signals,decision=decision,correct=result,observation_count=count))
        if instruments.current()['config']['id']!=initial:
            instruments.configure(initial,key='restore')
        record=runtime.store.get('budget',runtime.budget_id)
        spent=record['spent']['flops']
        audit=runtime.budgets.audit(runtime.budget_id)
        if (not audit['balanced'] or spent!=protocol['budget_per_arm']
                or record['available']['flops']!=0 or runtime.budgets.holding_counts()['live']!=0):
            raise Refused('experiment ledger or exact expenditure check failed')
        receipts=runtime.store.find('instrument-receipt')
        counts=Counter(r['operation'] for r in receipts)
        if counts['maintain']!=len(world.contexts) or counts['observe']!=queries:
            raise Refused('experiment lost observation/maintenance receipts')
        return dict(arm=name,seed=world.seed,kind=world.kind,correct=correct,
            quality=correct/len(world.contexts),spent=spent,queries=queries,
            switches=chosen['switches'],selection_cost=selection,
            extra_packages=chosen['extra_packages'],balanced=audit['balanced'],traces=traces)
    finally:
        runtime.close()


def paired_interval(values, *, draws, seed):
    rng=random.Random(seed)
    means=sorted(sum(rng.choices(values,k=len(values)))/len(values) for _ in range(draws))
    return [means[int(0.025*(draws-1))],means[int(0.975*(draws-1))]]


def seeds(protocol, phase):
    return range(protocol[phase+'_seeds']['start'],protocol[phase+'_seeds']['stop'])


def experiment(protocol, directory):
    pilot=[]
    for seed in seeds(protocol,'pilot'):
        world=World(seed,protocol)
        for fixed in sorted(protocol['accuracy']):
            pilot.append(run_arm(world,protocol,directory,fixed=fixed))
    means={name:sum(r['quality'] for r in pilot if r['arm']=='fixed-'+name)/len(seeds(protocol,'pilot'))
           for name in protocol['accuracy']}
    fixed=max(sorted(means),key=means.get)
    evaluation=[]
    for phase,kind in (('evaluation','complementary'),('null','null')):
        for index,seed in enumerate(seeds(protocol,phase)):
            world=World(seed,protocol,kind)
            # Counterbalance execution order; noise does not depend on order.
            arms=(None,fixed) if index%2==0 else (fixed,None)
            rows={arm:run_arm(world,protocol,directory,fixed=arm,trace=index==0) for arm in arms}
            evaluation.append(dict(seed=seed,kind=kind,choose=rows[None],fixed=rows[fixed],
                difference=rows[None]['quality']-rows[fixed]['quality']))
    summaries={}
    for kind in ('complementary','null'):
        rows=[r for r in evaluation if r['kind']==kind]
        differences=[r['difference'] for r in rows]
        summaries[kind]=dict(worlds=len(rows),mean_difference=sum(differences)/len(rows),
            interval=paired_interval(differences,draws=protocol['bootstrap_resamples'],seed=protocol['bootstrap_seed']),
            choose_quality=sum(r['choose']['quality'] for r in rows)/len(rows),
            fixed_quality=sum(r['fixed']['quality'] for r in rows)/len(rows),
            choose_queries=sum(r['choose']['queries'] for r in rows),
            fixed_queries=sum(r['fixed']['queries'] for r in rows),
            spent_per_arm=sum(r['choose']['spent'] for r in rows))
    return dict(pilot=pilot,pilot_quality=means,selected_fixed=fixed,worlds=evaluation,
        summary=summaries,engineering_benefit=summaries['complementary']['interval'][0]>0,
        default_enabled=False,scientific_qualification=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():
        raise SystemExit('refusing to overwrite an experiment artifact')
    protocol=json.loads(PROTOCOL.read_text())
    start=time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='instrumentation-experiment-') as root:
        report=experiment(protocol,root)
    files=[PROTOCOL,Path(__file__),ROOT/'tests/test_instruments.py',
           ROOT/'tests/test_instrumentation_fixture.py',ROOT/'tests/instruments_crash_worker.py']
    files+=sorted((ROOT/'src/brainos').rglob('*.py'))
    report.update(protocol=protocol,seconds=time.perf_counter()-start,
        source_sha256={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x',encoding='utf-8') as stream:
        json.dump(report,stream,indent=2)
        stream.write('\n')
    print(json.dumps({k:report[k] for k in ('selected_fixed','summary','engineering_benefit','seconds')},indent=2))


if __name__=='__main__':
    main()
