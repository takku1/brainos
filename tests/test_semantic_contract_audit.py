"""Implementation-audit counterexamples; hypotheses become confirmed by execution."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import threading
import unittest
from unittest.mock import patch

from tests import test_semantic_contract_lifecycle as fixture
from tests.test_semantic_contracts import fixture as protocol_fixture, resign_record
from tests.semantic_contract_reference import Rejected, hashed, prepermit_digest, request_digest


class EvidenceSufficiencyTest(unittest.TestCase):
    @staticmethod
    def replace_content(registry,payload):
        digest=hashed('brainos.evidence-content.v1',payload)
        registry.evidence_contents[digest]=payload
        registry.records['Evidence record','ev1']['content_digest']=digest
        resign_record(registry,'Evidence record','ev1')

    def test_authenticated_account_existence_does_not_support_permission_review(self):
        registry, request = protocol_fixture()
        content = {'principal':'user-1', 'account_exists':True}
        digest = hashed('brainos.evidence-content.v1', content)
        registry.evidence_contents = {digest:content}
        registry.records['Evidence record','ev1']['content_digest'] = digest
        resign_record(registry,'Evidence record','ev1')
        with self.assertRaises(Rejected):
            registry.verify(request, authenticated_sender='cell-a')

    def test_valid_snapshot_produces_independently_derived_claim_not_payload_assertion(self):
        registry,request=protocol_fixture()
        self.replace_content(registry,dict(principal='user-1',permissions=['read','write'],excessive=False))
        result=registry.verify(request,authenticated_sender='cell-a')
        assessment=result['evidence_assessment']
        self.assertEqual(assessment['claim']['claim_type'],'inference')
        self.assertEqual(assessment['claim']['excessive_permissions'],['write'])

    def test_missing_tampered_wrong_subject_and_invalid_permission_evidence_refuse(self):
        for case in ('missing','tampered','subject','boolean','criterion-signature'):
            registry,request=protocol_fixture()
            record=registry.records['Evidence record','ev1']
            if case=='missing':
                registry.evidence_contents.clear()
            elif case=='tampered':
                registry.evidence_contents[record['content_digest']]['permissions'].append('admin')
            elif case=='subject':
                self.replace_content(registry,dict(principal='different',permissions=['read']))
            elif case=='boolean':
                self.replace_content(registry,dict(principal='user-1',permissions=True))
            else:
                registry.evidence_policy_attestations.clear()
            with self.subTest(case=case),self.assertRaises(Rejected):
                registry.verify(request,authenticated_sender='cell-a')

    def test_authenticated_observation_does_not_support_unneeded_change(self):
        registry,request=protocol_fixture()
        self.replace_content(registry,dict(principal='user-1',permissions=['read']))
        request['contract_args']['review_kind']='change'
        registry.permits['permit-1']['digest']=prepermit_digest(request)
        request['payload_digest']=request_digest(request)
        with self.assertRaisesRegex(Rejected,'not supported'):
            registry.verify(request,authenticated_sender='cell-a')


class ValidatorCacheTest(unittest.TestCase):
    def test_source_parsed_once_and_mutable_callers_cannot_poison_cached_validators(self):
        from tests import semantic_contract_reference as reference
        reference._schema_source.cache_clear()
        calls=[]
        original=reference._Extract.feed
        def count(parser,text):
            calls.append(len(text))
            return original(parser,text)
        with patch.object(reference._Extract,'feed',count):
            first=reference.schemas()
            first['strict']['required'].clear()
            second=reference.schemas()
            self.assertTrue(second['strict']['required'])
            reference.Registry()
        self.assertEqual(len(calls),1)
        schema={'type':'integer'}
        reference._shape(schema,1)
        before=reference._validator.cache_info().hits
        reference._shape(deepcopy(schema),2)
        self.assertGreater(reference._validator.cache_info().hits,before)
        with self.assertRaises(Rejected):
            reference._shape(schema,'2')


class LifecycleAuditTest(unittest.TestCase):
    setUp = fixture.LifecycleTest.setUp
    lab = fixture.LifecycleTest.lab
    restart = fixture.LifecycleTest.restart
    receive = fixture.LifecycleTest.receive
    assert_budget = fixture.LifecycleTest.assert_budget

    def pending_external(self):
        lab = self.lab(external=True, hook=fixture.LifecycleTest.crash('after-external-effect'))
        rec = self.receive(lab)
        with self.assertRaises(fixture.Crash):
            lab.commit(rec['key'])
        lab.hook = None
        return lab,rec

    def test_concurrent_recovery_publishes_one_terminal_receipt(self):
        lab, rec = self.pending_external()
        lookup = self.endpoint.lookup
        rendezvous = threading.Barrier(2)
        def simultaneous(r):
            answer = lookup(r)
            rendezvous.wait(timeout=10)
            return answer
        self.endpoint.lookup = simultaneous
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(lab.recover,rec['key']) for _ in range(2)]
            result = [job.result(timeout=15) for job in jobs]
        self.assertEqual([r['state'] for r in result], ['COMMITTED','COMMITTED'])
        self.assertEqual(lab.recover(rec['key'])['receipt_count'], 1)
        self.assertEqual(self.rt.store.count('semantic-contract-receipt'), 1)
        self.assert_budget(spent=10,held=0)

    def test_timeout_worker_cannot_regress_another_workers_terminal_commit(self):
        lab, rec = self.pending_external()
        lookup = self.endpoint.lookup
        rendezvous, committed = threading.Barrier(2), threading.Event()
        counter, mutex = [0], threading.Lock()
        def mixed(r):
            with mutex:
                index=counter[0]
                counter[0]+=1
            answer=lookup(r)
            rendezvous.wait(timeout=10)
            if index:
                if not committed.wait(10):
                    raise RuntimeError('test never observed successful worker')
                raise TimeoutError('late failed lookup')
            return answer
        def recover():
            answer=lab.recover(rec['key'])
            if answer['state']=='COMMITTED':
                committed.set()
            return answer
        self.endpoint.lookup=mixed
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(recover) for _ in range(2)]
            answers=[job.result(timeout=15) for job in jobs]
        self.assertEqual([r['state'] for r in answers], ['COMMITTED','COMMITTED'])
        self.assertEqual(lab.recover(rec['key'])['state'],'COMMITTED')
        self.assert_budget(spent=10,held=0)

    def test_external_endpoint_must_enforce_authority_revoked_after_receiver_check(self):
        lab=self.lab(external=True)
        rec=self.receive(lab)
        apply=self.endpoint.apply
        def revoke_then_apply(r):
            registry=lab.registry()
            registry.grants.clear()
            lab.publish_registry(registry)
            # Model the authoritative endpoint receiving revocation before apply.
            if hasattr(self.endpoint,'publish_authority'):
                self.endpoint.publish_authority(registry)
            return apply(r)
        self.endpoint.apply=revoke_then_apply
        result=lab.commit(rec['key'])
        self.assertEqual(result['state'],'FAILED')
        self.assertEqual(self.endpoint.store.find('endpoint-resource'),[])
        self.assert_budget(spent=10,held=0)

    def test_completed_history_does_not_exhaust_active_request_capacity(self):
        lab=self.lab(max_requests=1)
        committed=lab.commit(self.receive(lab)['key'])
        previous=lab.receipt(committed['last_receipt'])
        self.now=self.request['expires_at_ms']+5000
        next_request=deepcopy(self.request)
        next_request.update(request_id='next',idempotency_key='next',permit_ref='next-permit',
                            issued_at_ms=self.now,expires_at_ms=self.now+1000)
        for ref in next_request['dependencies']:
            if ref['kind']=='resource':
                ref['version']=2
        registry=lab.registry()
        registry.permits['next-permit']=dict(registry.permits['permit-1'],
            digest=prepermit_digest(next_request),expires_at_ms=next_request['expires_at_ms'])
        next_request['payload_digest']=request_digest(next_request)
        lab.publish_registry(registry)
        current=self.receive(lab,next_request)
        self.assertEqual(current['state'],'RESERVED')
        self.assertEqual(lab.receipt(previous['id']),previous)
        self.assert_budget(spent=10,held=10)

    def test_replay_tombstones_keep_minimum_grace_then_reclaim_without_losing_history(self):
        lab=self.lab()
        committed=lab.commit(self.receive(lab)['key'])
        receipt=lab.receipt(committed['last_receipt'])
        self.now=self.request['expires_at_ms']+4999
        self.assertEqual(lab.reclaim()['tombstones_pruned'],0)
        self.assertEqual(self.rt.store.count('semantic-contract-tombstone'),1)
        self.now+=1
        self.assertEqual(lab.reclaim()['tombstones_pruned'],1)
        self.assertEqual(lab.receipt(receipt['id']),receipt)
        self.assertEqual(self.rt.store.count('semantic-contract-history'),1)
        changed=deepcopy(self.request)
        changed.update(issued_at_ms=self.now,expires_at_ms=self.now+1000)
        changed['payload_digest']=request_digest(changed)
        with self.assertRaisesRegex(Rejected,'idempotency'):
            self.receive(lab,changed)

    def test_unknown_effect_is_never_reclaimed_when_retention_time_passes(self):
        lab=self.lab(external=True,max_requests=1,hook=fixture.LifecycleTest.crash('after-charge'))
        rec=self.receive(lab)
        with self.assertRaises(fixture.Crash):
            lab.commit(rec['key'])
        lab.hook=None
        self.now=rec['deadline']+5000
        self.assertEqual(lab.recover(rec['key'])['state'],'RECONCILING')
        self.assertEqual(lab.reclaim()['active'],1)
        self.assertEqual(self.endpoint.calls,0)
        self.assert_budget(spent=10,held=0)

    def test_history_and_replay_capacity_are_reserved_before_work(self):
        for cap in ('max_tombstones','max_history'):
            with self.subTest(cap=cap):
                self.rt.close()
                self.rt=fixture.Runtime(self.root/(cap+'.db'),capacity={'flops':100},clock=lambda:self.now)
                self.registry,self.request=fixture.fenced_fixture()
                lab=self.lab(max_requests=2,**{cap:1})
                self.receive(lab)
                other=deepcopy(self.request)
                other.update(request_id='other',idempotency_key='other')
                other['payload_digest']=request_digest(other)
                with self.assertRaisesRegex(Rejected,'capacity'):
                    self.receive(lab,other)
                self.assert_budget(spent=0,held=10)

    def test_endpoint_expiry_and_resource_fences_are_independent_of_receiver_check(self):
        for case in ('expiry','resource'):
            with self.subTest(case=case):
                self.rt.close()
                self.endpoint.store.close()
                self.rt=fixture.Runtime(self.root/(case+'.db'),capacity={'flops':100},clock=lambda:self.now)
                self.endpoint=fixture.Endpoint(self.root/(case+'-endpoint.db'),lambda:self.now)
                self.addCleanup(self.endpoint.store.close)
                self.registry,self.request=fixture.fenced_fixture()
                lab=self.lab(external=True)
                rec=self.receive(lab)
                if case=='expiry':
                    self.endpoint.clock=lambda:rec['deadline']
                    with self.assertRaises(Rejected):
                        self.endpoint.apply(rec)
                    self.assertEqual(self.endpoint.store.find('endpoint-resource'),[])
                else:
                    resource=fixture.resource_identity(self.request)
                    with self.endpoint.store.transaction():
                        self.endpoint.store.put('endpoint-resource',resource,dict(id=resource,version=2,value=0))
                    result=lab.commit(rec['key'])
                    self.assertEqual(result['state'],'FAILED')
                    self.assertEqual(self.endpoint.store.get('endpoint-resource',resource)['value'],0)

    def test_conflicting_late_endpoint_evidence_creates_incident_without_rewriting_terminal_receipt(self):
        lab,rec=self.pending_external()
        committed=lab.recover(rec['key'])
        original=lab.receipt(committed['last_receipt'])
        evidence=self.endpoint.lookup(rec)
        evidence['effect_status']='verified_not_applied'
        evidence.pop('post_versions',None)
        evidence.pop('applied_at_ms',None)
        result=lab._resolve_external(rec,evidence)
        self.assertEqual(result,committed)
        self.assertEqual(lab.receipt(original['id']),original)
        self.assertEqual(self.rt.store.count('semantic-contract-incident'),1)


if __name__=='__main__':
    unittest.main()
