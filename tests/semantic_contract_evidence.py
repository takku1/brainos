"""Contract-specific sufficiency predicates for the standalone laboratory.

Predicates are trusted registered code. Evidence payloads and flexible claims
never select executable callbacks or declare their own conclusions supported.
"""
from copy import deepcopy
from tests.semantic_contract_reference import Rejected, bounded, canonical, hashed


def permissions_review(request, records, contents, criterion):
    observations=[]
    for record, content in zip(records,contents):
        if record['source_ref'] not in criterion['allowed_sources']:
            continue
        if (not isinstance(content,dict) or content.get('principal')!=request['principal']
                or not isinstance(content.get('permissions'),list)
                or len(content['permissions'])>512
                or any(not isinstance(p,str) or not p for p in content['permissions'])):
            continue
        observations.append(set(content['permissions']))
    if not observations:
        raise Rejected('valid evidence is insufficient: a permission snapshot for this subject is required')
    if any(values!=observations[0] for values in observations):
        raise Rejected('permission observations disagree; investigate before acting')
    excessive=sorted(observations[0]-set(criterion['allowed_permissions']))
    if request['contract_args']['review_kind']=='change' and not excessive:
        raise Rejected('requested change is not supported by excessive permissions')
    return dict(claim_type='inference', principal=request['principal'],
                excessive_permissions=excessive, basis=[r['content_digest'] for r in records])


PREDICATES={'permission-review.v1':permissions_review}


def content(registry, record):
    payload=registry.evidence_contents.get(record['content_digest'])
    if payload is None:
        raise Rejected('authenticated evidence content cannot be retrieved')
    bounded(payload)
    if len(canonical(payload))>65536 or hashed('brainos.evidence-content.v1',payload)!=record['content_digest']:
        raise Rejected('evidence content integrity/size mismatch')
    return deepcopy(payload)


def assess(registry, request, contract, evidence_ids):
    criterion=registry.evidence_criteria.get(request['contract_digest'])
    if not isinstance(criterion,dict) or set(criterion)!={
            'issuer','reference','predicate','allowed_permissions','allowed_sources','attestation_ref'}:
        raise Rejected('trusted contract-specific sufficiency criterion required')
    if (criterion['issuer']!=criterion['reference']['issuer']
            or registry.evidence_policy_attestations.get(criterion['attestation_ref'])!=
               (criterion['issuer'],hashed('brainos.evidence-policy.v1',criterion))
            or criterion['predicate'] not in PREDICATES
            or not isinstance(criterion['allowed_permissions'],list)
            or any(not isinstance(p,str) or not p for p in criterion['allowed_permissions'])
            or not isinstance(criterion['allowed_sources'],list) or not criterion['allowed_sources']):
        raise Rejected('evidence criterion authority/integrity mismatch')
    registry.current_dependencies([criterion['reference']])
    records=[registry._record('Evidence record',eid,request,contract) for eid in evidence_ids]
    result=PREDICATES[criterion['predicate']](request,records,[content(registry,r) for r in records],criterion)
    return dict(predicate=criterion['predicate'], policy=deepcopy(criterion['reference']), claim=result)
