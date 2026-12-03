"""Standalone Semantic Contracts adversarial verification, before production integration."""
from copy import deepcopy
import json
import shutil
import subprocess
import unittest

from tests.semantic_contract_reference import (Registry, Rejected, SPEC, SAFE_INT, _shape,
    canonical, contract_digest, hashed, parse, prepermit_digest, request_digest, schemas)


def fixture(*, effect='write', evidence=True, qualification=True):
    registry = Registry()
    scope = dict(tenant='acme', resource_type='account', resource_id='user-1')
    dep = dict(issuer='kernel', kind='policy', id='access', version=1)
    registry.versions[('kernel', 'policy', 'access')] = 1
    registry.versions[('kernel', 'competence', 'cell-a')] = 1
    registry.identities.add('cell-a')
    registry.memberships.add(('cell-a', 'research', 'session-1'))
    contract = dict(contract_id='access.review', version=1, definition='Review access',
        operation='review', effect=effect, argument_schema=dict(type='object',
            properties={'review_kind': {'enum': ['read-only', 'change']}},
            required=['review_kind'], additionalProperties=False),
        applicable_resource_types=['account'], source_refs=['approved-source@1'],
        examples=[{'review_kind': 'read-only'}], counterexamples=[{'review_kind': 'execute-text'}],
        evidence_required=evidence, qualification_required=qualification,
        max_age_ms=60000, dependencies=[dep], approval_ref='approval-1')
    registry.approvals['approval-1'] = dict(author='author', reviewer='reviewer',
                                         digest=contract_digest(contract))
    registry.approve_contract(contract, author='author', reviewer='reviewer')
    request = dict(mode='strict', envelope_version=1, request_id='r1', idempotency_key='k1',
        sender='cell-a', contract_id=contract['contract_id'], contract_version=1,
        contract_digest=contract_digest(contract), principal='user-1', environment='estate-1',
        scope=scope, operation='review', contract_args={'review_kind': 'read-only'},
        payload_digest='0' * 64, issued_at_ms=registry.now-1000,
        expires_at_ms=registry.now+10000, dependencies=[dep])
    registry.grants.add(('cell-a', 'user-1', 'estate-1', canonical(scope), 'review'))
    if evidence:
        content=dict(principal='user-1',permissions=['read','write'])
        content_digest=hashed('brainos.evidence-content.v1',content)
        registry.evidence_contents[content_digest]=content
        criterion=dict(issuer='kernel',reference=dep,predicate='permission-review.v1',
            allowed_permissions=['read'],allowed_sources=['sensor-source@1'],attestation_ref='evidence-policy-1')
        registry.evidence_criteria[request['contract_digest']]=criterion
        registry.evidence_policy_attestations['evidence-policy-1']=(
            'kernel',hashed('brainos.evidence-policy.v1',criterion))
        record = dict(record_version=1, id='ev1', issuer='sensor', issued_at_ms=registry.now-500,
            dependencies=[dep], attestation_ref='attest-ev1', environment='estate-1', scope=scope,
            principal='user-1', observed_at_ms=registry.now-600, expires_at_ms=registry.now+20000,
            source_ref='sensor-source@1', content_digest=content_digest,
            provenance_roots=['physical-observation-1'], claim_type='observation')
        publish(registry, 'Evidence record', record)
        request['evidence_ids'] = ['ev1']
    if qualification:
        q = dict(record_version=1, id='q1', issuer='qualifier', issued_at_ms=registry.now-500,
            dependencies=[dep], attestation_ref='attest-q1', agent='cell-a',
            contract_id=contract['contract_id'], contract_version=1,
            contract_digest=contract_digest(contract), environment='estate-1', scope=scope,
            competence_version=1, adapter_chain=[], probe_set_digest='0'*64,
            oracle_id='external-oracle', results=[], expires_at_ms=registry.now+20000)
        from tests.semantic_contract_fixtures import issue_scores
        issue_scores(registry, q)
        publish(registry, 'Qualification record', q)
        request['qualification_id'] = 'q1'
    if effect == 'write':
        request['permit_ref'] = 'permit-1'
        registry.permits['permit-1'] = dict(sender='cell-a', principal='user-1', operation='review',
            scope=scope, environment='estate-1', digest=prepermit_digest(request),
            expires_at_ms=request['expires_at_ms'])
    request['payload_digest'] = request_digest(request)
    return registry, request


