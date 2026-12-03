"""Local-only Ollama transport for the optional semantic proposal capability.

Standard-library HTTP, no proxy/redirect/cloud fallback. Registry pins are
trusted-runtime drift checks, not cryptographic/atomic endpoint attestations.
"""
import copy
import base64
import hashlib
import json
import time
from urllib.parse import urlsplit
from urllib.error import HTTPError
from urllib.request import (Request, build_opener, ProxyHandler, HTTPRedirectHandler)

from ..kernel.contracts import Refused
from .semantic import strict_json


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise Refused('semantic provider redirects are forbidden')


class OllamaReplyError(Refused):
    def __init__(self,message,raw):
        super().__init__(message)
        self.response_text=raw[:262144].decode('utf-8',errors='replace')
        self.response_truncated=len(raw)>262144
        self.response_bytes_base64=base64.b64encode(raw[:262144]).decode('ascii')


class OllamaLocal:
    def __init__(self,endpoint='http://127.0.0.1:11434/v1',*,timeout=180):
        parsed=urlsplit(endpoint)
        if (parsed.scheme!='http' or parsed.hostname!='127.0.0.1'
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or parsed.path not in ('','/','/v1','/v1/')
                or parsed.port is None or type(timeout) not in (int,float) or not 0<timeout<=180):
            raise Refused('explicit loopback-only Ollama endpoint and bounded timeout required')
        self.endpoint=endpoint.rstrip('/')
        self.base=f'http://127.0.0.1:{parsed.port}'
        self.timeout=timeout
        self._opener=build_opener(ProxyHandler({}),_NoRedirect())

    def _request(self,path,data=None):
        body=None if data is None else json.dumps(data,ensure_ascii=False,allow_nan=False).encode('utf-8')
        request=Request(self.base+path,data=body,
                        headers={'Content-Type':'application/json'},method='GET' if data is None else 'POST')
        try:
            with self._opener.open(request,timeout=self.timeout) as response:
                raw=response.read(262145)
        except HTTPError as error:
            with error:
                raw=error.read(262145)
            raise OllamaReplyError('local provider HTTP error '+str(error.code),raw) from error
        if len(raw)>262144:
            raise OllamaReplyError('local provider response exceeds byte limit',raw)
        try:
            return strict_json(raw.decode('utf-8')),raw.decode('utf-8')
        except (ValueError,UnicodeError) as error:
            raise OllamaReplyError('local provider returned invalid JSON',raw) from error

    def inspect(self,model):
        if not isinstance(model,str) or not model or ':cloud' in model or len(model)>256:
            raise Refused('explicit local model tag required')
        version,_=self._request('/api/version')
        tags,_=self._request('/api/tags')
        matching=[item for item in tags['models'] if item['name']==model]
        if len(matching)!=1:
            raise Refused('local model is missing or ambiguous')
        show,raw=self._request('/api/show',{'model':model})
        details=show['details']
        if (show.get('remote_host') or show.get('remote_model')
                or details.get('format')!='gguf'):
            raise Refused('cloud/remote/nonlocal model is not allowed')
        checkpoint=matching[0]['digest']
        if len(checkpoint)!=64 or any(c not in '0123456789abcdef' for c in checkpoint):
            raise Refused('full local checkpoint digest required')
        return dict(provider='ollama-local',endpoint=self.endpoint,model=model,
                    model_digest=checkpoint,quantization=details['quantization_level'],
                    runtime_version=version['version']),dict(show=show,tag=matching[0],
                    show_response_sha256=hashlib.sha256(raw.encode('utf-8')).hexdigest())

    def running(self):
        return self._request('/api/ps')[0]

    def __call__(self,request):
        pin=request['identity']
        before,_=self.inspect(pin['model'])
        if before!=pin:
            raise Refused('local model/runtime differs from pinned provider')
        options=request['settings']
        body=dict(model=pin['model'],messages=copy.deepcopy(request['messages']),stream=False,
                  format=copy.deepcopy(request['output_schema']),think=False,keep_alive='120s',
                  options=dict(num_ctx=options['context_tokens'],num_predict=options['max_output_tokens'],
                               temperature=options['temperature'],seed=options['seed']))
        start=time.perf_counter_ns()
        response,raw=self._request('/api/chat',body)
        elapsed=time.perf_counter_ns()-start
        identity_error=None
        try:
            after,_=self.inspect(pin['model'])
        except Exception as error:
            # Preserve a received response even if post-inference registry
            # verification fails. The capability will refuse its promotion.
            after=None
            identity_error=type(error).__name__+': '+str(error)
        message=response.get('message',{})
        usage=dict(prompt_tokens=response.get('prompt_eval_count'),output_tokens=response.get('eval_count'),
            total_duration_ns=response.get('total_duration'),load_duration_ns=response.get('load_duration'),
            prompt_duration_ns=response.get('prompt_eval_duration'),
            generation_duration_ns=response.get('eval_duration'),client_elapsed_ns=elapsed,
            cached_prompt_tokens=response.get('prompt_eval_cached_count'),fresh_inference_calls=1,
            external_api_spend=0)
        return dict(identity=after,mode='fresh',content=message.get('content'),raw_response=raw,
            response_model=response.get('model'),identity_check_error=identity_error,
            complete=response.get('done') is True and response.get('done_reason')=='stop'
                and message.get('role')=='assistant' and not message.get('tool_calls'),usage=usage)
