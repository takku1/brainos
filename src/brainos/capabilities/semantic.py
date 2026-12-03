"""Governed, provider-independent semantic proposals, never execution authority.

Trusted setup supplies the transport, identity pin and access/purpose guard.
Existing Store/governed jobs own persistence, funding and interruption state.
"""
from copy import deepcopy
import json
import math
import threading
import time

from ..kernel.contracts import Refused, digest, encode
from ..kernel.governance import governed_job, reconcile_job


KINDS=('question','hypothesis','concept','relationship','instrumentation','procedure')
PROPOSAL_SCHEMA=dict(type='object',additionalProperties=False,
    required=['schema','proposals'],properties={
        'schema':{'type':'integer','const':1},
        'proposals':dict(type='array',maxItems=8,items=dict(type='object',
            additionalProperties=False,required=['kind','statement','payload'],properties={
                'kind':dict(type='string',enum=list(KINDS)),
                'statement':dict(type='string',minLength=1,maxLength=4096),
                'payload':dict(type='object')}))})


def strict_json(text):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:
                raise Refused('duplicate JSON field')
            result[key]=value
        return result
    def invalid(value):
        raise Refused('nonfinite JSON value')
    def floating(value):
        result=float(value)
        if not math.isfinite(result):
            raise Refused('JSON number exceeds finite range')
        return result
    return json.loads(text,object_pairs_hook=pairs,parse_constant=invalid,parse_float=floating)


def _bounded(value,depth=0):
    if depth>12:
        raise Refused('semantic data depth exceeded')
    if isinstance(value,dict):
        if len(value)>64 or any(not isinstance(key,str) for key in value):
            raise Refused('bounded semantic object required')
        for key,item in value.items():
            _bounded(key,depth+1)
            _bounded(item,depth+1)
    elif isinstance(value,list):
        if len(value)>128:
            raise Refused('semantic list size exceeded')
        for item in value:
            _bounded(item,depth+1)
    elif isinstance(value,str):
        try:
            size=len(value.encode('utf-8'))
        except UnicodeError as error:
            raise Refused('semantic strings require valid Unicode') from error
        if size>16384:
            raise Refused('semantic string size exceeded')
    elif type(value) in (int,float):
        if abs(value)>9007199254740991 or not math.isfinite(value):
            raise Refused('semantic number outside finite safe range')
    elif value is not None and type(value) is not bool:
        raise Refused('semantic outputs must remain JSON data')


def validate_proposals(value):
    _bounded(value)
    if len(encode(value).encode('utf-8'))>65536:
        raise Refused('semantic proposal bytes exceeded')
    if (not isinstance(value,dict) or set(value)!={'schema','proposals'}
            or type(value['schema']) is not int or value['schema']!=1
            or not isinstance(value['proposals'],list) or len(value['proposals'])>8):
        raise Refused('invalid semantic proposal envelope')
    for proposal in value['proposals']:
        if (not isinstance(proposal,dict) or set(proposal)!={'kind','statement','payload'}
                or proposal['kind'] not in KINDS or not isinstance(proposal['payload'],dict)
                or not isinstance(proposal['statement'],str) or not proposal['statement']
                or len(proposal['statement'].encode('utf-8'))>4096):
            raise Refused('invalid untrusted proposal shape')
    return deepcopy(value)


