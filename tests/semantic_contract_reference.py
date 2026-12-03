"""Standalone Semantic Contracts verification prototype. NOT a production dispatch path.

Extracts candidate schemas without executing the supplied HTML. Trusted facts
are test-fixture registry entries, not caller booleans or flexible claims.
Lifecycle/recovery/alias integration remains separately gated.
"""
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
import json
import math
from functools import lru_cache
from pathlib import Path

import rfc8785
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / 'docs' / 'specs' / 'BrainOS_Semantic_Contracts_Rev9.html'
SAFE_INT = 9007199254740991


class Rejected(ValueError):
    pass


def bounded(value):
    count = 0
    def walk(x, depth):
        nonlocal count
        count += 1
        if count > 4096 or depth > 16:
            raise Rejected('validation work limit')
        if x is None or type(x) is bool:
            return
        if type(x) is int:
            if abs(x) > SAFE_INT:
                raise Rejected('integer outside interoperable range')
        elif type(x) is float:
            if not math.isfinite(x):
                raise Rejected('nonfinite number')
        elif isinstance(x, str):
            try:
                x.encode('utf-8', errors='strict')
            except UnicodeError as exc:
                raise Rejected('invalid Unicode') from exc
        elif isinstance(x, dict):
            for k, v in x.items():
                if not isinstance(k, str):
                    raise Rejected('JSON object key must be a string')
                walk(k, depth + 1)
                walk(v, depth + 1)
        elif isinstance(x, list):
            for item in x:
                walk(item, depth + 1)
        else:
            raise Rejected('non-JSON value')
    walk(value, 0)
    return value


def parse(raw):
    if not isinstance(raw, (str, bytes)):
        raise Rejected('JSON text required')
    try:
        size = len(raw.encode('utf-8')) if isinstance(raw, str) else len(raw)
    except UnicodeError as exc:
        raise Rejected('invalid Unicode') from exc
    if size > 65536:
        raise Rejected('envelope byte limit')
    def pairs(items):
        row = {}
        for key, value in items:
            if key in row:
                raise Rejected('duplicate JSON key')
            row[key] = value
        return row
    try:
        return bounded(json.loads(raw, object_pairs_hook=pairs,
            parse_constant=lambda x: (_ for _ in ()).throw(Rejected('nonfinite JSON token'))))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Rejected(str(exc)) from exc


def canonical(value):
    try:
        return rfc8785.dumps(bounded(value))
    except (ValueError, UnicodeError) as exc:
        raise Rejected(str(exc)) from exc


def hashed(domain, value):
    return sha256((domain + '\n').encode('utf-8') + canonical(value)).hexdigest()


def contract_digest(contract):
    return hashed('brainos.contract.v1', contract)


def prepermit_digest(envelope):
    return hashed('brainos.prepermit.v1',
                  {k: v for k, v in envelope.items() if k not in ('payload_digest', 'permit_ref')})


def request_digest(envelope):
    return hashed('brainos.request.v1', {k: v for k, v in envelope.items() if k != 'payload_digest'})