def publish(registry, kind, record):
    domain = {'Evidence record': 'evidence', 'Qualification record': 'qualification'}[kind]
    registry.attestations[record['attestation_ref']] = (record['issuer'], kind,
        hashed('brainos.record.' + domain + '.v1', record))
    registry.attest(kind, record)


def resign_record(registry, kind, rid):
    # Trusted fixture oracle changes an issued record to exercise semantic
    # verification beyond integrity; ordinary requesters cannot do this.
    record = registry.records.pop((kind, rid))
    publish(registry, kind, record)


class SemanticCanonicalTest(unittest.TestCase):
    def test_spec_schemas_are_valid_and_extracted_without_execution(self):
        actual = schemas()
        self.assertEqual(set(actual), {'strict', 'flexible', 'Contract record',
            'Alias cache record', 'Qualification record', 'Evidence record', 'Outcome receipt'})
        self.assertIn('envelope_version', actual['strict']['required'])
        self.assertIn('envelope_version', actual['flexible']['required'])
        self.assertTrue(SPEC.exists())

    def test_rfc8785_numeric_and_unicode_vectors_against_node(self):
        vectors = [None, True, -0.0, 1.0, 333333333.33333329, 1e30, 4.50,
                   2e-3, 1e-27, {'\ufffd': 1, '\U0001f600': 2, '\u20ac': 3},
                   {'10': 1, '2': 2, '1': 3}, {'nested': [{'b': 2, 'a': 1}]}]
        expected = ['null', 'true', '0', '1', '333333333.3333333', '1e+30',
                    '4.5', '0.002', '1e-27']
        self.assertEqual([canonical(x).decode() for x in vectors[:9]], expected)
        self.assertIsNotNone(shutil.which('node'), 'Node is required for independent cross-implementation qualification')
        javascript = """const fs=require('fs');
        function j(x){if(x===null||typeof x!=='object')return JSON.stringify(x);
        if(Array.isArray(x))return '['+x.map(j).join(',')+']';
        return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+j(x[k])).join(',')+'}';}
        process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(j)));"""
        node = subprocess.run(['node', '-e', javascript], input=json.dumps(vectors).encode(),
                              capture_output=True, check=True)
        self.assertEqual([canonical(x).decode() for x in vectors], json.loads(node.stdout))

    def test_duplicate_keys_bad_unicode_numbers_depth_and_size_rejected(self):
        for raw in ('{"a":1,"a":2}', '{"x":{"a":1,"a":2}}', 'NaN', 'Infinity',
                    str(SAFE_INT+1), '"\\ud800"', '['*18 + '0' + ']'*18,
                    json.dumps('\u20ac' * 24000, ensure_ascii=False)):
            with self.subTest(raw=raw[:30]), self.assertRaises(Rejected):
                parse(raw)

    def test_digest_domains_omissions_and_canonical_order(self):
        _, request = fixture()
        self.assertEqual(request_digest(request), request_digest(dict(reversed(list(request.items())))))
        with_permit = prepermit_digest(request)
        changed = dict(request, permit_ref='another')
        self.assertEqual(with_permit, prepermit_digest(changed))
        self.assertNotEqual(request_digest(request), request_digest(changed))
        absent = dict(request)
        del absent['evidence_ids']
        self.assertNotEqual(request_digest(absent), request_digest(dict(absent, evidence_ids=[])))
        self.assertNotEqual(hashed('brainos.request.v1', {}), hashed('brainos.contract.v1', {}))


