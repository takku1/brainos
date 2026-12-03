"""Independent oracle receipts and ordered-chain qualification counterexamples."""
import unittest
from copy import deepcopy
import itertools

from tests.test_semantic_contracts import fixture, publish, resign_record
from tests.semantic_contract_reference import Rejected, hashed
from tests.semantic_contract_fixtures import issue_scores


def chain_fixture(length=2, *, loop=False):
    registry, request = fixture()
    root = deepcopy(registry.records['Qualification record', 'q1'])
    agents = ['cell-a']*(length+1) if loop else ['cell-a']+[f'cell-{i}' for i in range(1, length+1)]
    refs = []
    for i in range(length):
        source, target = agents[i], agents[i+1]
        for agent in (source, target):
            registry.versions['kernel', 'competence', agent] = 1
        ref = dict(issuer='codec-owner', kind='adapter', id=f'edge-{i}', version=1)
        registry.versions['codec-owner', 'adapter', ref['id']] = 1
        edge = deepcopy(root)
        edge.update(id=f'qualification-edge-{i}', agent=source,
                    attestation_ref=f'qualification-attestation-{i}', adapter_chain=[ref])
        src = dict(agent=source, space='space-'+source, competence_version=1)
        dst = dict(agent=target, space='space-'+target, competence_version=1)
        issue_scores(registry, edge, expected_fields=dict(source=src, target=dst, scope=request['scope']))
        publish(registry, 'Qualification record', edge)
        adapter = dict(reference=ref, source=src, target=dst, environment=request['environment'],
            scope=deepcopy(request['scope']), contract_digest=request['contract_digest'],
            qualification_id=edge['id'], expires_at_ms=edge['expires_at_ms'], attestation_ref=f'adapter-{i}')
        registry.adapters[tuple(ref[k] for k in ('issuer', 'kind', 'id', 'version'))] = adapter
        registry.adapter_attestations[adapter['attestation_ref']] = (ref['issuer'], hashed('brainos.adapter.v1', adapter))
        refs.append(ref)
    root['adapter_chain'] = refs
    issue_scores(registry, root)
    registry.records.pop(('Qualification record', 'q1'))
    publish(registry, 'Qualification record', root)
    route = hashed('brainos.receiver-route.v1', {k: request[k] for k in ('environment', 'scope', 'operation')})
    registry.receivers[route] = dict(agent=agents[-1], space='space-'+agents[-1], competence_version=1)
    return registry, request


def alter_score(registry, request, cid, change):
    record = registry.records['Qualification record', request['qualification_id']]
    result = next(r for r in record['results'] if r['case_id'] == cid)
    score = deepcopy(registry.oracle_scores[result['oracle_result_digest']])
    change(score)
    score['attestation_ref'] += ':changed'
    digest = hashed('brainos.oracle-result.v1', score)
    registry.oracle_scores[digest] = score
    registry.oracle_attestations[score['attestation_ref']] = (score['issuer'], score['oracle_id'], digest)
    result['oracle_result_digest'] = digest
    resign_record(registry, 'Qualification record', record['id'])


