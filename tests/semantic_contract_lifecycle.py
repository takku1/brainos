"""Temporary-Store Semantic Contracts lifecycle laboratory; never imported by src/.

Fixture trust is persisted here only to exercise restarts and scoped updates.
Production integration must use existing authoritative owners, not transplant
this laboratory registry. Prices/handlers/endpoints are trusted setup.
"""
from copy import deepcopy
import json
import sys

from tests.semantic_contract_reference import ROOT, Registry, Rejected, _shape, canonical, hashed

sys.path.insert(0, str(ROOT / 'src'))
from brainos.kernel.contracts import Refused


class Crash(BaseException):
    """Injected interruption bypassing ordinary failure cleanup."""


def resource_identity(request):
    """Resource ids are scoped by environment AND complete structured scope."""
    return hashed('brainos.resource.v1', dict(environment=request['environment'], scope=request['scope']))


def _grant_identity(grant):
    sender, principal, environment, scope, operation = grant
    return hashed('brainos.authorization.v1', dict(sender=sender, principal=principal,
        environment=environment, scope=json.loads(scope), operation=operation))


def _request_grant(request):
    return (request['sender'], request['principal'], request['environment'],
            canonical(request['scope']), request['operation'])


def _export(r):
    return dict(contracts=list(r.contracts.values()), current=r.current,
        versions=[dict(issuer=k[0], kind=k[1], id=k[2], version=v) for k, v in r.versions.items()],
        approvals=r.approvals, records=[dict(kind=k[0], id=k[1], record=v) for k, v in r.records.items()],
        attestations=[dict(ref=k, issuer=v[0], kind=v[1], digest=v[2]) for k, v in r.attestations.items()],
        identities=sorted(r.identities), grants=[list(g[:3])+[json.loads(g[3]), g[4]] for g in r.grants],
        memberships=[list(m) for m in r.memberships], permits=r.permits,
        manifests=r.manifests, oracles=sorted(r.oracles), chains=[list(c) for c in r.chains],
        oracle_scores=r.oracle_scores, oracle_attestations=r.oracle_attestations,
        oracle_profiles=r.oracle_profiles, manifest_authors=r.manifest_authors,
        manifest_attestations=r.manifest_attestations, adapters=list(r.adapters.values()),
        adapter_attestations=r.adapter_attestations, receivers=r.receivers,
        evidence_contents=r.evidence_contents, evidence_criteria=r.evidence_criteria,
        evidence_policy_attestations=r.evidence_policy_attestations)


def _import(data):
    r = Registry()
    r.contracts = {(c['contract_id'], c['version']): c for c in data['contracts']}
    r.current, r.approvals = data['current'], data['approvals']
    r.versions = {(d['issuer'], d['kind'], d['id']): d['version'] for d in data['versions']}
    r.records = {(d['kind'], d['id']): d['record'] for d in data['records']}
    r.attestations = {d['ref']: (d['issuer'], d['kind'], d['digest']) for d in data['attestations']}
    r.identities = set(data['identities'])
    r.grants = {tuple(g[:3])+(canonical(g[3]), g[4]) for g in data['grants']}
    r.memberships = {tuple(m) for m in data['memberships']}
    r.permits, r.manifests = data['permits'], data['manifests']
    r.oracles, r.chains = set(data['oracles']), {tuple(c) for c in data['chains']}
    for name in ('oracle_scores', 'oracle_profiles', 'manifest_authors', 'receivers',
                 'evidence_contents','evidence_criteria'):
        setattr(r, name, data.get(name, {}))
    for name in ('oracle_attestations', 'manifest_attestations', 'adapter_attestations',
                 'evidence_policy_attestations'):
        setattr(r, name, {k: tuple(v) for k, v in data.get(name, {}).items()})
    r.adapters = {tuple(a['reference'][k] for k in ('issuer', 'kind', 'id', 'version')): a
                  for a in data.get('adapters', [])}
    return r


