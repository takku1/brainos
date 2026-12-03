"""Durable lifecycle/recovery proofs for the standalone Semantic Contracts prototype."""
from copy import deepcopy
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
import threading
import json
import subprocess
import sys
from pathlib import Path

from tests.test_semantic_contracts import fixture
from tests.semantic_contract_reference import Rejected, canonical, prepermit_digest, request_digest
from tests.semantic_contract_lifecycle import (Crash, LifecycleLab, resource_identity,
                                              _grant_identity, _request_grant)
from brainos.app.runtime import Runtime
from brainos.kernel.store import Store


def fenced_fixture(**kwargs):
    registry, request = fixture(**kwargs)
    resource = resource_identity(request)
    registry.versions['resource-owner', 'resource', resource] = 1
    request['dependencies'].append(dict(issuer='resource-owner', kind='resource', id=resource, version=1))
    if 'permit_ref' in request:
        registry.permits[request['permit_ref']]['digest'] = prepermit_digest(request)
    request['payload_digest'] = request_digest(request)
    return registry, request


class Endpoint:
    """Separate persistent service with conditional, idempotent operations.

    It never reads the receiver Store. Its independently committed effect log
    survives receiver crashes. lookup has an explicit unknown result, NOT a
    trigger to apply again. This fixture is the authenticated endpoint oracle.
    """
    def __init__(self, path, clock):
        self.store, self.clock = Store(path), clock
        self.hidden = self.unavailable = self.drop_reply = False
        self.calls = 0

    def publish_authority(self, registry):
        """Trusted external-owner command, not receiver-supplied authorization.

        In this fixture the authoritative grant/permit fences share the same
        endpoint transaction as the resource mutation. Production requires an
        equivalent endpoint-enforced mechanism, not a pre-dispatch callback.
        """
        with self.store.transaction():
            previous=self.store.find('endpoint-authority')
            old=previous[0] if previous else None
            old_grants={tuple(g[:3])+(canonical(g[3]),g[4]) for g in old['grants']} if old else set()
            grants=set(registry.grants)
            old_ids=set(old['identities']) if old else set()
            epochs=dict(old['epochs']) if old else {}
            permits=deepcopy(registry.permits)
            retired=set(old['retired']) if old else set()
            for grant in old_grants|grants:
                key=_grant_identity(grant)
                before=grant in old_grants and grant[0] in old_ids
                after=grant in grants and grant[0] in registry.identities
                epochs[key]=epochs.get(key,1)+(int(before!=after) if old else 0)
                if not after:
                    for ref,permit in list(permits.items()):
                        if _request_grant(permit)==grant:
                            permits.pop(ref)
            if old:
                retired.update(set(old['permits'])-set(permits))
                for ref,permit in permits.items():
                    if ref in retired or (ref in old['permits'] and permit!=old['permits'][ref]):
                        raise Rejected('endpoint permit was revoked/rebound; use new identity')
            self.store.put('endpoint-authority','current',dict(
                identities=sorted(registry.identities),
                grants=[list(g[:3])+[json.loads(g[3]),g[4]] for g in grants],
                epochs=epochs,permits=permits,retired=sorted(retired)))

    def _authorized(self,rec,now):
        rows=self.store.find('endpoint-authority')
        if not rows:
            return False
        authority=rows[0]
        request=rec['request']
        grant=_request_grant(request)
        grants={tuple(g[:3])+(canonical(g[3]),g[4]) for g in authority['grants']}
        if (request['sender'] not in authority['identities'] or grant not in grants
                or authority['epochs'].get(_grant_identity(grant))!=rec['authorization_version']
                or request['payload_digest']!=request_digest(request)):
            return False
        if rec['effect']=='write':
            permit=authority['permits'].get(request.get('permit_ref'))
            expected=dict(sender=request['sender'],principal=request['principal'],
                environment=request['environment'],scope=request['scope'],operation=request['operation'],
                digest=prepermit_digest(request))
            if (not isinstance(permit,dict)
                    or {k:v for k,v in permit.items() if k!='expires_at_ms'}!=expected
                    or type(permit.get('expires_at_ms')) is not int
                    or not now<permit['expires_at_ms']<=request['expires_at_ms']):
                return False
        return True

    def apply(self, rec):
        self.calls += 1
        if self.unavailable:
            raise TimeoutError('endpoint unavailable')
        with self.store.transaction():
            now=self.clock()
            old_time=self.store.find('endpoint-clock')
            if type(now) is not int or now<0 or (old_time and now<old_time[0]['last']):
                raise Rejected('endpoint trusted clock rollback/unavailable')
            self.store.put('endpoint-clock','current',dict(last=now))
            request=rec['request']
            if (now>=request['expires_at_ms'] or now>=rec['deadline']
                    or request['issued_at_ms']>now+5000):
                raise Rejected('endpoint expiry/skew refuses before idempotency lookup')
            old = self.store.find('endpoint-effect', id=rec['key'])
            if old:
                if old[0]['payload_digest'] != rec['request']['payload_digest']:
                    raise Rejected('endpoint key conflict')
                return old[0]
            resource = resource_identity(rec['request'])
            expected = [d for d in rec['request']['dependencies'] if
                (d['issuer'], d['kind'], d['id']) == ('resource-owner', 'resource', resource)]
            current = self.store.find('endpoint-resource', id=resource)
            current = current[0] if current else dict(id=resource, version=1, value=0)
            result = dict(id=rec['key'], effect_id=rec['key'], payload_digest=rec['request']['payload_digest'],
                          scope=rec['request']['scope'], effect_status='verified_not_applied')
            authorized=self._authorized(rec,now)
            if authorized and rec['effect'] == 'read':
                result.update(effect_status='not_attempted', read_at_ms=now,
                              authorization_version=rec['authorization_version'])
            elif authorized and len(expected) == 1 and current['version'] == expected[0]['version']:
                current.update(value=current['value'] + 1, version=current['version'] + 1)
                self.store.put('endpoint-resource', resource, current)
                result.update(effect_status='verified_applied', applied_at_ms=now,
                              authorization_version=rec['authorization_version'],
                              post_versions=[dict(expected[0], version=current['version'])])
            self.store.put('endpoint-effect', rec['key'], result)
        if self.drop_reply:
            raise TimeoutError('reply lost after durable apply')
        return result

    def lookup(self, rec):
        if self.unavailable:
            raise TimeoutError('lookup unavailable')
        if self.hidden:
            return None
        rows = self.store.find('endpoint-effect', id=rec['key'])
        return rows[0] if rows else None


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='semantic-contract-lifecycle-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.now = 1000000
        self.rt = Runtime(self.root/'receiver.db', capacity={'flops': 100}, clock=lambda: self.now)
        self.addCleanup(lambda: self.rt.close())
        self.registry, self.request = fenced_fixture()
        self.endpoint = Endpoint(self.root/'endpoint.db', lambda: self.now)
        self.addCleanup(self.endpoint.store.close)

    def lab(self, *, external=False, hook=None, initialize=True, **kwargs):
        if external and initialize:
            self.endpoint.publish_authority(self.registry)
        return LifecycleLab(self.rt, clock=lambda: self.now,
            registry=self.registry if initialize else None,
            routes={'review': 'endpoint' if external else 'internal'},
            endpoints={'endpoint': self.endpoint}, hook=hook, **kwargs)

    def restart(self, *, external=False):
        bid = self.rt.budget_id
        self.rt.close()
        self.rt = Runtime(self.root/'receiver.db', clock=lambda: self.now, resume_budget_id=bid)
        return self.lab(external=external, initialize=False)

    def receive(self, lab, request=None):
        return lab.receive(request or self.request, authenticated_sender='cell-a')

    def assert_budget(self, *, spent, held):
        rec = self.rt.store.get('budget', self.rt.budget_id)
        self.assertEqual(rec['spent']['flops'], spent)
        audit = self.rt.budgets.audit(self.rt.budget_id)
        self.assertTrue(audit['balanced'])
        self.assertEqual(audit['detail']['flops']['held'], held)

    @staticmethod
    def crash(stage):
        def hook(at):
            if at == stage:
                raise Crash(stage)
        return hook

    def test_internal_commit_receipt_and_replay_do_not_repeat_work(self):
        lab = self.lab()
        rec = self.receive(lab)
        self.assertEqual(rec['state'], 'RESERVED')
        self.assert_budget(spent=0, held=10)
        committed = lab.commit(rec['key'])
        self.assertEqual(committed['state'], 'COMMITTED')
        self.assertEqual(lab.receipt(committed['last_receipt'])['effect_status'], 'verified_applied')
        resource = self.rt.store.get('semantic-contract-resource', resource_identity(self.request))
        self.assertEqual((resource['value'], resource['version']), (1, 2))
        self.assertEqual(self.receive(lab), committed)  # Even after its own version advances.
        self.assertEqual(lab.commit(rec['key']), committed)
        self.assert_budget(spent=10, held=0)

    def test_expired_replay_rejected_before_lookup(self):
        lab = self.lab()
        lab.commit(self.receive(lab)['key'])
        self.now = self.request['expires_at_ms']
        with self.assertRaises(Rejected):
            self.receive(lab)
        self.assert_budget(spent=10, held=0)

    def test_same_key_different_payload_rejected_without_new_hold(self):
        lab = self.lab()
        self.receive(lab)
        changed = dict(self.request, request_id='changed')
        changed['payload_digest'] = request_digest(changed)
        with self.assertRaisesRegex(Rejected, 'idempotency'):
            self.receive(lab, changed)
        self.assert_budget(spent=0, held=10)

    def test_read_has_authorized_receipt_without_mutation(self):
        self.registry, self.request = fenced_fixture(effect='read', evidence=False, qualification=False)
        lab = self.lab()
        rec = lab.commit(self.receive(lab)['key'])
        self.assertEqual(rec['state'], 'COMMITTED')
        receipt = lab.receipt(rec['last_receipt'])
        self.assertEqual(receipt['effect_status'], 'not_attempted')
        self.assertNotIn('permit_ref', receipt)
        self.assertEqual(self.rt.store.find('semantic-contract-resource'), [])
        self.assert_budget(spent=10, held=0)

    def test_expiry_and_revocation_before_attempt_release_unused_hold(self):
        for case in ('expiry', 'policy', 'permit', 'sender'):
            with self.subTest(case=case):
                # Independent worlds: the expiry world must not roll a trusted
                # clock or policy version backward to start the next case.
                self.rt.close()
                self.now = 1000000
                self.rt = Runtime(self.root/(case + '.db'), capacity={'flops': 100}, clock=lambda: self.now)
                self.registry, self.request = fenced_fixture()
                lab = self.lab()
                rec = self.receive(lab)
                facts = lab.registry()
                if case == 'expiry':
                    self.now = rec['deadline']
                elif case == 'policy':
                    facts.versions['kernel', 'policy', 'access'] = 2
                elif case == 'permit':
                    facts.permits.clear()
                else:
                    facts.identities.clear()
                if case != 'expiry':
                    lab.publish_registry(facts)
                result = lab.commit(rec['key'])
                self.assertIn(result['state'], ('EXPIRED', 'CANCELLED'))
                self.assert_budget(spent=0, held=0)

    def test_restart_after_reserve_cancels_and_refunds_unattempted(self):
        lab = self.lab(hook=self.crash('after-reserve'))
        with self.assertRaises(Crash):
            self.receive(lab)
        lab = self.restart()
        rec = lab.recover(lab.key(self.request))
        self.assertEqual(rec['state'], 'CANCELLED')
        self.assert_budget(spent=0, held=0)
        self.assertEqual(lab.recover(rec['key']), rec)

    def test_restart_after_charge_keeps_attempted_cost_without_replay(self):
        lab = self.lab(hook=self.crash('after-charge'))
        rec = self.receive(lab)
        with self.assertRaises(Crash):
            lab.commit(rec['key'])
        lab = self.restart()
        rec = lab.recover(rec['key'])
        self.assertEqual(rec['state'], 'FAILED')
        self.assertEqual(lab.receipt(rec['last_receipt'])['effect_status'], 'verified_not_applied')
        self.assertEqual(self.rt.store.find('semantic-contract-resource'), [])
        self.assert_budget(spent=10, held=0)

    def test_crash_after_internal_mutation_rolls_back_effect_not_cost(self):
        lab = self.lab(hook=self.crash('after-internal-mutation'))
        rec = self.receive(lab)
        with self.assertRaises(Crash):
            lab.commit(rec['key'])
        lab = self.restart()
        self.assertEqual(self.rt.store.find('semantic-contract-resource'), [])
        rec = lab.recover(rec['key'])
        self.assertEqual(rec['state'], 'FAILED')
        self.assert_budget(spent=10, held=0)

    def test_crash_after_commit_does_not_lose_or_repeat_effect(self):
        lab = self.lab(hook=self.crash('after-commit'))
        rec = self.receive(lab)
        with self.assertRaises(Crash):
            lab.commit(rec['key'])
        lab = self.restart()
        self.assertEqual(lab.recover(rec['key'])['state'], 'COMMITTED')
        self.assertEqual(self.receive(lab)['state'], 'COMMITTED')
        self.assert_budget(spent=10, held=0)

    def test_external_lost_reply_reconciles_without_second_apply(self):
        lab = self.lab(external=True)
        self.endpoint.drop_reply = True
        rec = lab.commit(self.receive(lab)['key'])
        self.assertEqual(rec['state'], 'COMMITTED')
        self.assertEqual(self.endpoint.calls, 1)
        self.assertEqual(lab.receipt(rec['last_receipt'])['effect_status'], 'verified_applied')
        self.assert_budget(spent=10, held=0)

    def test_restart_after_external_effect_queries_durable_endpoint(self):
        lab = self.lab(external=True, hook=self.crash('after-external-effect'))
        rec = self.receive(lab)
        with self.assertRaises(Crash):
            lab.commit(rec['key'])
        self.endpoint.store.close()
        self.endpoint = Endpoint(self.root/'endpoint.db', lambda: self.now)
        self.addCleanup(self.endpoint.store.close)
        lab = self.restart(external=True)
        result = lab.recover(rec['key'])
        self.assertEqual(result['state'], 'COMMITTED')
        self.assertEqual(self.endpoint.calls, 0)
        self.assert_budget(spent=10, held=0)

    def test_unknown_at_deadline_stays_reconciling_with_linked_receipts(self):
        lab = self.lab(external=True, hook=self.crash('after-external-effect'))
        rec = self.receive(lab)
        with self.assertRaises(Crash):
            lab.commit(rec['key'])
        lab = self.restart(external=True)
        self.endpoint.hidden = True
        self.now = rec['deadline']
        unresolved = lab.recover(rec['key'])
        self.assertEqual(unresolved['state'], 'RECONCILING')
        first = lab.receipt(unresolved['last_receipt'])
        self.assertEqual((first['status'], first['effect_status']), ('unresolved', 'unknown'))
        self.assertEqual(lab.recover(rec['key'])['receipt_count'], 1)
        self.endpoint.hidden = False
        committed = lab.recover(rec['key'])
        second = lab.receipt(committed['last_receipt'])
        self.assertEqual(second['previous_receipt_id'], first['id'])
        self.assertEqual(second['effect_status'], 'verified_applied')
        self.assertEqual(lab.receipt(first['id']), first)
        self.assertEqual(self.endpoint.calls, 1)
        self.assert_budget(spent=10, held=0)

    def test_clock_rollback_registry_outage_and_restart_identity_fail_closed(self):
        lab = self.lab()
        rec = self.receive(lab)
        lab.available = False
        with self.assertRaises(Rejected):
            lab.commit(rec['key'])
        lab.available = True
        self.now -= 1
        with self.assertRaises(Rejected):
            lab.commit(rec['key'])
        self.assert_budget(spent=0, held=10)
        with self.assertRaises(Rejected):
            self.lab(initialize=False, prices={'review': 1})

    def test_external_read_never_mutates_and_needs_no_write_permit(self):
        self.registry, self.request = fenced_fixture(effect='read', evidence=False, qualification=False)
        lab = self.lab(external=True)
        result = lab.commit(self.receive(lab)['key'])
        self.assertEqual(result['state'], 'COMMITTED')
        self.assertEqual(lab.receipt(result['last_receipt'])['effect_status'], 'not_attempted')
        self.assertEqual(self.endpoint.store.find('endpoint-resource'), [])
        self.assert_budget(spent=10, held=0)

    def test_two_tenants_with_same_local_resource_id_are_isolated(self):
        self.registry, self.request = fenced_fixture(evidence=False, qualification=False)
        other = deepcopy(self.request)
        other['scope']['tenant'] = 'other-tenant'
        other['request_id'] = other['idempotency_key'] = 'other-tenant'
        other['permit_ref'] = 'permit-other'
        resource = resource_identity(other)
        self.registry.versions['resource-owner', 'resource', resource] = 1
        for d in other['dependencies']:
            if d['kind'] == 'resource':
                d['id'] = resource
        self.registry.grants.add(('cell-a', other['principal'], other['environment'],
                                  canonical(other['scope']), other['operation']))
        self.registry.permits['permit-other'] = dict(self.registry.permits['permit-1'],
            scope=other['scope'], digest=prepermit_digest(other))
        other['payload_digest'] = request_digest(other)
        lab = self.lab()
        self.assertEqual(lab.commit(self.receive(lab)['key'])['state'], 'COMMITTED')
        self.assertEqual(lab.commit(self.receive(lab, other)['key'])['state'], 'COMMITTED')
        resources = self.rt.store.find('semantic-contract-resource')
        self.assertEqual(len(resources), 2)
        self.assertEqual([r['value'] for r in resources], [1, 1])
        self.assert_budget(spent=20, held=0)

    def test_concurrent_internal_attempts_use_one_scoped_compare_and_set(self):
        other = deepcopy(self.request)
        other['request_id'] = other['idempotency_key'] = 'concurrent'
        other['permit_ref'] = 'concurrent-permit'
        self.registry.permits['concurrent-permit'] = dict(self.registry.permits['permit-1'],
                                                         digest=prepermit_digest(other))
        other['payload_digest'] = request_digest(other)
        lab = self.lab()
        first, second = self.receive(lab), self.receive(lab, other)
        barrier = threading.Barrier(2)
        lab.hook = lambda stage: barrier.wait(timeout=10) if stage == 'after-charge' else None
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(lab.commit, r['key']) for r in (first, second)]
            states = sorted(job.result(timeout=15)['state'] for job in jobs)
        self.assertEqual(states, ['COMMITTED', 'FAILED'])
        self.assertEqual(self.rt.store.get('semantic-contract-resource', resource_identity(self.request))['value'], 1)
        self.assert_budget(spent=20, held=0)

    def test_verified_external_post_version_advances_known_owner_pointer(self):
        lab = self.lab(external=True)
        result = lab.commit(self.receive(lab)['key'])
        self.assertEqual(result['state'], 'COMMITTED')
        self.assertEqual(lab.registry().versions['resource-owner', 'resource', resource_identity(self.request)], 2)

    def test_authenticated_but_invalid_proposal_has_durable_rejection(self):
        self.request['contract_args']['review_kind'] = 'invalid'
        self.request['payload_digest'] = request_digest(self.request)
        lab = self.lab()
        result = self.receive(lab)
        self.assertEqual(result['state'], 'REJECTED')
        self.assertEqual(lab.receipt(result['last_receipt'])['effect_status'], 'not_attempted')
        self.assertEqual(self.receive(lab), result)
        self.assert_budget(spent=0, held=0)

    def test_recovery_fences_a_paused_internal_attempt_before_it_can_mutate(self):
        lab = self.lab()
        rec = self.receive(lab)
        charged, resume = threading.Event(), threading.Event()
        def hook(stage):
            if stage == 'after-charge':
                charged.set()
                if not resume.wait(10):
                    raise TimeoutError('test did not release paused attempt')
        lab.hook = hook
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(lab.commit, rec['key'])
            try:
                self.assertTrue(charged.wait(10))
                recovered = lab.recover(rec['key'])
                self.assertEqual(recovered['state'], 'FAILED')
            finally:
                resume.set()
            final = pending.result(timeout=15)
        self.assertEqual(final, recovered)
        self.assertEqual(final['receipt_count'], 1)
        self.assertEqual(self.rt.store.find('semantic-contract-resource'), [])
        self.assert_budget(spent=10, held=0)

    def test_applied_receipt_requires_a_real_matching_settlement(self):
        lab = self.lab()
        rec = self.receive(lab)
        # No expenditure occurred; a plausible-looking reference is not payment.
        rec.update(attempted=True, settlement='forged-settlement')
        fence = [d for d in self.request['dependencies'] if d['kind'] == 'resource'][0]
        with self.rt.store.transaction(), self.assertRaises((Rejected, ValueError)):
            lab._receipt(rec, 'committed', 'verified_applied',
                         post_versions=[dict(fence, version=2)])
        self.assert_budget(spent=0, held=10)

    def test_malformed_endpoint_receipts_never_certify_applied_state(self):
        for case in ('payload', 'scope', 'post-version', 'duplicate-version', 'late-apply'):
            with self.subTest(case=case):
                self.rt.close()
                self.endpoint.store.close()
                self.rt = Runtime(self.root/(case+'.db'), capacity={'flops': 100}, clock=lambda: self.now)
                self.endpoint = Endpoint(self.root/(case+'-endpoint.db'), lambda: self.now)
                self.addCleanup(self.endpoint.store.close)
                self.registry, self.request = fenced_fixture()
                self.request['request_id'] = self.request['idempotency_key'] = case
                self.registry.permits['permit-1']['digest'] = prepermit_digest(self.request)
                self.request['payload_digest'] = request_digest(self.request)
                lab = self.lab(external=True, hook=self.crash('after-external-effect'))
                rec = self.receive(lab)
                with self.assertRaises(Crash):
                    lab.commit(rec['key'])
                result = self.endpoint.store.get('endpoint-effect', rec['key'])
                if case == 'payload':
                    result['payload_digest'] = '0'*64
                elif case == 'scope':
                    result['scope'] = dict(result['scope'], tenant='other')
                elif case == 'post-version':
                    result['post_versions'][0]['version'] += 1
                elif case == 'duplicate-version':
                    result['post_versions'].append(dict(result['post_versions'][0], version=99))
                else:
                    result['applied_at_ms'] = rec['deadline']
                with self.endpoint.store.transaction():
                    self.endpoint.store.put('endpoint-effect', rec['key'], result)
                lab.hook = None
                final = lab.recover(rec['key'])
                self.assertEqual(final['state'], 'RECONCILING')
                self.assertIsNone(final['last_receipt'])
                self.assert_budget(spent=10, held=0)

    def test_abrupt_process_death_at_six_durable_boundaries(self):
        cases = [('after-reserve', 'internal', 'CANCELLED', 0),
                 ('after-charge', 'internal', 'FAILED', 10),
                 ('after-internal-mutation', 'internal', 'FAILED', 10),
                 ('after-external-effect', 'endpoint', 'COMMITTED', 10),
                 ('after-commit', 'internal', 'COMMITTED', 10),
                 ('after-commit', 'endpoint', 'COMMITTED', 10)]
        for index, (stage, route, expected, spent) in enumerate(cases):
            with self.subTest(stage=stage, route=route):
                root = self.root/('physical-'+str(index))
                root.mkdir()
                now = self.now
                rt = Runtime(root/'receiver.db', capacity={'flops': 100}, clock=lambda: now)
                registry, request = fenced_fixture()
                endpoint = Endpoint(root/'endpoint.db', lambda: now)
                endpoint.publish_authority(registry)
                lab = LifecycleLab(rt, clock=lambda: now, registry=registry,
                    routes={'review': route}, endpoints={'endpoint': endpoint})
                bid = rt.budget_id
                (root/'bootstrap.json').write_text(json.dumps(dict(budget=bid, now=now,
                    route=route, request=request)))
                rt.close()
                endpoint.store.close()
                killed = subprocess.run([sys.executable, '-m', 'tests.semantic_contract_crash_worker',
                    '--root', str(root), '--stage', stage], capture_output=True, timeout=30)
                self.assertEqual(killed.returncode, 91, killed.stderr.decode(errors='replace'))
                rt = Runtime(root/'receiver.db', resume_budget_id=bid, clock=lambda: now)
                endpoint = Endpoint(root/'endpoint.db', lambda: now)
                try:
                    lab = LifecycleLab(rt, clock=lambda: now, routes={'review': route},
                                       endpoints={'endpoint': endpoint})
                    recovered = lab.recover(lab.key(request))
                    self.assertEqual(recovered['state'], expected)
                    self.assertEqual(rt.store.get('budget', bid)['spent']['flops'], spent)
                    audit = rt.budgets.audit(bid)
                    self.assertTrue(audit['balanced'])
                    self.assertEqual(audit['detail']['flops']['held'], 0)
                    self.assertEqual(endpoint.calls, 0, 'recovery must only query, never apply')
                    resources = (endpoint.store.find('endpoint-resource') if route == 'endpoint'
                                 else rt.store.find('semantic-contract-resource'))
                    self.assertEqual(sum(r['value'] for r in resources), int(expected == 'COMMITTED'))
                    self.assertEqual(lab.recover(recovered['key']), recovered)
                finally:
                    rt.close()
                    endpoint.store.close()

    def test_write_without_complete_resource_fence_refuses_before_reservation(self):
        self.request['dependencies'] = [d for d in self.request['dependencies'] if d['kind'] != 'resource']
        self.registry.permits['permit-1']['digest'] = prepermit_digest(self.request)
        self.request['payload_digest'] = request_digest(self.request)
        lab = self.lab()
        result = self.receive(lab)
        self.assertEqual(result['state'], 'REJECTED')
        self.assertIsNone(result['hold'])
        self.assert_budget(spent=0, held=0)

    def test_insufficient_budget_is_durable_refusal_with_no_partial_hold(self):
        lab = self.lab(prices={'review': 101})
        result = self.receive(lab)
        self.assertEqual(result['state'], 'REJECTED')
        self.assertIsNone(result['hold'])
        self.assert_budget(spent=0, held=0)

    def test_pending_key_is_not_reexecuted_and_tombstone_quota_never_evicts_it(self):
        lab = self.lab(hook=self.crash('after-charge'), max_requests=1)
        rec = self.receive(lab)
        with self.assertRaises(Crash):
            lab.commit(rec['key'])
        self.assertEqual(self.receive(lab)['state'], 'COMMITTING')
        with self.assertRaisesRegex(Rejected, 'reconciliation'):
            lab.commit(rec['key'])
        other = dict(self.request, request_id='another', idempotency_key='another')
        other['payload_digest'] = request_digest(other)
        with self.assertRaisesRegex(Rejected, 'capacity'):
            self.receive(lab, other)
        self.assertEqual(self.rt.store.count('semantic-contract-request'), 1)
        self.assert_budget(spent=10, held=0)

    def test_grant_revoked_after_charge_is_checked_again_before_internal_mutation(self):
        lab = self.lab()
        rec = self.receive(lab)
        def revoke(stage):
            if stage == 'after-charge':
                registry = lab.registry()
                registry.grants.clear()
                lab.publish_registry(registry)
        lab.hook = revoke
        final = lab.commit(rec['key'])
        self.assertEqual(final['state'], 'FAILED')
        self.assertEqual(self.rt.store.find('semantic-contract-resource'), [])
        self.assert_budget(spent=10, held=0)

    def test_revoke_then_restore_grant_does_not_revive_an_old_pending_write(self):
        lab = self.lab()
        rec = self.receive(lab)
        before = lab.registry()
        revoked = lab.registry()
        revoked.grants.clear()
        lab.publish_registry(revoked)
        restored = lab.registry()
        restored.grants = before.grants
        lab.publish_registry(restored)
        result = lab.commit(rec['key'])
        self.assertEqual(result['state'], 'CANCELLED')
        self.assertEqual(self.rt.store.find('semantic-contract-resource'), [])
        self.assert_budget(spent=0, held=0)


if __name__ == '__main__':
    unittest.main()
