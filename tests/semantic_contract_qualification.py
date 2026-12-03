"""Independent score receipts and complete-chain checks for the test protocol.

These are fixture-registry adapters, not a production oracle/codec service.
"""
from copy import deepcopy

from tests.semantic_contract_reference import Rejected, bounded, canonical, hashed


def score_context(record):
    return {k: deepcopy(record[k]) for k in ('agent', 'contract_id', 'contract_version',
        'contract_digest', 'environment', 'scope', 'competence_version', 'probe_set_digest')} | {
        'chain_digest': hashed('brainos.chain.v1', record['adapter_chain'])}


def verify_scores(registry, record):
    oracle = record['oracle_id']
    if oracle == record['agent'] or oracle not in registry.oracles:
        raise Rejected('independent trusted oracle required')
    profile = registry.oracle_profiles.get(oracle)
    if (not isinstance(profile, dict) or profile.get('environment') != record['environment']
            or profile.get('scope') != record['scope']
            or registry.versions.get((profile.get('issuer'), 'oracle', oracle)) != profile.get('version')):
        raise Rejected('oracle issuer/scope/version not authorized')
    md = record['probe_set_digest']
    manifest = registry.manifests.get(md)
    author = registry.manifest_authors.get(md)
    if (not isinstance(manifest, dict) or not manifest or not isinstance(author, str) or not author
            or author == record['agent'] or registry.manifest_attestations.get(md) != (author, md)
            or hashed('brainos.probe-manifest.v1', manifest) != md):
        raise Rejected('independent frozen manifest not verified')
    results = record['results']
    if len({r['case_id'] for r in results}) != len(results) or set(manifest) != {r['case_id'] for r in results}:
        raise Rejected('probe manifest coverage or case identity differs')
    routine = boundary = critical = passed = 0
    for result in results:
        case = manifest[result['case_id']]
        if any(result[k] != case[k] for k in ('category', 'critical')):
            raise Rejected('probe manifest designation differs')
        digest = result['oracle_result_digest']
        score = registry.oracle_scores.get(digest)
        if not isinstance(score, dict):
            raise Rejected('independent oracle score receipt missing')
        bounded(score)
        expected_keys = {'record_version', 'oracle_id', 'issuer', 'context', 'case_id',
                         'passed', 'critical_fields', 'issued_at_ms', 'expires_at_ms',
                         'dependencies', 'attestation_ref'}
        if (set(score) != expected_keys or type(score['record_version']) is not int
                or score['record_version'] != 1 or type(score['passed']) is not bool
                or not isinstance(score['critical_fields'], dict)
                or type(score['issued_at_ms']) is not int or type(score['expires_at_ms']) is not int
                or not 0 <= score['issued_at_ms'] <= record['issued_at_ms'] < score['expires_at_ms']
                or not registry.now < score['expires_at_ms']
                or record['expires_at_ms'] > score['expires_at_ms']):
            raise Rejected('oracle receipt type/time/lifetime invalid')
        if (score['oracle_id'] != oracle or score['issuer'] != profile['issuer']
                or score['case_id'] != result['case_id']
                or canonical(score['context']) != canonical(score_context(record))
                or hashed('brainos.oracle-result.v1', score) != digest
                or registry.oracle_attestations.get(score['attestation_ref']) != (profile['issuer'], oracle, digest)):
            raise Rejected('oracle receipt context/attestation mismatch')
        registry.current_dependencies(score['dependencies'])
        if score['passed'] != result['passed']:
            raise Rejected('qualifier pass/fail disagrees with independent oracle')
        if case['category'] == 'routine':
            routine += 1
            if case['critical']:
                raise Rejected('routine case cannot be critical')
        elif case['category'] == 'boundary':
            boundary += 1
        else:
            raise Rejected('unknown probe category')
        if case['critical']:
            critical += 1
            if not result['passed']:
                raise Rejected('critical case failed')
            fields = case.get('critical_fields')
            if not isinstance(fields, dict) or not fields or canonical(fields) != canonical(score['critical_fields']):
                raise Rejected('critical typed fields did not round-trip exactly')
        passed += int(result['passed'])
    if routine < 20 or boundary < 20 or critical < 10 or 100 * passed < 95 * len(results):
        raise Rejected('qualification screening threshold')