class LifecycleLab:
    TERMINAL = {'COMMITTED', 'CANCELLED', 'EXPIRED', 'REJECTED', 'FAILED'}

    def __init__(self, runtime, *, clock, registry=None, prices=None, routes=None,
                 endpoints=None, max_requests=128, max_tombstones=512, max_history=4096, hook=None):
        self.rt, self.store, self.clock = runtime, runtime.store, clock
        self.prices = dict(prices or {'review': 10})
        if any(type(p) is not int or p <= 0 for p in self.prices.values()):
            raise ValueError('trusted positive integer execution prices required')
        if any(type(v) is not int or v<1 for v in (max_requests,max_tombstones,max_history)):
            raise ValueError('positive request capacity required')
        self.routes, self.endpoints = dict(routes or {'review': 'internal'}), endpoints or {}
        self.max_requests, self.hook, self.available = max_requests, hook, True
        self.max_tombstones,self.max_history=max_tombstones,max_history
        if registry is not None:
            with self.store.transaction():
                if self.store.find('semantic-contract-trust'):
                    raise Rejected('trust initialization is not a restart operation')
                self.store.put('semantic-contract-trust', 'current', _export(registry))
                self.store.put('semantic-contract-clock', 'receiver', {'last': registry.last_time})
                self.store.put('semantic-contract-setup', 'receiver', dict(prices=self.prices,
                    routes=self.routes, max_requests=self.max_requests,
                    max_tombstones=self.max_tombstones,max_history=self.max_history,
                    budget=runtime.budget_id, principal=runtime.principal))
        else:
            expected = dict(prices=self.prices, routes=self.routes, max_requests=self.max_requests,
                            max_tombstones=self.max_tombstones,max_history=self.max_history,
                            budget=runtime.budget_id, principal=runtime.principal)
            if self.store.get('semantic-contract-setup', 'receiver') != expected:
                raise Rejected('restart setup/budget identity mismatch')

    def _fault(self, stage):
        if self.hook:
            self.hook(stage)

    def _now(self):
        now = self.clock()
        if not self.available or type(now) is not int or now < 0:
            raise Rejected('trusted registry/time unavailable')
        last = self.store.get('semantic-contract-clock', 'receiver')['last']
        if now < last:
            raise Rejected('trusted clock rollback')
        self.store.put('semantic-contract-clock', 'receiver', {'last': now})
        return now

    def _registry(self):
        r = _import(self.store.get('semantic-contract-trust', 'current'))
        r.now = r.last_time = self._now()
        return r

    def publish_registry(self, registry):
        """Trusted fixture publisher, not callable through the message interface."""
        with self.store.transaction():
            registry = deepcopy(registry)
            previous = self.store.get('semantic-contract-trust', 'current')
            old = _import(previous)
            for key, record in old.contracts.items():
                if registry.contracts.get(key) != record:
                    raise Rejected('published contract history is immutable')
            if any(registry.current.get(k, 0) < v for k, v in old.current.items()):
                raise Rejected('current contract pointer cannot roll back')
            if any(k in registry.versions and registry.versions[k] < v for k, v in old.versions.items()):
                raise Rejected('scoped dependency versions cannot roll back')
            for ref, permit in registry.permits.items():
                if self.store.find('semantic-contract-retired-permit', id=ref):
                    raise Rejected('revoked permit identity cannot be reused')
                if ref in old.permits and permit != old.permits[ref]:
                    raise Rejected('permit binding is immutable; issue a new permit')
            for grant in old.grants | registry.grants:
                sender = grant[0]
                previously = grant in old.grants and sender in old.identities
                currently = grant in registry.grants and sender in registry.identities
                if previously != currently:
                    key = _grant_identity(grant)
                    rows = self.store.find('semantic-contract-authorization', id=key)
                    version = rows[0]['version'] if rows else 1
                    self.store.put('semantic-contract-authorization', key, dict(id=key, version=version + 1))
                if previously and not currently:
                    for ref, permit in old.permits.items():
                        if _request_grant(permit) == grant:
                            registry.permits.pop(ref, None)
            for ref in set(old.permits) - set(registry.permits):
                self.store.put('semantic-contract-retired-permit', ref, dict(id=ref))
            self.store.put('semantic-contract-trust', 'current', _export(registry))

    def _authorization_version(self, request):
        key = _grant_identity(_request_grant(request))
        rows = self.store.find('semantic-contract-authorization', id=key)
        return rows[0]['version'] if rows else 1

    def _check_authorization_version(self, rec):
        if self._authorization_version(rec['request']) != rec['authorization_version']:
            raise Rejected('admitted authority scope changed; old attempt cannot revive')

    def registry(self):
        return _import(self.store.get('semantic-contract-trust', 'current'))

    @staticmethod
    def key(request):
        return hashed('brainos.idempotency.v1', dict(sender=request['sender'], key=request['idempotency_key']))

    def _request(self,key):
        # The existence check and lookup share one snapshot, including callers
        # outside commit's transaction (concurrent attempts and recovery).
        with self.store.mutex:
            kind='semantic-contract-request'
            if self.store.db.execute('SELECT 1 FROM records WHERE kind=? AND id=?',(kind,key)).fetchone():
                return self.store.get(kind,key)
            return self.store.get('semantic-contract-history',key)

    def reclaim(self):
        """Trusted maintenance: reclaim only expired replay tombstones.

        Active/unknown effects are never evicted. Immutable history/receipts
        have a separate capacity/backpressure policy; their key index prevents
        intentional idempotency-key reuse even after a tombstone is reclaimed.
        """
        with self.store.transaction():
            now=self._now()
            removed=0
            for row in self.store.find('semantic-contract-tombstone'):
                if now>=row['retain_until_ms']:
                    self.store.delete('semantic-contract-tombstone',row['key'])
                    removed+=1
            return dict(tombstones_pruned=removed,active=self.store.count('semantic-contract-request'),
                        history=self.store.count('semantic-contract-history'))

    def _transition(self, rec, state):
        old = rec['state']
        allowed={'RECEIVED':{'RECEIVED','VALIDATED','REJECTED'},
            'VALIDATED':{'RESERVED','REJECTED'}, 'RESERVED':{'COMMITTING','CANCELLED','EXPIRED','REJECTED'},
            'COMMITTING':{'COMMITTED','FAILED','RECONCILING'},
            'RECONCILING':{'COMMITTED','FAILED','RECONCILING'}}
        if state not in allowed.get(old,set()):
            raise Rejected('terminal or invalid lifecycle transition')
        rec['state'] = state
        if state in self.TERMINAL:
            if self.store.find('semantic-contract-history',key=rec['key']):
                raise Rejected('immutable terminal history already exists')
            self.store.put('semantic-contract-history',rec['key'],rec)
            self.store.put('semantic-contract-tombstone',rec['key'],dict(key=rec['key'],
                digest=rec['request']['payload_digest'],state=state,history=rec['key'],
                retain_until_ms=rec['request']['expires_at_ms']+5000))
            self.store.delete('semantic-contract-request',rec['key'])
        else:
            self.store.put('semantic-contract-request', rec['key'], rec)
        self.store.event('semantic-contract-transition', request=rec['key'], previous=old, state=state)

    def receive(self, raw, *, authenticated_sender):
        with self.store.transaction():
            registry = self._registry()
            request = registry.intake(raw, authenticated_sender=authenticated_sender)
            if request['mode'] != 'strict':
                return dict(state='DISCUSSION_ONLY')
            key = self.key(request)
            old = (self.store.find('semantic-contract-request', key=key)
                   or self.store.find('semantic-contract-history', key=key))
            if old:
                rec = self._request(key)
                if rec['request']['payload_digest'] != request['payload_digest']:
                    raise Rejected('idempotency key reused for a different payload')
                return deepcopy(rec)
            self.reclaim()
            active=self.store.count('semantic-contract-request')
            if active>=self.max_requests:
                raise Rejected('active request capacity; never evict unresolved effects')
            if active+self.store.count('semantic-contract-tombstone')>=self.max_tombstones:
                raise Rejected('replay-protection capacity; retain unexpired tombstones')
            if active+self.store.count('semantic-contract-history')>=self.max_history:
                raise Rejected('historical retention capacity; explicit archive policy required')
            rec = dict(key=key, state='RECEIVED', request=request, authenticated_sender=authenticated_sender,
                       hold=None, attempted=False, receipt_count=0, last_receipt=None, effect=None)
            self._transition(rec, 'RECEIVED')
            try:
                verified = registry.verify(request, authenticated_sender=authenticated_sender)
                operation = request['operation']
                if operation not in self.prices or operation not in self.routes:
                    raise Rejected('no trusted operation price/route')
                route = self.routes[operation]
                if route != 'internal' and route not in self.endpoints:
                    raise Rejected('no registered reconcilable endpoint')
                if route != 'internal' and not all(callable(getattr(self.endpoints[route], m, None))
                                                   for m in ('apply', 'lookup')):
                    raise Rejected('external endpoint lacks conditional/idempotent apply and lookup')
                rec.update(price=self.prices[operation], route=route,
                           effect=verified['contract']['effect'], contract=verified['contract'],
                           authorization_version=self._authorization_version(request))
                if rec['effect'] == 'write':
                    resource = resource_identity(request)
                    fences = [d for d in request['dependencies'] if
                        (d['issuer'], d['kind'], d['id']) == ('resource-owner', 'resource', resource)]
                    if len(fences) != 1:
                        raise Rejected('complete explicit resource fence required before reservation')
                self._transition(rec, 'VALIDATED')
                rec['deadline'] = request['expires_at_ms']
                if rec['effect'] == 'write':
                    rec['deadline'] = min(rec['deadline'], registry.permits[request['permit_ref']]['expires_at_ms'])
                rec['hold'] = self.rt.budgets.hold(self.rt.budget_id, self.rt.principal, {'flops': rec['price']})
                self._transition(rec, 'RESERVED')
            except (Rejected, Refused) as exc:
                # Authenticated, digest-bound requests keep a durable terminal
                # refusal. Malformed/unauthenticated wire input never gets here.
                self._cancel(rec, 'REJECTED', str(exc))
        if rec['state'] == 'RESERVED':
            self._fault('after-reserve')
        return deepcopy(rec)

    def _release(self, rec):
        if rec['hold'] and self.store.get('holding', rec['hold'])['state'] == 'HELD':
            self.rt.budgets.release(rec['hold'])

    def _receipt(self, rec, status, effect_status, *, post_versions=(), outcome=None):
        request = rec['request']
        if status == 'committed' and not rec['attempted']:
            raise Rejected('committed operation was never funded/attempted')
        if rec['attempted']:
            settlement = self.store.get('semantic-contract-settlement', rec.get('settlement', 'missing'))
            expected = dict(request=rec['key'], hold=rec['hold'], budget=self.rt.budget_id,
                            charged=rec['price'])
            holding = self.store.get('holding', rec['hold'])
            if settlement != expected or holding['state'] != 'SPENT':
                raise Rejected('unverified or mismatched settlement reference')
        if status == 'committed' and rec['effect'] == 'write':
            if (effect_status != 'verified_applied' or not request.get('permit_ref')
                    or not rec.get('settlement') or not post_versions):
                raise Rejected('committed write requires applied effect, permit, settlement and post versions')
        if effect_status == 'verified_applied' and status != 'committed':
            raise Rejected('non-committed applied effect requires separate incident handling')
        if status == 'committed' and rec['effect'] == 'read' and effect_status != 'not_attempted':
            raise Rejected('read receipt must not claim mutation')
        count = rec['receipt_count'] + 1
        rid = hashed('brainos.receipt-id.v1', [rec['key'], count])
        receipt = dict(record_version=1, id=rid, issuer='kernel', issued_at_ms=self._now(),
            dependencies=[], attestation_ref='kernel:' + rid, request_id=request['request_id'],
            idempotency_key=request['idempotency_key'], sender=request['sender'],
            payload_digest=request['payload_digest'], contract_digest=request['contract_digest'],
            environment=request['environment'], scope=request['scope'], principal=request['principal'],
            operation=request['operation'], effect_id=rec['key'], status=status, effect_status=effect_status,
            pre_versions=request['dependencies'], post_versions=list(post_versions),
            evidence_ids=request.get('evidence_ids', []), settlement_ref=rec.get('settlement', 'not-attempted'),
            outcome_digest=hashed('brainos.outcome.v1', outcome))
        for field in ('permit_ref', 'qualification_id'):
            if field in request:
                receipt[field] = request[field]
        if rec['last_receipt']:
            receipt['previous_receipt_id'] = rec['last_receipt']
        _shape(Registry().schemas['Outcome receipt'], receipt)
        if self.store.find('semantic-contract-receipt', id=rid):
            raise Rejected('immutable receipt identity reused')
        self.store.put('semantic-contract-receipt', rid, receipt)
        self.store.put('semantic-contract-attestation', receipt['attestation_ref'], dict(issuer='kernel',
            digest=hashed('brainos.record.outcome.v1', receipt)))
        rec['last_receipt'], rec['receipt_count'] = rid, count
        return receipt

    def _cancel(self, rec, state, reason):
        self._release(rec)
        self._receipt(rec, state.lower(), 'not_attempted', outcome=reason)
        self._transition(rec, state)

    def _begin(self, key):
        with self.store.transaction():
            rec = self._request(key)
            if rec['state'] in self.TERMINAL:
                return rec
            if rec['state'] != 'RESERVED':
                raise Rejected('pending attempt requires reconciliation, never replay')
            registry = self._registry()
            if registry.now >= rec['deadline']:
                self._cancel(rec, 'EXPIRED', 'reservation deadline')
                return rec
            try:
                self._check_authorization_version(rec)
                registry.verify(rec['request'], authenticated_sender=rec['authenticated_sender'])
            except (Rejected, ValueError) as exc:
                self._cancel(rec, 'CANCELLED', str(exc))
                return rec
            self.rt.budgets.charge(rec['hold'], {'flops': rec['price']})
            self._release(rec)
            rec['attempted'] = True
            rec['attempt_started_ms'] = registry.now
            rec['settlement'] = hashed('brainos.settlement.v1', [key, rec['hold'], rec['price']])
            self.store.put('semantic-contract-settlement', rec['settlement'], dict(request=key, hold=rec['hold'],
                budget=self.rt.budget_id, charged=rec['price']))
            self._transition(rec, 'COMMITTING')
        self._fault('after-charge')
        return rec

    def commit(self, key):
        rec = self._begin(key)
        if rec['state'] != 'COMMITTING':
            return rec
        try:
            if rec['route'] == 'internal':
                with self.store.transaction():
                    rec = self._request(key)
                    if rec['state'] != 'COMMITTING':
                        # Recovery may have fenced this attempt while it was
                        # paused after charging. Never revive a terminal attempt.
                        return rec
                    # Recheck under the SAME owner lock/transaction as mutation.
                    registry = self._registry()
                    if registry.now >= rec['deadline']:
                        raise Rejected('deadline before mutation')
                    self._check_authorization_version(rec)
                    registry.verify(rec['request'], authenticated_sender=rec['authenticated_sender'])
                    post = []
                    if rec['effect'] == 'write':
                        resource = resource_identity(rec['request'])
                        version_key = ('resource-owner', 'resource', resource)
                        required = [d for d in rec['request']['dependencies'] if
                            (d['issuer'], d['kind'], d['id']) == version_key]
                        if len(required) != 1:
                            raise Rejected('explicit resource fence required')
                        current = self.store.find('semantic-contract-resource', id=resource)
                        current = current[0] if current else dict(id=resource, version=1, value=0)
                        if current['version'] != required[0]['version']:
                            raise Rejected('resource CAS conflict')
                        current.update(value=current['value'] + 1, version=current['version'] + 1)
                        self.store.put('semantic-contract-resource', resource, current)
                        registry.versions[version_key] = current['version']
                        self.store.put('semantic-contract-trust', 'current', _export(registry))
                        post = [dict(required[0], version=current['version'])]
                    self._fault('after-internal-mutation')
                    self._receipt(rec, 'committed', 'verified_applied' if post else 'not_attempted',
                                  post_versions=post, outcome={'internal': key})
                    self._transition(rec, 'COMMITTED')
            else:
                with self.store.transaction():
                    registry = self._registry()
                    if registry.now >= rec['deadline']:
                        raise Rejected('deadline before external attempt')
                    self._check_authorization_version(rec)
                    registry.verify(rec['request'], authenticated_sender=rec['authenticated_sender'])
                result = self.endpoints[rec['route']].apply(rec)
                self._fault('after-external-effect')
                self._resolve_external(rec, result)
        except Exception as exc:
            with self.store.transaction():
                rec = self._request(key)
                if rec['state'] in self.TERMINAL:
                    return rec
                if rec['route'] == 'internal':
                    self._receipt(rec, 'failed', 'verified_not_applied', outcome=str(exc))
                    self._transition(rec, 'FAILED')
                else:
                    # An error after dispatch is ambiguous, even when it sounds
                    # like a timeout or CAS failure. Only endpoint evidence settles it.
                    self._transition(rec, 'RECONCILING')
            if rec['route'] != 'internal':
                return self.recover(key)
        self._fault('after-commit')
        return self._request(key)

    def _resolve_external(self, rec, result):
        with self.store.transaction():
            rec = self._request(rec['key'])
            if rec['state'] in self.TERMINAL:
                if result is not None and result.get('effect_status')!='unknown':
                    previous=self.receipt(rec['last_receipt'])
                    same=(result.get('effect_id')==rec['key']
                        and result.get('payload_digest')==previous['payload_digest']
                        and result.get('scope')==previous['scope']
                        and result.get('effect_status')==previous['effect_status']
                        and result.get('post_versions',[])==previous['post_versions'])
                    if not same:
                        incident=hashed('brainos.effect-incident.v1',[rec['key'],result])
                        if not self.store.find('semantic-contract-incident',id=incident):
                            self.store.put('semantic-contract-incident',incident,
                                dict(id=incident,request=rec['key'],state='RECONCILING',
                                     historical_receipt=rec['last_receipt'],conflicting_result=result))
                            self.store.event('semantic-contract-effect-conflict',incident=incident)
                return rec  # Receipt publication and terminal states are monotonic.
            if result is None or result.get('effect_status') == 'unknown':
                if self._now() >= rec['deadline'] and not rec['last_receipt']:
                    self._receipt(rec, 'unresolved', 'unknown', outcome='endpoint unknown at deadline')
                self._transition(rec, 'RECONCILING')
                return rec
            if (result.get('effect_id') != rec['key']
                    or result.get('payload_digest') != rec['request']['payload_digest']
                    or result.get('scope') != rec['request']['scope']):
                raise Rejected('endpoint evidence binding mismatch')
            if (result['effect_status'] in ('verified_applied','not_attempted')
                    and result.get('authorization_version')!=rec['authorization_version']):
                raise Rejected('endpoint did not verify the admitted authorization fence')
            if result['effect_status'] == 'not_attempted' and rec['effect'] == 'read':
                if (type(result.get('read_at_ms')) is not int
                        or not rec['attempt_started_ms'] <= result['read_at_ms'] < rec['deadline']
                        or result['read_at_ms'] > self._now() or result.get('post_versions')):
                    raise Rejected('read result time/mutation status not verified')
                self._receipt(rec, 'committed', 'not_attempted', outcome=result)
                self._transition(rec, 'COMMITTED')
            elif result['effect_status'] == 'verified_applied':
                resource = resource_identity(rec['request'])
                fence = [d for d in rec['request']['dependencies'] if
                         (d['issuer'], d['kind'], d['id']) == ('resource-owner', 'resource', resource)]
                expected = [dict(fence[0], version=fence[0]['version'] + 1)] if len(fence) == 1 else None
                if (type(result.get('applied_at_ms')) is not int
                        or not rec['attempt_started_ms'] <= result['applied_at_ms'] < rec['deadline']
                        or result['applied_at_ms'] > self._now()
                        or result.get('post_versions') != expected or expected is None):
                    raise Rejected('endpoint application time/post versions unverified')
                self._receipt(rec, 'committed', 'verified_applied',
                              post_versions=result['post_versions'], outcome=result)
                registry = self._registry()
                resource_key = ('resource-owner', 'resource', resource)
                if resource_key in registry.versions:
                    # Preserve later current versions; never resurrect an unknown
                    # or revoked owner merely from a historical effect receipt.
                    registry.versions[resource_key] = max(registry.versions[resource_key], expected[0]['version'])
                    self.store.put('semantic-contract-trust', 'current', _export(registry))
                self._transition(rec, 'COMMITTED')
            elif result['effect_status'] == 'verified_not_applied':
                if result.get('post_versions') or result.get('applied_at_ms') is not None:
                    raise Rejected('non-applied endpoint result asserts applied versions/time')
                self._receipt(rec, 'failed', 'verified_not_applied', outcome=result)
                self._transition(rec, 'FAILED')
            else:
                raise Rejected('unknown endpoint outcome type')
            return rec

    def recover(self, key):
        with self.store.transaction():
            rec = self._request(key)
            self._now()
            if rec['state'] in self.TERMINAL:
                return rec
            if rec['state'] == 'RESERVED':
                self._cancel(rec, 'CANCELLED', 'unstarted reservation cancelled on recovery')
                return rec
            if rec['route'] == 'internal':
                # Mutation + terminal state share one transaction. If terminal
                # state is absent, no internal effect committed.
                self._receipt(rec, 'failed', 'verified_not_applied', outcome='interrupted internal attempt')
                self._transition(rec, 'FAILED')
                return rec
            self._transition(rec, 'RECONCILING')
        try:
            result = self.endpoints[rec['route']].lookup(rec)
            return self._resolve_external(rec, result)
        except Exception as exc:
            with self.store.transaction():
                rec = self._request(key)
                if rec['state'] in self.TERMINAL:
                    return rec
                self.store.event('semantic-contract-reconciliation-pending', request=key, reason=type(exc).__name__)
                if self._now() >= rec['deadline'] and not rec['last_receipt']:
                    self._receipt(rec, 'unresolved', 'unknown', outcome='reconciliation unavailable')
                self._transition(rec, 'RECONCILING')
                return rec

    def receipt(self, rid):
        receipt = self.store.get('semantic-contract-receipt', rid)
        attestation = self.store.get('semantic-contract-attestation', receipt['attestation_ref'])
        if attestation != dict(issuer='kernel', digest=hashed('brainos.record.outcome.v1', receipt)):
            raise Rejected('receipt integrity mismatch')
        return receipt
