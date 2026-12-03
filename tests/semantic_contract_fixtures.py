"""Trusted independent-author/oracle fixtures; not request-path permissions."""
from copy import deepcopy
from tests.semantic_contract_reference import hashed
from tests.semantic_contract_qualification import score_context


def issue_scores(registry, record, *, failures=(), actual_fields=None, expected_fields=None):
    """Oracle independently issues receipts; qualifier later references them.

    failures/actual_fields are controlled test world outcomes, never supplied
    by the tested agent. The manifest is authored and frozen before scoring.
    """
    expected = expected_fields if expected_fields is not None else dict(
        principal='user-1', scope=deepcopy(record['scope']),
        operation=registry.contracts[record['contract_id'], record['contract_version']]['operation'])
    manifest = {f'case-{i}': dict(category='routine' if i < 20 else 'boundary',
        critical=i >= 30, critical_fields=deepcopy(expected) if i >= 30 else {}) for i in range(40)}
    md = hashed('brainos.probe-manifest.v1', manifest)
    registry.manifests[md] = manifest
    registry.manifest_authors[md] = 'independent-probe-author'
    registry.manifest_attestations[md] = ('independent-probe-author', md)
    record['probe_set_digest'] = md
    oracle = record['oracle_id']
    registry.oracles.add(oracle)
    registry.oracle_profiles[oracle] = dict(issuer='oracle-owner', version=1,
        environment=record['environment'], scope=deepcopy(record['scope']))
    registry.versions['oracle-owner', 'oracle', oracle] = 1
    results = []
    for cid, case in manifest.items():
        attestation = 'oracle-attestation:' + hashed('score-identity', [score_context(record), cid,
            cid not in failures, (actual_fields or {}).get(cid, case['critical_fields'])])
        score = dict(record_version=1, oracle_id=oracle, issuer='oracle-owner', context=score_context(record),
            case_id=cid, passed=cid not in failures,
            critical_fields=deepcopy((actual_fields or {}).get(cid, case['critical_fields'])),
            issued_at_ms=record['issued_at_ms']-1, expires_at_ms=record['expires_at_ms'],
            dependencies=deepcopy(record['dependencies']), attestation_ref=attestation)
        digest = hashed('brainos.oracle-result.v1', score)
        registry.oracle_scores[digest] = score
        registry.oracle_attestations[attestation] = ('oracle-owner', oracle, digest)
        results.append(dict(case_id=cid, category=case['category'], critical=case['critical'],
                            passed=score['passed'], oracle_result_digest=digest))
    record['results'] = results
    return record