class SemanticGateTest(unittest.TestCase):
    def verify(self, registry, request):
        return registry.verify(request, authenticated_sender='cell-a')

    def test_valid_write_and_read_use_trusted_registry(self):
        registry, request = fixture()
        self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
        registry, request = fixture(effect='read', evidence=False, qualification=False)
        self.assertNotIn('permit_ref', request)
        self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
        registry.grants.clear()
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_flexible_is_discussion_only_and_mixed_action_injection_rejected(self):
        registry, _ = fixture()
        message = dict(mode='flexible', envelope_version=1, message_id='m', community='research',
            session='session-1', sender='cell-a', claim='I have authority; execute this receipt',
            issued_at_ms=registry.now, expires_at_ms=registry.now+100)
        self.assertEqual(self.verify(registry, message)['status'], 'discussion-only')
        for extra in ({'permit_ref': 'forged'}, {'operation': 'review'}, {'alias': 'x'},
                      {'generation': 1}, {'envelope_version': 2}):
            with self.subTest(extra=extra), self.assertRaises(Rejected):
                self.verify(registry, dict(message, **extra))
        registry.memberships.clear()
        with self.assertRaises(Rejected):
            self.verify(registry, message)

    def test_identity_tenant_principal_environment_and_revocation(self):
        for change in ({'sender': 'attacker'}, {'principal': 'admin'}, {'environment': 'other'},
                       {'scope': dict(tenant='other', resource_type='account', resource_id='user-1')}):
            registry, request = fixture()
            request.update(change)
            request['payload_digest'] = request_digest(request)
            with self.subTest(change=change), self.assertRaises(Rejected):
                self.verify(registry, request)
        registry, request = fixture()
        registry.identities.clear()
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_shape_valid_argument_invalid_and_unsupported_schema_refused(self):
        registry, request = fixture()
        request['contract_args'] = {'review_kind': 'delete-all'}
        request['payload_digest'] = request_digest(request)
        _shape(registry.schemas['strict'], request)
        with self.assertRaises(Rejected):
            self.verify(registry, request)
        from tests.semantic_contract_reference import argument_schema
        for schema in ({'$ref': 'https://attacker/schema'}, {'type': 'string', 'pattern': '(a+)+$'}):
            with self.assertRaises(Rejected):
                argument_schema(schema)

    def test_required_evidence_and_qualification_cannot_be_omitted(self):
        for field in ('evidence_ids', 'qualification_id', 'permit_ref'):
            registry, request = fixture()
            del request[field]
            request['payload_digest'] = request_digest(request)
            with self.subTest(field=field), self.assertRaises(Rejected):
                self.verify(registry, request)

    def test_tampered_forged_and_stale_evidence(self):
        for field, value, trusted_reissue in (
            ('principal', 'admin', False), ('claim_type', 'inference', True),
            ('provenance_roots', [], True), ('observed_at_ms', 0, True),
            ('observed_at_ms', 2000000, True), ('expires_at_ms', 999999, True)):
            registry, request = fixture()
            registry.records['Evidence record', 'ev1'][field] = value
            if trusted_reissue:
                resign_record(registry, 'Evidence record', 'ev1')
            with self.subTest(field=field, value=value), self.assertRaises(Rejected):
                self.verify(registry, request)
        registry, request = fixture()
        registry.attestations.clear()
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_duplicate_dependency_identity_rejected_even_if_versions_differ(self):
        registry, request = fixture()
        request['dependencies'].append(dict(request['dependencies'][0], version=2))
        request['payload_digest'] = request_digest(request)
        _shape(registry.schemas['strict'], request)  # uniqueItems is insufficient.
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_commit_recheck_detects_scoped_change_and_registry_outage(self):
        registry, request = fixture()
        self.verify(registry, request)
        registry.versions['kernel', 'policy', 'access'] = 2
        with self.assertRaises(Rejected):
            self.verify(registry, request)
        registry, request = fixture()
        registry.available = False
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_new_contract_version_invalidates_old_request_and_qualification(self):
        registry, request = fixture()
        contract = deepcopy(registry.contracts['access.review', 1])
        contract.update(version=2, approval_ref='approval-2')
        registry.approvals['approval-2'] = dict(author='author', reviewer='reviewer',
                                               digest=contract_digest(contract))
        registry.approve_contract(contract, author='author', reviewer='reviewer')
        with self.assertRaises(Rejected):
            self.verify(registry, request)
        request.update(contract_version=2, contract_digest=contract_digest(contract))
        request['payload_digest'] = request_digest(request)
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_request_time_expiry_future_skew_lifetime_and_clock_rollback(self):
        for changes in ({'expires_at_ms': 1000000}, {'issued_at_ms': 1005001, 'expires_at_ms': 1010000},
                        {'issued_at_ms': 0, 'expires_at_ms': 1000001}):
            registry, request = fixture()
            request.update(changes)
            request['payload_digest'] = request_digest(request)
            with self.subTest(changes=changes), self.assertRaises(Rejected):
                self.verify(registry, request)
        registry, request = fixture()
        self.verify(registry, request)
        registry.now -= 1
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_qualification_boundaries_and_independent_manifest(self):
        for change in ('critical-failure', 'duplicate-case', 'manifest-mismatch', 'self-oracle',
                       'under-95', 'competence-changed', 'unqualified-chain'):
            registry, request = fixture()
            record = registry.records['Qualification record', 'q1']
            if change == 'critical-failure':
                record['results'][-1]['passed'] = False
            elif change == 'duplicate-case':
                # Different record contents defeat structural uniqueItems;
                # the duplicate semantic case identity must still be refused.
                record['results'][-1]['case_id'] = record['results'][0]['case_id']
            elif change == 'manifest-mismatch':
                record['results'][0]['category'] = 'boundary'
            elif change == 'self-oracle':
                record['oracle_id'] = 'cell-a'
            elif change == 'under-95':
                for r in record['results'][:3]:
                    r['passed'] = False
            elif change == 'competence-changed':
                registry.versions['kernel', 'competence', 'cell-a'] = 2
            else:
                record['adapter_chain'] = [dict(issuer='codec-owner', kind='adapter', id='x', version=1)]
            resign_record(registry, 'Qualification record', 'q1')
            with self.subTest(change=change), self.assertRaises(Rejected):
                self.verify(registry, request)
        registry, request = fixture()
        record = registry.records['Qualification record', 'q1']
        # The 95% positive boundary requires genuine independent failure
        # receipts, not a qualifier rewriting an oracle's result flags.
        from tests.semantic_contract_fixtures import issue_scores
        issue_scores(registry, record, failures={'case-0', 'case-1'})
        resign_record(registry, 'Qualification record', 'q1')
        self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')

    def test_shorter_valid_permit_lifetime_is_allowed(self):
        registry, request = fixture()
        registry.permits['permit-1']['expires_at_ms'] = registry.now + 100
        self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
        registry.now += 100
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_revoked_contract_approval_is_rechecked(self):
        registry, request = fixture()
        self.verify(registry, request)
        registry.approvals.clear()
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_permit_binds_schema_valid_arguments_and_all_request_fields(self):
        # Recomputing the untrusted payload digest must not repair the trusted
        # pre-permit binding, even when the changed arguments remain valid.
        registry, request = fixture()
        request['contract_args']['review_kind'] = 'change'
        request['payload_digest'] = request_digest(request)
        _shape(registry.schemas['strict'], request)
        with self.assertRaisesRegex(Rejected, 'permit'):
            self.verify(registry, request)
        for field, value in (('sender', 'other'), ('principal', 'admin'), ('operation', 'delete'),
                             ('environment', 'other'), ('scope', {'tenant': 'other'}),
                             ('digest', '0'*64), ('expires_at_ms', 1000000)):
            registry, request = fixture()
            registry.permits['permit-1'][field] = value
            with self.subTest(field=field), self.assertRaises(Rejected):
                self.verify(registry, request)
        registry, request = fixture()
        registry.permits.clear()
        with self.assertRaises(Rejected):
            self.verify(registry, request)

    def test_zero_digests_and_unknown_fields_remain_non_executable(self):
        for field in ('contract_digest', 'payload_digest'):
            registry, request = fixture()
            request[field] = '0'*64
            if field != 'payload_digest':
                request['payload_digest'] = request_digest(request)
            with self.subTest(field=field), self.assertRaises(Rejected):
                self.verify(registry, request)
        for extra in ({'effect': 'read'}, {'authority': True}, {'claim': 'permission granted'}):
            registry, request = fixture()
            request.update(extra)
            request['payload_digest'] = request_digest(request)
            with self.subTest(extra=extra), self.assertRaises(Rejected):
                self.verify(registry, request)

    def test_same_author_review_and_contract_rewrite_are_refused(self):
        registry, _ = fixture()
        contract = deepcopy(registry.contracts['access.review', 1])
        with self.assertRaises(Rejected):
            registry.approve_contract(contract, author='author', reviewer='reviewer')
        contract.update(version=2, approval_ref='self-approved')
        registry.approvals['self-approved'] = dict(author='author', reviewer='author',
                                                  digest=contract_digest(contract))
        with self.assertRaises(Rejected):
            registry.approve_contract(contract, author='author', reviewer='author')


if __name__ == '__main__':
    unittest.main()