class _Extract(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active, self.parts, self.heading = None, [], ''
        self.records, self.scripts = {}, []

    def handle_starttag(self, tag, attrs):
        if tag in ('h3', 'pre', 'script'):
            self.active, self.parts = tag, []

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != self.active:
            return
        text = ''.join(self.parts)
        if tag == 'h3':
            self.heading = text
        elif tag == 'pre' and text.lstrip().startswith('{'):
            row = parse(text)
            if '$schema' in row:
                self.records[self.heading] = row
        elif tag == 'script':
            self.scripts.append(text)
        self.active = None


@lru_cache(maxsize=8)
def _schema_source(path, modified_ns, size):
    parser = _Extract()
    parser.feed(Path(path).read_text(encoding='utf-8-sig'))
    script = '\n'.join(parser.scripts)
    for name, label in (('contractSchema', 'strict'), ('flexibleSchema', 'flexible')):
        marker = 'const ' + name + ' = '
        # Decode only a JSON object literal; NEVER eval or execute scripts.
        value, _ = json.JSONDecoder().raw_decode(script.split(marker, 1)[1])
        parser.records[label] = bounded(value)
    for schema in parser.records.values():
        Draft202012Validator.check_schema(schema)
    # Immutable serialized cache value; callers cannot poison another registry's
    # schemas by mutating an object returned from schemas().
    return json.dumps(parser.records,sort_keys=True,ensure_ascii=False)


def schemas(path=SPEC):
    path=Path(path).resolve()
    stat=path.stat()
    return json.loads(_schema_source(str(path),stat.st_mtime_ns,stat.st_size))


def dependencies(rows):
    keys = [(r['issuer'], r['kind'], r['id']) for r in rows]
    if len(set(keys)) != len(keys):
        raise Rejected('duplicate scoped dependency identity')
    return keys


@lru_cache(maxsize=64)
def _validator(serialized):
    schema=json.loads(serialized)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _shape(schema, value):
    bounded(value)
    error = next(_validator(canonical(schema)).iter_errors(value), None)
    if error is not None:
        raise Rejected(error.message)


def argument_schema(schema):
    """Bounded prototype vocabulary; unsupported keywords refuse, never ignore.

    Arbitrary regex and references require a sandboxed bounded validator before
    production use. The contract record's own trusted schema may use patterns.
    """
    bounded(schema)
    allowed = {'$schema', 'type', 'properties', 'required', 'additionalProperties',
               'enum', 'const', 'minimum', 'maximum', 'minLength', 'maxLength',
               'minItems', 'maxItems', 'items', 'uniqueItems', 'description', 'title'}
    def walk(row):
        if type(row) is bool:
            return
        if not isinstance(row, dict) or set(row) - allowed:
            raise Rejected('unsupported or unbounded argument-schema vocabulary')
        for child in row.get('properties', {}).values():
            walk(child)
        if 'items' in row:
            walk(row['items'])
        if isinstance(row.get('additionalProperties'), dict):
            walk(row['additionalProperties'])
    walk(schema)
    Draft202012Validator.check_schema(schema)


class Registry:
    """Trusted test setup, not an authority source supplied inside a request.

    Tests install approvals, identities, manifests and attestations directly.
    A production adapter must authenticate/authorize registry writes itself.
    """
    def __init__(self):
        self.schemas = schemas()
        self.contracts, self.current, self.versions = {}, {}, {}
        self.approvals, self.records, self.attestations = {}, {}, {}
        self.identities, self.grants, self.memberships = set(), set(), set()
        self.permits, self.manifests, self.oracles, self.chains = {}, {}, set(), set()
        self.oracle_scores, self.oracle_attestations, self.oracle_profiles = {}, {}, {}
        self.manifest_authors, self.manifest_attestations = {}, {}
        self.adapters, self.adapter_attestations, self.receivers = {}, {}, {}
        self.evidence_contents, self.evidence_criteria, self.evidence_policy_attestations = {}, {}, {}
        self.now, self.last_time, self.available = 1000000, 0, True

    def time(self):
        if not self.available or type(self.now) is not int or self.now < self.last_time:
            raise Rejected('trusted registry/time unavailable or clock rollback')
        self.last_time = self.now
        return self.now

    def current_dependencies(self, rows):
        for key, row in zip(dependencies(rows), rows):
            if self.versions.get(key) != row['version']:
                raise Rejected('unknown or stale dependency')

    def approve_contract(self, record, *, author, reviewer):
        self.time()
        _shape(self.schemas['Contract record'], record)
        argument_schema(record['argument_schema'])
        approval = self.approvals.get(record['approval_ref'])
        if (author == reviewer or approval != dict(author=author, reviewer=reviewer,
                digest=contract_digest(record))):
            raise Rejected('distinct trusted reviewer approval required')
        self.current_dependencies(record['dependencies'])
        key = record['contract_id'], record['version']
        if key in self.contracts or record['version'] != self.current.get(record['contract_id'], 0) + 1:
            raise Rejected('contract versions must be immutable and sequential')
        self.contracts[key] = deepcopy(record)
        self.current[record['contract_id']] = record['version']

    def attest(self, kind, record):
        """Trusted fixture publication. Requests cannot self-attest."""
        _shape(self.schemas[kind], record)
        key = kind, record['id']
        if key in self.records:
            raise Rejected('immutable record already exists')
        digest = hashed('brainos.record.' + {'Evidence record': 'evidence',
            'Qualification record': 'qualification', 'Outcome receipt': 'outcome'}[kind] + '.v1', record)
        expected = self.attestations.get(record['attestation_ref'])
        if expected != (record['issuer'], kind, digest):
            raise Rejected('unverified record attestation')
        self.records[key] = deepcopy(record)

    def _record(self, kind, rid, request, contract):
        self.time()
        record = deepcopy(self.records.get((kind, rid)))
        if record is None:
            raise Rejected('unknown record')
        _shape(self.schemas[kind], record)
        expected = self.attestations.get(record['attestation_ref'])
        domain = 'evidence' if kind == 'Evidence record' else 'qualification'
        if expected != (record['issuer'], kind, hashed('brainos.record.' + domain + '.v1', record)):
            raise Rejected('tampered or revoked attestation')
        self.current_dependencies(record['dependencies'])
        if any(record[k] != request[k] for k in ('environment', 'scope')):
            raise Rejected('record subject/scope mismatch')
        if not record['issued_at_ms'] <= self.now < record['expires_at_ms']:
            raise Rejected('record not current')
        if kind == 'Evidence record':
            if (record['principal'] != request['principal'] or not record['provenance_roots']
                    or record['claim_type'] != 'observation'
                    or record['observed_at_ms'] > record['issued_at_ms']
                    or self.now - record['observed_at_ms'] > contract['max_age_ms']):
                raise Rejected('inapplicable, stale or indirect evidence')
            from tests.semantic_contract_evidence import content
            content(self, record)
        return record

    def qualification(self, request, contract):
        from tests.semantic_contract_qualification import verify_qualification
        return verify_qualification(self, request, contract)

    def intake(self, raw, *, authenticated_sender):
        """Authenticate and reject expired wire requests BEFORE replay lookup."""
        request = parse(raw) if isinstance(raw, (str, bytes)) else deepcopy(bounded(raw))
        if not isinstance(request, dict) or request.get('mode') not in ('strict', 'flexible'):
            raise Rejected('unsupported message mode')
        _shape(self.schemas[request['mode']], request)
        now = self.time()
        if authenticated_sender != request['sender'] or authenticated_sender not in self.identities:
            raise Rejected('sender is not authenticated or was revoked')
        issued, expiry = request['issued_at_ms'], request['expires_at_ms']
        if not issued < expiry or expiry - issued > 300000 or issued > now + 5000 or expiry <= now:
            raise Rejected('expired/invalid request time')
        if request['mode'] == 'flexible':
            if (request['sender'], request['community'], request['session']) not in self.memberships:
                raise Rejected('unknown community/session membership')
            return request
        if request['payload_digest'] == '0' * 64 or request['payload_digest'] != request_digest(request):
            raise Rejected('request digest mismatch')
        grant = (request['sender'], request['principal'], request['environment'],
                 canonical(request['scope']), request['operation'])
        if grant not in self.grants:
            raise Rejected('principal/environment/scope access not authorized')
        return request

    def verify(self, raw, *, authenticated_sender):
        request = self.intake(raw, authenticated_sender=authenticated_sender)
        now, expiry = self.now, request['expires_at_ms']
        if request['mode'] == 'flexible':
            return dict(status='discussion-only', request=request)
        self.current_dependencies(request['dependencies'])
        key = request['contract_id'], request['contract_version']
        contract = self.contracts.get(key)
        if contract is None or self.current.get(key[0]) != key[1]:
            raise Rejected('unknown or stale contract version')
        self.current_dependencies(contract['dependencies'])
        approval = self.approvals.get(contract['approval_ref'])
        if (not isinstance(approval, dict) or approval.get('author') == approval.get('reviewer')
                or approval.get('digest') != contract_digest(contract)):
            raise Rejected('contract approval revoked or changed')
        if (request['contract_digest'] != contract_digest(contract)
                or request['contract_digest'] == '0' * 64
                or request['payload_digest'] != request_digest(request)
                or request['payload_digest'] == '0' * 64):
            raise Rejected('contract or request digest mismatch')
        if request['operation'] != contract['operation'] or request['scope']['resource_type'] not in contract['applicable_resource_types']:
            raise Rejected('operation or resource type mismatch')
        _shape(contract['argument_schema'], request['contract_args'])
        grant = (request['sender'], request['principal'], request['environment'],
                 canonical(request['scope']), request['operation'])
        if grant not in self.grants:
            raise Rejected('principal/environment/scope access not authorized')
        evidence = request.get('evidence_ids', [])
        if contract['evidence_required'] and not evidence:
            raise Rejected('required evidence omitted')
        for eid in evidence:
            self._record('Evidence record', eid, request, contract)
        assessment=None
        if contract['evidence_required']:
            from tests.semantic_contract_evidence import assess
            assessment=assess(self,request,contract,evidence)
        if contract['qualification_required'] or 'qualification_id' in request:
            self.qualification(request, contract)
        if contract['effect'] == 'write':
            permit = self.permits.get(request.get('permit_ref'))
            expected = dict(sender=request['sender'], principal=request['principal'],
                operation=request['operation'], scope=request['scope'], environment=request['environment'],
                digest=prepermit_digest(request))
            if (not isinstance(permit, dict) or set(permit) != set(expected) | {'expires_at_ms'}
                    or {k: v for k, v in permit.items() if k != 'expires_at_ms'} != expected
                    or type(permit['expires_at_ms']) is not int
                    or not now < permit['expires_at_ms'] <= expiry):
                raise Rejected('missing, revoked or incorrectly bound write permit')
        return dict(status='verified-for-prototype', request=request, contract=deepcopy(contract),
                    evidence_assessment=assessment)
