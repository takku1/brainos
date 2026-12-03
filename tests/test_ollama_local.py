"""Loopback protocol tests only; the real installed model is never contacted."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.capabilities.ollama import OllamaLocal,OllamaReplyError
from brainos.capabilities.semantic import PROPOSAL_SCHEMA,SemanticProposer
from brainos.kernel.contracts import Refused


@contextmanager
def fake_server(mode='valid'):
    state={'digest':'a'*64,'calls':[],'mode':mode}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def respond(self,body,status=200):
            raw=body if isinstance(body,bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def do_GET(self):
            state['calls'].append((self.path,None))
            if state['mode']=='redirect':
                self.send_response(302)
                self.send_header('Location','https://example.com/')
                self.end_headers()
            elif self.path=='/api/version': self.respond({'version':'fixture-runtime'})
            elif self.path=='/api/tags':
                self.respond({'models':[{'name':'fixture-model','digest':state['digest']}]})
            else: self.respond({'models':[]})
        def do_POST(self):
            request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            state['calls'].append((self.path,request))
            if self.path=='/api/show':
                details={'format':'gguf','quantization_level':'Q4_K_M'}
                self.respond(dict(details=details,remote_host='remote' if state['mode']=='cloud' else ''))
            elif state['mode']=='invalid-json': self.respond(b'{invalid')
            else:
                if state['mode']=='drift': state['digest']='b'*64
                self.respond(dict(model='fixture-model',done=True,done_reason='stop',
                    message=dict(role='assistant',content=json.dumps({'schema':1,'proposals':[]})),
                    prompt_eval_count=2,eval_count=1,total_duration=100,load_duration=10,
                    prompt_eval_duration=20,eval_duration=70))
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/v1',state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


class OllamaLocalTest(unittest.TestCase):
    def test_remote_cloud_proxy_and_ambiguous_endpoints_are_not_accepted(self):
        for endpoint in ('https://api.example.com/v1','http://localhost:11434/v1',
                         'http://127.0.0.1:11434/v1?proxy=x','http://user@127.0.0.1:11434/v1',
                         'http://127.0.0.1:11434/other'):
            with self.subTest(endpoint=endpoint),self.assertRaises(Refused): OllamaLocal(endpoint)
        with fake_server('cloud') as (endpoint,state):
            transport=OllamaLocal(endpoint)
            with self.assertRaises(Refused): transport.inspect('fixture-model')
            with self.assertRaises(Refused): transport.inspect('fixture-model:cloud')
            self.assertFalse(any(path=='/api/chat' for path,_ in state['calls']))

    def test_native_context_schema_decoding_and_usage_are_pinned(self):
        with fake_server() as (endpoint,state):
            transport=OllamaLocal(endpoint)
            pin,metadata=transport.inspect('fixture-model')
            request=dict(identity=pin,settings=dict(context_tokens=8192,max_output_tokens=128,
                temperature=0,seed=1),messages=[dict(role='user',content='propose')],output_schema=PROPOSAL_SCHEMA)
            result=transport(request)
            self.assertTrue(result['complete'])
            self.assertEqual(result['identity'],pin)
            self.assertEqual(result['usage']['prompt_tokens'],2)
            self.assertEqual(result['usage']['fresh_inference_calls'],1)
            body=next(body for path,body in state['calls'] if path=='/api/chat')
            self.assertEqual(body['options']['num_ctx'],8192)
            self.assertEqual(body['options']['num_predict'],128)
            self.assertEqual(body['format'],PROPOSAL_SCHEMA)
            self.assertFalse(body['think'])
            self.assertNotIn('tools',body)

    def test_post_inference_drift_preserves_the_reply_but_refuses_promotion(self):
        with fake_server('drift') as (endpoint,state), tempfile.TemporaryDirectory() as directory:
            transport=OllamaLocal(endpoint)
            pin,_=transport.inspect('fixture-model')
            runtime=Runtime(Path(directory)/'runtime.db',capacity=dict(semantic_calls=1,prompt_tokens=8192,output_tokens=128))
            try:
                capability=SemanticProposer(runtime,transport,pin,target='research',access=lambda:True,max_output_tokens=128)
                with self.assertRaises(Refused): capability.propose('q',system='data',user='observation')
                attempt=runtime.store.find('semantic-attempt')[0]
                self.assertIn('raw_response',attempt['reply'])
                self.assertEqual(attempt['reply']['identity']['model_digest'],'b'*64)
                self.assertEqual(runtime.store.find('semantic-proposal'),[])
                self.assertEqual(runtime.store.get('budget',runtime.budget_id)['spent']['semantic_calls'],1)
            finally:
                runtime.close()

    def test_redirect_is_refused_and_invalid_json_retains_its_original_bytes(self):
        with fake_server('redirect') as (endpoint,state):
            with self.assertRaises(Refused): OllamaLocal(endpoint).inspect('fixture-model')
            self.assertEqual(len(state['calls']),1)
        with fake_server('invalid-json') as (endpoint,state):
            transport=OllamaLocal(endpoint)
            pin,_=transport.inspect('fixture-model')
            with self.assertRaises(OllamaReplyError) as caught:
                transport(dict(identity=pin,settings=dict(context_tokens=8192,max_output_tokens=128,
                    temperature=0,seed=1),messages=[],output_schema=PROPOSAL_SCHEMA))
            self.assertEqual(caught.exception.response_text,'{invalid')
            self.assertFalse(caught.exception.response_truncated)


if __name__=='__main__': unittest.main()