class SemanticProposer:
    def __init__(self,runtime,transport,identity,*,target,access,
                 context_tokens=8192,max_output_tokens=512,max_prompt_bytes=4096,seed=0):
        required={'provider','endpoint','model','model_digest','quantization','runtime_version'}
        if (not isinstance(identity,dict) or set(identity)!=required
                or any(not isinstance(v,str) or not v for v in identity.values())
                or not callable(transport) or not callable(access)):
            raise Refused('trusted pinned provider and access guard required')
        if (type(context_tokens) is not int or not 1<=context_tokens<=8192
                or type(max_output_tokens) is not int or not 1<=max_output_tokens<context_tokens
                or type(max_prompt_bytes) is not int or not 1<=max_prompt_bytes<=4096
                or type(seed) is not int):
            raise Refused('explicit bounded context/output/prompt configuration required')
        if not isinstance(target,str) or not target or len(target.encode('utf-8'))>256:
            raise Refused('bounded semantic target required')
        self.runtime,self.store=runtime,runtime.store
        self._transport,self.identity,self.access=transport,deepcopy(identity),access
        self.target=target
        self.settings=dict(context_tokens=context_tokens,max_output_tokens=max_output_tokens,
                           max_prompt_bytes=max_prompt_bytes,seed=seed,temperature=0)
        self._gate=threading.RLock()
        self._disabled=False

    def disable(self):
        """One-way local quiescence barrier; wait for admitted work to finish.

        S6's existing activity/profile owner must persist evaluation phase and
        remove every semantic/relay handler on restart. This is not that owner.
        """
        with self._gate:
            self._disabled=True
            self._transport=None

    def _guard(self):
        if self._disabled or self.access() is False:
            raise Refused('semantic capability unavailable in this phase/purpose')

    def _job_key(self,key):
        return 'semantic:'+digest([self.runtime.principal,self.runtime.budget_id,self.target,key])

    def activity_handler(self):
        """Trusted staged-job adapter; register with the existing Activities.

        It records parent/child receipt ownership and provides Store-only
        recovery. It is not an LLM orchestrator or a competence qualifier.
        """
        return SemanticActivityHandler(self)

    def propose(self,key,*,system,user):
        with self._gate:
            # Evaluation may not reach even a historical provider-call cache.
            # A cache arm uses an explicit retained-data capability instead.
            self._guard()
            if (not isinstance(key,str) or not key or len(key.encode('utf-8'))>256
                    or not isinstance(system,str) or not isinstance(user,str)):
                raise Refused('bounded key and explicit prompt strings required')
            if len((system+user).encode('utf-8'))>self.settings['max_prompt_bytes']:
                raise Refused('semantic prompt byte budget exceeded')
            request=dict(identity=deepcopy(self.identity),settings=deepcopy(self.settings),
                messages=[{'role':'system','content':system},{'role':'user','content':user}],
                output_schema=deepcopy(PROPOSAL_SCHEMA))
            request_digest=digest(request)
            job=self._job_key(key)
            cap=dict(semantic_calls=1,prompt_tokens=self.settings['context_tokens'],
                     output_tokens=self.settings['max_output_tokens'])
            def perform():
                attempt=dict(id=job,request=deepcopy(request),request_digest=request_digest,
                             status='attempted',started_utc_ns=time.time_ns())
                with self.store.transaction():
                    self.store.put('semantic-attempt',job,attempt)
                try:
                    self._guard()
                    reply=self._transport(deepcopy(request))
                    if isinstance(reply,dict) and isinstance(reply.get('raw_response'),str):
                        attempt['received_raw_response']=reply['raw_response'][:262144]
                        attempt['received_raw_response_truncated']=len(reply['raw_response'])>262144
                        with self.store.transaction():
                            self.store.put('semantic-attempt',job,attempt)
                    # Retain exact received data before interpreting it. It is
                    # not a qualified artifact and cannot authorize a mutation.
                    _bounded(reply)
                    if len(encode(reply).encode('utf-8'))>262144:
                        raise Refused('provider reply exceeds retention limit')
                    attempt.update(status='received',reply=deepcopy(reply))
                    with self.store.transaction():
                        self.store.put('semantic-attempt',job,attempt)
                    if (reply.get('identity')!=self.identity or reply.get('complete') is not True
                            or reply.get('mode') not in ('fresh','recorded-replay')
                            or reply.get('response_model',self.identity['model'])!=self.identity['model']):
                        raise Refused('provider identity/completion/provenance mismatch')
                    usage=reply['usage']
                    for field in ('prompt_tokens','output_tokens','total_duration_ns',
                                  'load_duration_ns','prompt_duration_ns','generation_duration_ns'):
                        if type(usage.get(field)) is not int or usage[field]<0:
                            raise Refused('explicit measured provider usage required')
                    if (usage['prompt_tokens']+usage['output_tokens']>self.settings['context_tokens']
                            or usage['output_tokens']>self.settings['max_output_tokens']):
                        raise Refused('provider exceeded declared token bounds')
                    validation_started=time.process_time_ns()
                    proposals=validate_proposals(strict_json(reply['content']))
                    usage=deepcopy(usage)
                    usage['schema_validation_cpu_ns']=time.process_time_ns()-validation_started
                    return dict(status='unverified',proposals=proposals['proposals'],
                        provenance=dict(mode=reply['mode'],identity=deepcopy(self.identity),
                            request_digest=request_digest,response_digest=digest(reply),attempt=job,
                            schema_digest=digest(PROPOSAL_SCHEMA),settings=deepcopy(self.settings)),
                        usage=deepcopy(usage),reserved_charged_cap=deepcopy(cap))
                except Exception as error:
                    attempt.update(status='failed-or-unknown',error=type(error).__name__+': '+str(error))
                    if hasattr(error,'response_text'):
                        attempt['provider_error_response']=error.response_text
                        attempt['provider_error_response_truncated']=error.response_truncated
                        attempt['provider_error_bytes_base64']=error.response_bytes_base64
                    with self.store.transaction():
                        self.store.put('semantic-attempt',job,attempt)
                    raise
            def commit(result):
                self.store.put('semantic-proposal',job,dict(id=job,**result))
                self.store.event('semantic-proposal-received',job=job,verification='unverified')
            return governed_job(self.runtime,job,target=self.target,operation='semantic.propose',
                cap=cap,inputs=request,do=perform,commit=commit,check=self._guard)


