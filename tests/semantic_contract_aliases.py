"""Bounded, persistent flexible-alias prototype using existing governed jobs."""
from copy import deepcopy

from tests.semantic_contract_reference import Rejected, _shape, bounded, dependencies, hashed, SAFE_INT
from brainos.kernel.governance import governed_job


class AliasCache:
    def __init__(self, lab, *, capacity=128, ttl_ms=100000, max_uses=32, max_disagreements=2):
        limits = (capacity, ttl_ms, max_uses, max_disagreements)
        if any(type(x) is not int or x < 1 for x in limits) or any(
                x > cap for x, cap in zip(limits, (128, 100000, 32, 2))):
            raise Rejected('alias configuration exceeds pilot limits')
        self.lab, self.store = lab, lab.store
        self.capacity, self.ttl, self.uses, self.disagreements = limits
        self.setup = dict(capacity=capacity, ttl_ms=ttl_ms,
                          max_uses=max_uses, max_disagreements=max_disagreements)
        with self.store.transaction():
            old = self.store.find('semantic-alias-setup')
            if old and old[0] != self.setup:
                raise Rejected('alias setup changed across restart')
            if not old:
                self.store.put('semantic-alias-setup', 'receiver', self.setup)

    @staticmethod
    def key(sender, community, session, alias):
        return hashed('brainos.alias-key.v1', [sender, community, session, alias])

    def _authorize(self, sender, community, session, authenticated_sender):
        registry = self.lab._registry()
        if (sender != authenticated_sender or sender not in registry.identities
                or (sender, community, session) not in registry.memberships):
            raise Rejected('alias identity/community/session not authorized')
        return registry

    def _run(self, sender, message_id, operation, target, inputs, commit):
        if not isinstance(message_id, str) or not message_id:
            raise Rejected('non-reused message identity required')
        key = hashed('brainos.alias-job.v1', [sender, message_id])
        def apply(output):
            output['result'] = commit()
        # The existing staged primitive owns admission, atomic mutation and
        # attempted cost. No second ledger/scheduler or automatic retry.
        return governed_job(self.lab.rt, key, target=target, operation=operation,
            cap={'flops': 1}, inputs=inputs, do=lambda: {'result': None}, commit=apply)['result']

    def _active(self, record, registry):
        if (registry.now >= record['expires_at_ms'] or record['uses'] >= record['max_uses']
                or record['disagreements'] >= record['max_disagreements']):
            return False
        try:
            registry.current_dependencies(record['dependencies'])
        except Rejected:
            return False
        return True

    def _drop(self, key, record, reason, now):
        self.store.delete('semantic-alias-cache', key)
        self.store.put('semantic-alias-tombstone', key + ':' + str(record['generation']),
            dict(key=key, generation=record['generation'], reason=reason,
                 retain_until_ms=record['expires_at_ms'] + 5000, retired_at_ms=now))

    def create(self, *, sender, community, session, alias, expansion, message_id,
               dependencies_, authenticated_sender):
        for text in (sender, community, session, alias, expansion):
            if not isinstance(text, str) or not text:
                raise Rejected('nonempty alias fields required')
        bounded([sender, community, session, alias, expansion, dependencies_])
        if any(len(x.encode('utf-8')) > 256 for x in (sender, community, session, alias)) \
                or len(expansion.encode('utf-8')) > 4096:
            raise Rejected('alias identifier/expansion byte limit')
        dependencies_ = deepcopy(dependencies_)
        key = self.key(sender, community, session, alias)
        inputs = dict(sender=sender, community=community, session=session,
                      alias=alias, expansion=expansion, dependencies=dependencies_)
        def commit():
            registry = self._authorize(sender, community, session, authenticated_sender)
            dependencies(dependencies_)
            registry.current_dependencies(dependencies_)
            # Bound entries across communities for an authenticated sender/session.
            rows = self.store.find('semantic-alias-cache', sender=sender, session=session)
            for old in rows:
                if not self._active(old, registry):
                    self._drop(self.key(sender, old['community'], session, old['alias']),
                               old, 'expired-or-invalid', registry.now)
            rows = self.store.find('semantic-alias-cache', sender=sender, session=session)
            existing = [r for r in rows if self.key(sender, r['community'], session, r['alias']) == key]
            if existing:
                self._drop(key, existing[0], 'new-generation', registry.now)
            elif len(rows) >= self.capacity:
                def rank(row):
                    rk = self.key(sender, row['community'], session, row['alias'])
                    scores = self.store.find('semantic-alias-value', id=rk)
                    value = (scores[0]['value'] if scores and
                             scores[0].get('generation') == row['generation'] else 0)
                    return value, row['created_at_ms'], rk
                victim = min(rows, key=rank)
                self._drop(self.key(sender, victim['community'], session, victim['alias']),
                           victim, 'capacity', registry.now)
            generations = self.store.find('semantic-alias-generation', id=key)
            generation = (generations[0]['generation'] if generations else 0) + 1
            if generation > SAFE_INT:
                raise Rejected('alias generation range exhausted')
            record = dict(sender=sender, community=community, session=session, alias=alias,
                expansion=expansion, generation=generation, created_at_ms=registry.now,
                expires_at_ms=registry.now+self.ttl, uses=0, max_uses=self.uses,
                disagreements=0, max_disagreements=self.disagreements, dependencies=deepcopy(dependencies_))
            _shape(registry.schemas['Alias cache record'], record)
            self.store.put('semantic-alias-cache', key, record)
            self.store.put('semantic-alias-generation', key, dict(id=key, generation=generation))
            return record
        with self.store.transaction():
            self._authorize(sender, community, session, authenticated_sender)
        return self._run(sender, message_id, 'alias-create', key, inputs, commit)

    def expand(self, *, sender, community, session, alias, generation, message_id,
               authenticated_sender):
        key = self.key(sender, community, session, alias)
        def lookup(registry):
            rows = self.store.find('semantic-alias-cache', sender=sender, session=session,
                                   community=community, alias=alias)
            if not rows or type(generation) is not int or generation != rows[0]['generation']:
                return None
            return rows[0] if self._active(rows[0], registry) else None
        with self.store.transaction():
            registry = self._authorize(sender, community, session, authenticated_sender)
            if lookup(registry) is None:
                return dict(mode='flexible', status='clarify', expansion=None)
        def commit():
            registry = self._authorize(sender, community, session, authenticated_sender)
            record = lookup(registry)
            if record is None:
                raise Rejected('alias invalidated before expansion')
            record['uses'] += 1
            self.store.put('semantic-alias-cache', key, record)
            return dict(mode='flexible', status='expanded', expansion=record['expansion'], generation=generation)
        return self._run(sender, message_id, 'alias-expand', key,
                         dict(key=key, generation=generation), commit)

    def record_disagreement(self, *, sender, community, session, alias, generation, observation_id):
        """Trusted receiver/oracle hook; not an untrusted message field."""
        key = self.key(sender, community, session, alias)
        def commit():
            record = self.store.get('semantic-alias-cache', key)
            if type(generation) is not int or record['generation'] != generation:
                raise Rejected('wrong alias generation')
            record['disagreements'] += 1
            self.store.put('semantic-alias-cache', key, record)
            return dict(disagreements=record['disagreements'])
        return self._run(sender, observation_id, 'alias-disagreement', key,
                         dict(key=key, generation=generation), commit)