def _certificate(registry, request, contract, *, qualification_id, agent):
    record = registry._record('Qualification record', qualification_id, request, contract)
    if (record['agent'] != agent or any(record[k] != request[k]
            for k in ('contract_id', 'contract_version', 'contract_digest'))
            or registry.versions.get(('kernel', 'competence', agent)) != record['competence_version']
            or record['expires_at_ms'] - record['issued_at_ms'] > 86400000):
        raise Rejected('qualification binding or lifetime mismatch')
    verify_scores(registry, record)
    return record


def _endpoint(registry, value):
    if (not isinstance(value, dict) or set(value) != {'agent', 'space', 'competence_version'}
            or not isinstance(value['agent'], str) or not value['agent']
            or not isinstance(value['space'], str) or not value['space']
            or type(value['competence_version']) is not int
            or registry.versions.get(('kernel', 'competence', value['agent'])) != value['competence_version']):
        raise Rejected('adapter endpoint competence/direction invalid')


def verify_chain(registry, request, contract, record):
    refs = record['adapter_chain']
    if not 1 <= len(refs) <= 8:
        raise Rejected('adapter invocation count must be between one and eight')
    previous, start = None, None
    for ref in refs:
        registry.current_dependencies([ref])  # Repetitions in a chain are allowed.
        key = (ref['issuer'], ref['kind'], ref['id'], ref['version'])
        adapter = registry.adapters.get(key)
        if not isinstance(adapter, dict) or ref['kind'] != 'adapter':
            raise Rejected('unknown adapter owner/version')
        bounded(adapter)
        if (set(adapter) != {'reference', 'source', 'target', 'environment', 'scope',
                'contract_digest', 'qualification_id', 'expires_at_ms', 'attestation_ref'}
                or adapter['reference'] != ref or type(adapter['expires_at_ms']) is not int
                or adapter['expires_at_ms'] <= registry.now
                or record['expires_at_ms'] > adapter['expires_at_ms']
                or any(adapter[k] != request[k] for k in ('environment', 'scope', 'contract_digest'))
                or registry.adapter_attestations.get(adapter['attestation_ref']) !=
                   (ref['issuer'], hashed('brainos.adapter.v1', adapter))):
            raise Rejected('adapter integrity/scope/lifetime mismatch')
        _endpoint(registry, adapter['source'])
        _endpoint(registry, adapter['target'])
        if previous is not None and canonical(previous) != canonical(adapter['source']):
            raise Rejected('adapter chain adjacency/direction mismatch')
        if start is None:
            start = adapter['source']
        previous = adapter['target']
        edge = _certificate(registry, request, contract,
            qualification_id=adapter['qualification_id'], agent=adapter['source']['agent'])
        if edge['adapter_chain'] != [ref]:
            raise Rejected('edge qualification does not bind the exact directed adapter')
    if start['agent'] != record['agent'] or start['competence_version'] != record['competence_version']:
        raise Rejected('chain source does not match qualified agent')
    route = hashed('brainos.receiver-route.v1', {k: request[k] for k in ('environment', 'scope', 'operation')})
    receiver = registry.receivers.get(route)
    if receiver is None or canonical(receiver) != canonical(previous):
        raise Rejected('chain target does not match trusted receiver route')
    # _certificate already checked independent scores for THIS complete ordered
    # sequence. Edge certificates alone never reach this point as a full proof.


def verify_qualification(registry, request, contract):
    record = _certificate(registry, request, contract,
                          qualification_id=request.get('qualification_id'), agent=request['sender'])
    if record['adapter_chain']:
        verify_chain(registry, request, contract, record)
    return record