class SemanticActivityHandler:
    def __init__(self,proposer):
        self.proposer=proposer

    def __call__(self,context):
        args=context['args']
        if set(args)!={'system','user'}:
            raise Refused('semantic activity accepts prompt data only')
        proposer=self.proposer
        runtime,store=proposer.runtime,proposer.store
        parent=context['job_id']
        child=proposer._job_key(parent)
        link=dict(id=digest([runtime.principal,runtime.budget_id,parent]),schema=1,
                  principal=runtime.principal,budget=runtime.budget_id,
                  parent=parent,child=child,target=proposer.target)
        with store.transaction():
            owned=store.get('activity-job',parent)
            admitted=store.get('governed-job',parent)
            if (owned['principal']!=runtime.principal or owned['budget']!=runtime.budget_id
                    or admitted['principal']!=runtime.principal or admitted['budget']!=runtime.budget_id
                    or owned['status']!='running' or admitted['status']!='running'):
                raise Refused('semantic call requires its admitted activity owner')
            if store.find('semantic-activity-link',id=link['id']):
                if encode(store.get('semantic-activity-link',link['id']))!=encode(link):
                    raise Refused('semantic activity linkage cannot change')
            else:
                store.put('semantic-activity-link',link['id'],link)
                store.event('semantic-activity-linked',parent=parent,child=child)
        return dict(value=proposer.propose(parent,system=args['system'],user=args['user']))

    def reconcile(self):
        """Settle orphaned linked calls without loading or calling a model.

        Also revisit terminal parents so a crash between parent and child
        settlement cannot strand a holding. Links survive frontend reclamation.
        No recovered model output is returned to an evaluation activity.
        """
        runtime,store=self.proposer.runtime,self.proposer.store
        with store.transaction():
            for candidate in store.find('semantic-activity-link'):
                if candidate['principal']!=runtime.principal or candidate['budget']!=runtime.budget_id:
                    continue
                link=store.get('semantic-activity-link',candidate['id'])
                parent=store.get('governed-job',link['parent'])
                if parent['principal']!=runtime.principal or parent['budget']!=runtime.budget_id:
                    raise Refused('semantic parent receipt scope mismatch')
                if parent['status'] not in {'failed','unknown'}:
                    continue
                existing=store.db.execute('SELECT 1 FROM records WHERE kind=? AND id=?',
                                          ('governed-job',link['child'])).fetchone()
                if not existing:
                    continue  # the process may have died before child admission
                child=store.get('governed-job',link['child'])
                if (child['operation']!='semantic.propose' or child['target']!=link['target']
                        or child['principal']!=runtime.principal or child['budget']!=runtime.budget_id):
                    raise Refused('semantic child receipt scope mismatch')
                reconcile_job(runtime,link['child'])


class RecordedSemanticProvider:
    """Explicit deterministic response replay; no new inference or network."""
    def __init__(self,attempts):
        self._attempts={}
        for record in attempts:
            key=record['request_digest']
            if digest(record['request'])!=key:
                raise Refused('recorded request fingerprint mismatch')
            previous=self._attempts.get(key)
            if previous is not None and digest(previous.get('reply'))!=digest(record.get('reply')):
                raise Refused('ambiguous recorded responses; select the exact attempt')
            self._attempts[key]=deepcopy(record)

    def __call__(self,request):
        start=time.perf_counter_ns()
        record=self._attempts.get(digest(request))
        if record is None or 'reply' not in record:
            raise Refused('no recorded response for the exact pinned request')
        result=deepcopy(record['reply'])
        result['mode']='recorded-replay'
        original=deepcopy(result['usage'].get('original_inference_usage',result['usage']))
        result['usage']['original_inference_usage']=original
        for field in ('prompt_tokens','output_tokens','total_duration_ns','load_duration_ns',
                      'prompt_duration_ns','generation_duration_ns','fresh_inference_calls'):
            result['usage'][field]=0
        result['usage']['replay_lookup_duration_ns']=time.perf_counter_ns()-start
        result['usage']['client_elapsed_ns']=result['usage']['replay_lookup_duration_ns']
        return result
