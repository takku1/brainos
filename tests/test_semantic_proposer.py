"""Governance/isolation of semantic proposals; no real model calls in tests."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.capabilities.semantic import (SemanticProposer,RecordedSemanticProvider,
    strict_json,validate_proposals)
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import reconcile_job
from brainos.kernel.purposes import Purposes


PIN=dict(provider='fixture',endpoint='local-test',model='fixture-model',
         model_digest='a'*64,quantization='fixture',runtime_version='1')
OUTPUT=dict(schema=1,proposals=[dict(kind='hypothesis',statement='Test the proposed relation.',
                                  payload={'candidate':['untrusted','data']})])


def reply():
    return dict(identity=deepcopy(PIN),complete=True,mode='fresh',content=json.dumps(OUTPUT),
        raw_response='exact fixture response',usage=dict(prompt_tokens=20,output_tokens=10,
            total_duration_ns=100,load_duration_ns=10,prompt_duration_ns=20,
            generation_duration_ns=70,fresh_inference_calls=1,external_api_spend=0))


class SemanticProposerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='semantic-proposer-')
        self.addCleanup(self.tmp.cleanup)
        self.runtime=Runtime(Path(self.tmp.name)/'runtime.db',clock=lambda:1000,
            capacity=dict(semantic_calls=10,prompt_tokens=81920,output_tokens=1280))
        self.addCleanup(self.runtime.close)
        self.calls=[]
        self.allowed=True
        def transport(request):
            self.calls.append(deepcopy(request))
            return reply()
        self.capability=SemanticProposer(self.runtime,transport,PIN,target='research',
            access=lambda:self.allowed,max_output_tokens=128)

    def ask(self,key='q'):
        return self.capability.propose(key,system='Propose data only.',user='Inspect the observed entity.')

    def spent(self,calls):
        self.assertTrue(self.runtime.budgets.audit(self.runtime.budget_id)['balanced'])
        self.assertEqual(self.runtime.store.get('budget',self.runtime.budget_id)['spent'],
                         dict(semantic_calls=calls,prompt_tokens=calls*8192,output_tokens=calls*128))

    def test_valid_response_is_unverified_and_retains_exact_request_reply_and_actual_usage(self):
        result=self.ask()
        self.assertEqual(result['status'],'unverified')
        self.assertEqual(result['proposals'],OUTPUT['proposals'])
        self.assertEqual(result['usage']['prompt_tokens'],20)
        self.assertEqual(result['reserved_charged_cap']['prompt_tokens'],8192)
        self.assertEqual(result['provenance']['identity'],PIN)
        attempt=self.runtime.store.find('semantic-attempt')[0]
        self.assertEqual(attempt['request'],self.calls[0])
        self.assertEqual(attempt['reply']['raw_response'],'exact fixture response')
        self.assertEqual(attempt['request']['messages'][1]['content'],'Inspect the observed entity.')
        self.assertEqual(self.runtime.store.find('permit')[0]['operation'],'semantic.propose')
        self.spent(1)

    def test_disabled_and_unfunded_refuse_before_transport(self):
        self.allowed=False
        with self.assertRaises(Refused): self.ask()
        self.assertEqual(self.calls,[])
        self.allowed=True
        holding=self.runtime.budgets.hold(self.runtime.budget_id,self.runtime.principal,
                                        {'semantic_calls':10})
        try:
            with self.assertRaises(Refused): self.ask()
            self.assertEqual(self.calls,[])
            self.assertEqual(self.runtime.store.find('semantic-attempt'),[])
        finally:
            self.runtime.budgets.release(holding)
        self.spent(0)

    def test_retry_does_not_make_another_inference_and_key_input_change_refuses(self):
        first=self.ask()
        self.assertEqual(self.ask(),first)
        self.assertEqual(len(self.calls),1)
        with self.assertRaises(Refused):
            self.capability.propose('q',system='changed',user='changed')
        self.spent(1)

    def test_evaluation_disable_blocks_even_historical_provider_keys(self):
        self.ask()
        self.capability.disable()
        for key in ('q','new'):
            with self.subTest(key=key),self.assertRaises(Refused): self.ask(key)
        self.assertEqual(len(self.calls),1)
        self.spent(1)

    def test_disable_is_a_quiescence_barrier_for_an_inflight_request(self):
        started,release,disabled=threading.Event(),threading.Event(),threading.Event()
        def blocking(request):
            started.set()
            if not release.wait(10): raise RuntimeError('test release timed out')
            return reply()
        self.capability._transport=blocking
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending=pool.submit(self.ask)
            self.assertTrue(started.wait(5))
            def close():
                self.capability.disable()
                disabled.set()
            closing=pool.submit(close)
            self.assertFalse(disabled.wait(0.05))
            release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'unverified')
            closing.result(timeout=5)
        with self.assertRaises(Refused): self.ask('after')
        self.spent(1)

    def test_invalid_json_schema_drift_and_usage_are_paid_and_raw_response_retained(self):
        cases=[]
        invalid=reply();invalid['content']='{"schema":1,"schema":1,"proposals":[]}'
        cases.append(invalid)
        invalid=reply();invalid['content']=json.dumps(dict(OUTPUT,authorized=True));cases.append(invalid)
        invalid=reply();invalid['identity']['model_digest']='b'*64;cases.append(invalid)
        invalid=reply();invalid['usage']['output_tokens']=True;cases.append(invalid)
        invalid=reply();invalid['usage']['output_tokens']=129;cases.append(invalid)
        for index,response in enumerate(cases):
            self.capability._transport=lambda request:deepcopy(response)
            with self.subTest(index=index),self.assertRaises(Refused): self.ask(str(index))
        self.assertEqual(self.runtime.store.find('semantic-proposal'),[])
        self.assertTrue(all(r['reply']['raw_response']=='exact fixture response'
                            for r in self.runtime.store.find('semantic-attempt')))
        self.spent(len(cases))

    def test_purpose_change_during_inference_prevents_promotion_but_keeps_reply(self):
        def change(request):
            self.allowed=False
            return reply()
        self.capability._transport=change
        with self.assertRaises(Refused): self.ask()
        self.assertEqual(self.runtime.store.find('semantic-proposal'),[])
        self.assertEqual(self.runtime.store.find('semantic-attempt')[0]['status'],'received')
        self.spent(1)

    def test_interruption_is_settled_unknown_without_resubmitting(self):
        class Cut(BaseException): pass
        self.capability._transport=lambda request:(_ for _ in ()).throw(Cut())
        with self.assertRaises(Cut): self.ask()
        job=self.runtime.store.find('governed-job')[0]['id']
        self.assertEqual(reconcile_job(self.runtime,job)['status'],'unknown')
        self.capability._transport=lambda request:self.fail('unknown inference resubmitted')
        with self.assertRaises(Refused): self.ask()
        self.spent(1)

    def test_recorded_transport_is_labelled_replay_with_no_fresh_inference(self):
        original=self.ask()
        records=self.runtime.store.find('semantic-attempt')
        replay=SemanticProposer(self.runtime,RecordedSemanticProvider(records),PIN,
            target='replay',access=lambda:True,max_output_tokens=128)
        result=replay.propose('q',system='Propose data only.',user='Inspect the observed entity.')
        self.assertEqual(result['proposals'],original['proposals'])
        self.assertEqual(result['provenance']['mode'],'recorded-replay')
        self.assertEqual(result['usage']['fresh_inference_calls'],0)
        self.assertEqual(result['usage']['original_inference_usage']['fresh_inference_calls'],1)
        self.assertEqual(len(self.calls),1)
        with self.assertRaises(Refused):
            replay.propose('different',system='different',user='different')
        self.spent(3)

    def test_proposal_payload_is_data_and_cannot_execute_or_claim_verification(self):
        output=deepcopy(OUTPUT)
        output['proposals'][0]['payload']={'execute':'delete everything','permit':'forged'}
        response=reply();response['content']=json.dumps(output)
        self.capability._transport=lambda request:response
        self.assertEqual(self.ask()['status'],'unverified')
        self.assertEqual(self.runtime.store.find('effect'),[])
        with self.assertRaises(Refused):
            validate_proposals(dict(output,verification='verified'))

    def test_prompt_limits_and_nonfinite_data_refuse_without_inference(self):
        with self.assertRaises(Refused):
            self.capability.propose('oversized',system='',user='a'*4097)
        with self.assertRaises(Refused): strict_json('{"x":NaN}')
        with self.assertRaises(Refused):
            validate_proposals(dict(schema=True,proposals=[]))
        self.assertEqual(self.calls,[])
        self.spent(0)

    def test_replay_refuses_ambiguous_responses_and_tampered_request_fingerprints(self):
        self.ask()
        record=self.runtime.store.find('semantic-attempt')[0]
        altered=deepcopy(record)
        altered['reply']['content']='{"schema":1,"proposals":[]}'
        with self.assertRaises(Refused):
            RecordedSemanticProvider([record,altered])
        altered=deepcopy(record)
        altered['request']['messages'][1]['content']='different request'
        with self.assertRaises(Refused):
            RecordedSemanticProvider([altered])

    def test_json_exponent_overflow_is_not_accepted_as_a_finite_number(self):
        with self.assertRaises(Refused): strict_json('{"value":1e999}')

    def test_malformed_unicode_still_retains_the_received_wire_text(self):
        response=reply()
        response['content']='\ud800'
        response['raw_response']='{"content":"\\ud800"}'
        self.capability._transport=lambda request:response
        with self.assertRaises(Refused): self.ask()
        attempt=self.runtime.store.find('semantic-attempt')[0]
        self.assertEqual(attempt['received_raw_response'],response['raw_response'])
        self.spent(1)

    def test_existing_purpose_owner_can_persist_the_model_access_fence_across_restart(self):
        owner=Purposes(self.runtime.store)
        owner.authorize('research-phase',utility_unit='proposal',horizon=2,
            viability='laboratory-only',constraints=['acquisition-only'],issued_by='operator')
        calls=[]
        def transport(request):
            calls.append(request)
            return reply()
        cap=SemanticProposer(self.runtime,transport,PIN,target='persistent-phase',
            access=lambda:owner.readonly().resolve('research-phase',1),max_output_tokens=128)
        cap.propose('first',system='data only',user='observations')
        cap.disable()
        owner.revise('research-phase',constraints=['model-disconnected'],issued_by='operator')
        path,budget=self.runtime.store.path,self.runtime.budget_id
        self.runtime.close()
        restored=Runtime(path,resume_budget_id=budget,clock=lambda:1000)
        try:
            reader=Purposes(restored.store).readonly()
            new_cap=SemanticProposer(restored,transport,PIN,target='persistent-phase',
                access=lambda:reader.resolve('research-phase',1),max_output_tokens=128)
            for key in ('first','new'):
                with self.subTest(key=key),self.assertRaises(Refused):
                    new_cap.propose(key,system='data only',user='observations')
            self.assertEqual(len(calls),1)
            self.assertEqual(restored.store.count('semantic-attempt'),1)
            self.assertTrue(restored.budgets.audit(budget)['balanced'])
        finally:
            restored.close()


if __name__=='__main__':
    unittest.main()