class QualificationTest(unittest.TestCase):
    def verify(self, registry, request):
        return registry.verify(request, authenticated_sender='cell-a')

    def test_known_oracle_name_and_public_digest_are_not_score_receipts(self):
        registry, request = fixture()
        registry.oracle_scores = {}
        with self.assertRaises(Rejected):
            registry.verify(request, authenticated_sender='cell-a')

    def test_signed_false_score_cannot_be_relabelled_pass_by_qualifier(self):
        registry, request = fixture()
        alter_score(registry, request, 'case-0', lambda score: score.update(passed=False))
        with self.assertRaisesRegex(Rejected, 'disagrees'):
            self.verify(registry, request)

    def test_critical_typed_fields_checked_even_when_oracle_says_pass(self):
        registry, request = fixture()
        alter_score(registry, request, 'case-30',
                    lambda score: score['critical_fields'].update(principal=123))
        with self.assertRaisesRegex(Rejected, 'round-trip'):
            self.verify(registry, request)

    def test_oracle_receipt_context_scope_signature_and_expiry(self):
        for field in ('signature', 'context', 'expired', 'profile-scope', 'oracle-version'):
            with self.subTest(field=field):
                registry, request = fixture()
                if field == 'signature':
                    registry.oracle_attestations.clear()
                elif field == 'context':
                    alter_score(registry, request, 'case-1',
                        lambda score: score['context'].update(environment='other-estate'))
                elif field == 'expired':
                    alter_score(registry, request, 'case-1',
                        lambda score: score.update(expires_at_ms=registry.now))
                elif field == 'profile-scope':
                    registry.oracle_profiles['external-oracle']['scope']['tenant'] = 'other'
                else:
                    registry.versions['oracle-owner', 'oracle', 'external-oracle'] = 2
                with self.assertRaises(Rejected):
                    self.verify(registry, request)

    def test_frozen_manifest_cannot_be_changed_or_authored_by_tested_agent(self):
        for case in ('change', 'self-author', 'no-attestation'):
            registry, request = fixture()
            md = registry.records['Qualification record', 'q1']['probe_set_digest']
            if case == 'change':
                registry.manifests[md]['case-30']['critical_fields']['principal'] = 'admin'
            elif case == 'self-author':
                registry.manifest_authors[md] = 'cell-a'
                registry.manifest_attestations[md] = ('cell-a', md)
            else:
                registry.manifest_attestations.clear()
            with self.subTest(case=case), self.assertRaises(Rejected):
                self.verify(registry, request)

    def test_authentic_screening_boundaries_and_critical_failure(self):
        for failures, admitted in (({'case-0','case-1'}, True),
                                   ({'case-0','case-1','case-2'}, False), ({'case-39'}, False)):
            registry, request = fixture()
            record = registry.records['Qualification record', 'q1']
            issue_scores(registry, record, failures=failures)
            resign_record(registry, 'Qualification record', 'q1')
            with self.subTest(failures=failures):
                if admitted:
                    self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
                else:
                    with self.assertRaises(Rejected):
                        self.verify(registry, request)

    def test_complete_directed_chain_has_edge_and_whole_chain_receipts(self):
        registry, request = chain_fixture()
        self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
        for missing in ('whole', 'edge'):
            registry, request = chain_fixture()
            record = registry.records['Qualification record', 'q1' if missing == 'whole' else 'qualification-edge-0']
            registry.oracle_scores.pop(record['results'][0]['oracle_result_digest'])
            with self.subTest(missing=missing), self.assertRaises(Rejected):
                self.verify(registry, request)

    def test_all_permutations_of_three_edges_require_correct_adjacency(self):
        for order in itertools.permutations(range(3)):
            registry, request = chain_fixture(3)
            record = registry.records['Qualification record', 'q1']
            original = deepcopy(record['adapter_chain'])
            record['adapter_chain'] = [original[i] for i in order]
            # Even genuine positive downstream scores cannot waive structural
            # direction/adjacency. Reissue against the actual ordered sequence.
            issue_scores(registry, record)
            resign_record(registry, 'Qualification record', 'q1')
            with self.subTest(order=order):
                if order == (0,1,2):
                    self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
                else:
                    with self.assertRaises(Rejected):
                        self.verify(registry, request)

    def test_stale_edge_competence_wrong_route_and_tampered_direction_invalidate(self):
        for case in ('edge-version','competence','receiver','direction'):
            registry, request = chain_fixture()
            if case == 'edge-version':
                registry.versions['codec-owner', 'adapter', 'edge-0'] = 2
            elif case == 'competence':
                registry.versions['kernel', 'competence', 'cell-1'] = 2
            elif case == 'receiver':
                receiver = next(iter(registry.receivers.values()))
                receiver['space'] = 'unexpected-space'
            else:
                adapter = registry.adapters['codec-owner', 'adapter', 'edge-1', 1]
                adapter['source']['space'] = 'incompatible-space'
                registry.adapter_attestations[adapter['attestation_ref']] = (
                    'codec-owner', hashed('brainos.adapter.v1', adapter))
            with self.subTest(case=case), self.assertRaises(Rejected):
                self.verify(registry, request)

    def test_repeated_adapter_identity_allowed_only_for_exact_qualified_sequence(self):
        registry, request = chain_fixture(1, loop=True)
        record = registry.records['Qualification record', 'q1']
        record['adapter_chain'] *= 8
        issue_scores(registry, record)
        resign_record(registry, 'Qualification record', 'q1')
        self.assertEqual(self.verify(registry, request)['status'], 'verified-for-prototype')
        record = registry.records['Qualification record', 'q1']
        record['adapter_chain'].append(deepcopy(record['adapter_chain'][0]))
        issue_scores(registry, record)
        with self.assertRaises(Rejected):
            resign_record(registry, 'Qualification record', 'q1')

    def test_adding_an_invocation_requires_new_whole_chain_scores(self):
        registry, request = chain_fixture(1, loop=True)
        record = registry.records['Qualification record', 'q1']
        record['adapter_chain'] *= 2
        resign_record(registry, 'Qualification record', 'q1')
        with self.assertRaisesRegex(Rejected, 'context'):
            self.verify(registry, request)


if __name__ == '__main__':
    unittest.main()
