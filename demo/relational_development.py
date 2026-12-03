"""S6 engineering composition over existing owners; not a production controller.

The driver below is a bounded experiment. Privileged qualification is separate
from learner handlers; no oracle or arbitrary SQL operation is registered.
"""
from copy import deepcopy
from pathlib import Path
import time

from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from brainos.capabilities.semantic import SemanticProposer
from brainos.cognition.modelset import FiniteModelSet
from brainos.cognition.viability import admit
from brainos.ecology.cell import Cell
from brainos.ecology.exchange import Exchange
from brainos.kernel.artifacts import artifact_reference, resolve_reference
from brainos.kernel.contracts import Refused, digest, encode
from brainos.kernel.governance import governed_job
from brainos.kernel.purposes import Purposes
from demo.relational_inquiry import (CONFIG, VERSION, catalog_data, choose_probe,
    new_models, predict, query_rows, row, validate_rule)
from demo.unfamiliar_estate import SQLiteEstate


PROFILE = 's6-relational-engineering-1'
COSTS = {'encounter': 20000, 'question': 3000000, 'learn': 20000,
         'propose': 20000, 'adopt': 20000, 'infer': 20000}


def thaw(value):
    if hasattr(value,'items'): return {k:thaw(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [thaw(v) for v in value]
    return value


def restore_models(state):
    setup = state['setup']
    models = FiniteModelSet(setup['candidates'],predict=predict,
        configurations=setup['configurations'],max_evidence=setup['max_evidence'])
    models.restore_state(state)
    return models


def skill_prediction(skill,catalog,values):
    catalog_data(catalog)
    if (not isinstance(skill,dict) or set(skill)!={'schema','grammar','estate','revision','rules'}
            or type(skill['schema']) is not int or skill['schema']!=1
            or skill['grammar']!=VERSION or skill['estate']!=catalog['estate']
            or type(skill['revision']) is not int or skill['revision']!=catalog['revision']
            or not isinstance(skill['rules'],list) or not 1<=len(skill['rules'])<=128):
        raise Refused('qualified skill applicability differs')
    labels, identities = set(), set()
    for candidate in skill['rules']:
        if (not isinstance(candidate,dict) or set(candidate)!={'id','version','payload'}
                or candidate['version']!=VERSION or candidate['id']!=digest(candidate['payload'])):
            raise Refused('typed retained rule identity differs')
        if candidate['id'] in identities:
            raise Refused('duplicate retained rule identity')
        identities.add(candidate['id'])
        validate_rule(candidate['payload'],catalog)
        labels.add(predict(candidate,dict(catalog=catalog,row=row(values))))
    return next(iter(labels)) if len(labels)==1 else None


def resolver(runtime):
    return {('s6','relational-policy'):lambda ref: runtime.store.get('s6-qualified-skill',ref['id'])}


def resolve_skill(runtime,reference,epoch):
    return resolve_reference(reference,store=runtime.store,resolvers=resolver(runtime),
                             principal=runtime.principal,epoch=epoch)


class RelationalOperation:
    """Trusted data-processing handlers; Activities owns their state and budget."""
    def __init__(self,runtime,estate,operation):
        self.runtime,self.estate,self.operation=runtime,estate,operation

    def guard(self):
        rt=self.runtime
        rt.purposes.readonly().resolve(PROFILE,1)
        return rt.store.get('s6-phase',PROFILE)['phase']

    def observation(self,key,view):
        rt=self.runtime
        receipt=rt.store.get('instrument-receipt',key)
        admitted=rt.store.get('governed-job',key)
        if (admitted['status']!='completed' or admitted['principal']!=rt.principal
                or admitted['budget']!=rt.budget_id or admitted['operation']!='instrument.observe'
                or admitted['target']!=self.estate.id
                or admitted['result']!=receipt['result']
                or receipt['result']['config']!={'id':view,'version':'1'}):
            raise Refused('actual completed observation receipt required')
        data=deepcopy(receipt['result']['data'])
        if data['estate']!=self.estate.id:
            raise Refused('observation estate differs')
        return data

    def __call__(self,context):
        phase=self.guard()
        params,args=thaw(context['params']),thaw(context['args'])
        if self.operation in {'encounter','learn','question','propose'} and phase!='acquiring':
            raise Refused('learning cannot resume during independent evaluation')
        if self.operation=='encounter':
            catalog=self.observation(args['receipt'],'catalog')
            params.update(models=new_models(catalog).snapshot_state(),catalog=catalog,skill=None)
            value=dict(hypotheses=len(params['models']['members']),anomaly_required=False)
        elif self.operation=='learn':
            models=restore_models(params['models'])
            data=self.observation(args['receipt'],'probe')
            catalog=params['catalog']
            if data['revision']!=catalog['revision']:
                raise Refused('probe/catalog causal revision differs')
            value=models.update(dict(catalog=catalog,row=data['row']),data['accepted'],
                                config=CONFIG,evidence=args['receipt'])
            params['models']=models.snapshot_state()
        elif self.operation=='question':
            models=restore_models(params['models'])
            catalog=params['catalog']
            all_rows=query_rows(catalog)
            seen={tuple(e['query']['row']) for e in params['models']['events']}
            possible=[r for r in all_rows if tuple(r) not in seen]
            source=None
            if args.get('semantic_receipt') is not None:
                key=args['semantic_receipt']
                receipt=self.runtime.store.get('governed-job',key)
                owned=self.runtime.store.get('semantic-proposal',key)
                if (receipt['status']!='completed' or receipt['operation']!='semantic.propose'
                        or receipt['principal']!=self.runtime.principal or receipt['budget']!=self.runtime.budget_id
                        or receipt['target']!='s6-semantic' or owned['status']!='unverified'
                        or receipt['result']!={k:v for k,v in owned.items() if k!='id'}):
                    raise Refused('completed untrusted semantic proposal receipt required')
                suggestions=[]
                for proposal in owned['proposals']:
                    if proposal['kind']=='question' and set(proposal['payload'])=={'row'}:
                        try: values=row(proposal['payload']['row'])
                        except Refused: continue
                        if tuple(values) not in seen and values not in suggestions:
                            suggestions.append(values)
                if suggestions:
                    proposed=choose_probe(models,catalog,suggestions,decisions=all_rows,cost=0.01)
                    if proposed['selected'] is not None:
                        possible=suggestions
                        source=key
            value=(choose_probe(models,catalog,possible,decisions=all_rows,cost=0.01) if possible
                   else dict(status='no-unobserved-probes',selected=None,alternatives=[]))
            value['semantic_proposal_source']=source
        elif self.operation=='propose':
            models=restore_models(params['models'])
            if not models.members:
                raise Refused('empty model set requires investigation, not competence promotion')
            catalog=params['catalog']
            value=dict(skill=dict(schema=1,grammar=VERSION,estate=catalog['estate'],
                revision=catalog['revision'],rules=[models.candidate(mid) for mid in models.members]))
        elif self.operation=='adopt':
            cell=self.runtime.store.get('activity-binding',
                self.runtime.store.get('activity-job',context['job_id'])['binding'])['cell']
            message=self.runtime.store.get('comm-message',args['message'])
            identity=self.runtime.store.get('comm-identity',cell)
            if (message['recipient']!=cell or message['recipient_generation']!=identity['generation']
                    or not identity['active'] or message['status']!='delivered'):
                raise Refused('skill adoption requires actual delivery to this generation')
            catalog=self.observation(args['receipt'],'catalog')
            skill=resolve_skill(self.runtime,message['payload']['reference'],catalog['revision'])
            # Validate applicability even if the following inference would abstain.
            skill_prediction(skill,catalog,[None,None])
            params=dict(catalog=catalog,models=None,skill=skill)
            value=dict(adopted=digest(skill),verified=True)
        elif self.operation=='infer':
            if phase!='evaluating':
                raise Refused('independent inference requires a closed acquisition phase')
            if not params.get('skill'):
                value=dict(prediction=None,reason='no-retained-skill')
            else:
                value=dict(prediction=skill_prediction(params['skill'],params['catalog'],args['row']))
        else:
            raise Refused('unregistered learning operation')
        return dict(value=value,params=params)

    def commit(self,context,result):
        phase=self.guard()
        if self.operation in {'encounter','learn','question','propose'} and phase!='acquiring':
            raise Refused('acquisition phase changed before promotion')
        if self.operation in {'adopt','infer'} and phase!='evaluating':
            raise Refused('independent evaluation phase changed before promotion')
        catalog=result['params'].get('catalog')
        if catalog is not None:
            self.estate._check(catalog['revision'])


def open_slice(path,seed=0,*,mechanism='pair-reference',resume=None,transport=None,pin=None):
    if resume is None and Path(path).is_file() and Path(path).stat().st_size:
        raise Refused('existing slice requires its retained budget identity')
    rt=Runtime(path,**({'resume_budget_id':resume} if resume else
        {'capacity':dict(flops=100000000,semantic_calls=2,prompt_tokens=16384,output_tokens=1024)}))
    try:
        estate=SQLiteEstate(rt,seed,mechanism=mechanism)
        if not rt.store.find('purpose-head',id=PROFILE):
            rt.purposes=Purposes(rt.store)
            rt.purposes.authorize(PROFILE,utility_unit='correct-future-decisions',horizon=2,
                viability='authorized-accepted-write',constraints=['no-unverified-mutation'],issued_by='operator')
            with rt.store.transaction():
                rt.store.put('s6-phase',PROFILE,dict(id=PROFILE,phase='acquiring',semantic=pin is not None,
                                                   provider_identity=deepcopy(pin)))
        else:
            rt.purposes=Purposes(rt.store)
        phase=rt.store.get('s6-phase',PROFILE)
        if phase['semantic']!=(pin is not None) or encode(phase['provider_identity'])!=encode(pin):
            raise Refused('semantic composition differs from durable profile')
        def purpose_guard():
            rt.purposes.readonly().resolve(PROFILE,1)
        instrument=Instruments(rt,estate.observation_definitions(),target=estate.id,cycle=lambda:0,
                               check=purpose_guard)
        for name in ('learner','recipient'):
            rt.scheduler.add_cell(Cell(name,1))
        handlers={name:RelationalOperation(rt,estate,name) for name in COSTS}
        semantic=None
        if pin is not None:
            # A closed profile never dispatches transport, including on restart.
            def semantic_access():
                purpose_guard()
                return rt.store.get('s6-phase',PROFILE)['phase']=='acquiring'
            semantic=SemanticProposer(rt,transport or (lambda request: (_ for _ in ()).throw(
                Refused('no fresh semantic transport configured'))),pin,target='s6-semantic',
                access=semantic_access)
            if phase['phase']!='acquiring': semantic.disable()
            handlers['semantic']=semantic.activity_handler()
        activities=rt.open_activities(handlers,concurrent=True,workers=2,
                                      read_only=('semantic','infer'))
        activities.reconcile()
        if phase['phase']!='acquiring': activities.handlers.pop('semantic',None)
        if resume is None:
            activities.intention('inquiry',purpose=PROFILE,resolution='independently qualified retained competence')
            for cell in ('learner','recipient'):
                activities.activity(cell,'inquiry')
                activities.bind(cell,cell,cell)
        else:
            for cell in ('learner','recipient'): activities.attach(cell)
        exchange=Exchange(rt,base_cost=8,byte_cost=1,namespace='s6')
        endpoints={cell:exchange.attach(cell) for cell in ('learner','recipient')}
        return dict(runtime=rt,estate=estate,instrument=instrument,activities=activities,
                    exchange=exchange,endpoints=endpoints,semantic=semantic)
    except BaseException:
        rt.close()
        raise


def run_stage(composition,operation,args=None,*,cell='learner',key):
    activities=composition['activities']
    activity='stage:'+key
    binding='binding:'+key
    activities.activity(activity,'inquiry')
    activities.bind(binding,activity,cell)
    activities.submit(key,binding,operation,args=args or {},cost={'flops':COSTS[operation]})
    result=activities.execute(key)
    if result['status']!='completed':
        raise Refused('stage '+operation+' did not complete: '+str(result['reason']))
    return result['result']['value']


def observe(composition,view,key,inputs=None):
    instrument=composition['instrument']
    instrument.configure(view,key='configure:'+key)
    value=instrument.observe(key,inputs or {},composition['estate'].read)
    # Read the exact authoritative receipt ID, never accept a caller label.
    receipts=composition['runtime'].store.find('instrument-receipt')
    matching=[r for r in receipts if r['result']==value]
    if len(matching)!=1:
        raise Refused('observation receipt identity is ambiguous')
    return matching[0]['id']


def close_acquisition(composition):
    rt=composition['runtime']
    semantic=composition['semantic']
    if semantic is not None: semantic.disable()
    composition['activities'].reconcile()
    with rt.store.transaction():
        rt.purposes.readonly().resolve(PROFILE,1)
        phase=rt.store.get('s6-phase',PROFILE)
        phase['phase']='evaluating'
        rt.store.put('s6-phase',PROFILE,phase)
        rt.store.event('s6-acquisition-closed',profile=PROFILE)
    composition['activities'].handlers.pop('semantic',None)


def qualify(composition,skill,rows,*,key,minimum_coverage=1.0):
    """Privileged evaluator, NOT a learner handler or observation capability."""
    rt,estate=composition['runtime'],composition['estate']
    if (not isinstance(rows,list) or not 1<=len(rows)<=256
            or type(minimum_coverage) not in (int,float) or not 0<minimum_coverage<=1):
        raise Refused('bounded independent qualification cases and threshold required')
    rows=[row(values) for values in rows]
    skill=deepcopy(skill)
    catalog=estate.catalog()
    def guard():
        rt.purposes.readonly().resolve(PROFILE,1)
        if rt.store.get('s6-phase',PROFILE)['phase']!='evaluating' or estate.catalog()!=catalog:
            raise Refused('independent qualification context changed')
    def perform():
        start=time.process_time_ns()
        labels=[skill_prediction(skill,catalog,values) for values in rows]
        expected=[estate.oracle(values) for values in rows]
        errors=sum(label is not None and label!=truth for label,truth in zip(labels,expected))
        coverage=sum(label is not None for label in labels)/len(labels)
        return dict(qualified=not errors and coverage>=minimum_coverage,
            errors=errors,coverage=coverage,cases=len(rows),cpu_ns=time.process_time_ns()-start,
            artifact_digest=digest(skill),skill=skill)
    def publish(result):
        if result['qualified']:
            reference=artifact_reference(namespace='s6',kind='relational-policy',key=key,
                owner=rt.principal,version=VERSION,payload_digest=digest(skill),receipt=key,
                epoch=catalog['revision'],verification='verified')
            rt.store.put('s6-qualified-skill',key,dict(reference=reference,payload=skill))
    result=governed_job(rt,key,target=estate.id,operation='s6.qualify',
        cap={'flops':len(rows)*20000},inputs=dict(skill=skill,rows=rows,minimum_coverage=minimum_coverage),
        do=perform,commit=publish,check=guard)
    reference=(rt.store.get('s6-qualified-skill',key)['reference'] if result['qualified'] else None)
    return dict(result=result,reference=reference)


def safe_apply(composition,reference,values,*,key,continuation=True):
    rt,estate=composition['runtime'],composition['estate']
    catalog=estate.catalog()
    skill=resolve_skill(rt,reference,catalog['revision'])
    values=row(values)
    def guard():
        rt.purposes.readonly().resolve(PROFILE,1)
        if (rt.store.get('s6-phase',PROFILE)['phase']!='evaluating'
                or estate.catalog()!=catalog or digest(resolve_skill(rt,reference,catalog['revision']))!=digest(skill)):
            raise Refused('certified application context changed')
    def certificate():
        registry=[]
        for candidate in skill['rules']:
            accepted=predict(candidate,dict(catalog=catalog,row=values))
            registry.append(dict(id=candidate['id'],version=candidate['version'],
                step=lambda state,action,accepted=accepted: {
                    ('safe' if accepted else 'unsafe') if action=='apply' else state:1},
                observe=lambda state:{'unobserved':1}))
        return admit('apply',models=registry,
            belief_by_model={m['id']:{'initial':1} for m in registry},
            continuations=([dict(id='apply-then-stop',version='1',policy=lambda history:'apply' if not history else 'stop')]
                           if continuation else []),horizon=2,viable=lambda state:state!='unsafe',
            epsilon=0,include_now=True,budget=10000)
    proof=governed_job(rt,key+':admit',target=estate.id,operation='s6.admit',
        cap={'flops':10000},inputs=dict(reference=reference,row=values,continuation=continuation),
        do=certificate,commit=lambda result:None,check=guard)
    if not proof['admitted']:
        return dict(applied=False,certificate=proof)
    outcome=estate.apply(key,values,expected_revision=catalog['revision'],check=guard)
    return dict(applied=True,certificate=proof,outcome=outcome)


def acquire(composition,*,max_probes=12,semantic=False):
    """Bounded driver of existing activities; no oracle calls or truth labels."""
    if type(max_probes) is not int or not 1<=max_probes<=24:
        raise Refused('bounded acquisition horizon required')
    initial=observe(composition,'catalog','encounter')
    run_stage(composition,'encounter',dict(receipt=initial),key='encounter')
    semantic_receipt=None
    if semantic:
        if composition['semantic'] is None:
            raise Refused('semantic arm requires a pinned proposal capability')
        activities=composition['activities']
        activities.activity('semantic-investigation','inquiry')
        activities.bind('semantic-investigation','semantic-investigation','learner')
        prompt=encode(composition['runtime'].scheduler.cells['learner'].params['catalog'])
        activities.submit('semantic-investigation','semantic-investigation','semantic',cost={'flops':1000},
            args=dict(system='You propose bounded investigations, never facts or executable code. '
                'There is a read-only rollback tool accepting a row of two integer or null values. '
                'The observation returns whether the write would be accepted. From this raw catalog, '
                'propose at most two informative test rows. Use kind question, a short statement, '
                'and payload exactly {"row":[value,value]}. Do not claim an acceptance answer.',user=prompt))
        outcome=activities.execute('semantic-investigation')
        if outcome['status']=='completed':
            semantic_receipt=outcome['result']['value']['provenance']['attempt']
        # A paid malformed/failed proposal cannot block the structural control.
    trace=[]
    for index in range(max_probes):
        args={'semantic_receipt':semantic_receipt} if semantic_receipt is not None else {}
        question=run_stage(composition,'question',args,key='question:'+str(index))
        if question['selected'] is None: break
        values=question['selected']['row']
        receipt=observe(composition,'probe','probe:'+str(index),dict(row=values))
        learned=run_stage(composition,'learn',dict(receipt=receipt),key='learn:'+str(index))
        trace.append(dict(row=values,receipt=receipt,members=len(learned['members']),
                          value=question['selected']['value'],
                          semantic_proposal_source=question['semantic_proposal_source']))
        if learned['empty']: break
    proposed=run_stage(composition,'propose',key='proposed-skill')
    return dict(skill=proposed['skill'],trace=trace,semantic_receipt=semantic_receipt)
