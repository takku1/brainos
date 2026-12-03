"""Alias retention cannot elevate flexible data into strict authority."""
import unittest
from tests import test_semantic_contract_lifecycle as fixture
from tests.semantic_contract_aliases import AliasCache
from tests.semantic_contract_reference import Rejected
from concurrent.futures import ThreadPoolExecutor


class AliasTest(unittest.TestCase):
    # Reuse fixture lifecycle without inheriting its test methods.
    setUp = fixture.LifecycleTest.setUp
    lab = fixture.LifecycleTest.lab
    restart = fixture.LifecycleTest.restart
    assert_budget = fixture.LifecycleTest.assert_budget

    def create(self, cache, alias='x', message='create', expansion='account owner'):
        return cache.create(sender='cell-a', community='research', session='session-1',
            alias=alias, expansion=expansion, message_id=message, dependencies_=[self.request['dependencies'][0]],
            authenticated_sender='cell-a')

    def expand(self, cache, generation=1, message='use', alias='x'):
        return cache.expand(sender='cell-a', community='research', session='session-1', alias=alias,
                            generation=generation, message_id=message, authenticated_sender='cell-a')

    def test_paid_alias_expansion_remains_flexible_and_replay_is_not_an_extra_use(self):
        cache = AliasCache(self.lab())
        self.create(cache)
        result = self.expand(cache)
        self.assertEqual(result, self.expand(cache))
        self.assertEqual(result['mode'], 'flexible')
        self.assertNotIn('permit_ref', result)
        self.assertNotIn('contract_id', result)
        row = self.rt.store.find('semantic-alias-cache')[0]
        self.assertEqual(row['uses'], 1)
        self.assert_budget(spent=2, held=0)

    def test_expiry_precedes_replay_and_restart_keeps_monotonic_generation(self):
        lab = self.lab()
        cache = AliasCache(lab)
        old = self.create(cache)
        self.expand(cache)
        self.now = old['expires_at_ms']
        self.assertEqual(self.expand(cache)['status'], 'clarify')
        cache = AliasCache(self.restart())
        fresh = self.create(cache, message='create-again')
        self.assertEqual(fresh['generation'], 2)
        self.assertEqual(self.expand(cache, generation=1, message='old-generation')['status'], 'clarify')
        self.assertEqual(self.expand(cache, generation=2, message='new-generation')['status'], 'expanded')
        self.assertTrue(self.rt.store.find('semantic-alias-tombstone'))

    def test_capacity_evicts_low_value_deterministically_without_resetting_generation(self):
        cache = AliasCache(self.lab(), capacity=1)
        self.create(cache)
        self.create(cache, alias='y', message='create-y')
        self.assertEqual(self.expand(cache)['status'], 'clarify')
        self.assertEqual(self.create(cache, message='create-x-again')['generation'], 2)
        self.assertEqual(len(self.rt.store.find('semantic-alias-cache')), 1)

    def test_use_and_disagreement_limits_are_exclusive(self):
        cache = AliasCache(self.lab(), max_uses=1, max_disagreements=1)
        self.create(cache)
        self.expand(cache)
        self.assertEqual(self.expand(cache, message='use-again')['status'], 'clarify')
        rec = self.create(cache, message='new-generation')
        args = dict(sender='cell-a', community='research', session='session-1',
                    alias='x', generation=rec['generation'], observation_id='disagreement-1')
        result = cache.record_disagreement(**args)
        self.assertEqual(result, cache.record_disagreement(**args))
        self.assertEqual(result['disagreements'], 1)
        self.assertEqual(self.expand(cache, generation=rec['generation'], message='after-disagreement')['status'], 'clarify')

    def test_dependency_change_invalidates_cached_expansion(self):
        lab = self.lab()
        cache = AliasCache(lab)
        self.create(cache)
        self.expand(cache)
        registry = lab.registry()
        registry.versions['kernel', 'policy', 'access'] = 2
        lab.publish_registry(registry)
        self.assertEqual(self.expand(cache)['status'], 'clarify')

    def test_wrong_sender_and_reused_message_identity_are_refused(self):
        cache = AliasCache(self.lab())
        self.create(cache)
        with self.assertRaises((Rejected, ValueError)):
            self.create(cache, alias='different', message='create')
        with self.assertRaises(Rejected):
            cache.expand(sender='cell-a', community='research', session='session-1',
                         alias='x', generation=1, message_id='steal', authenticated_sender='attacker')
        self.assertEqual(self.rt.store.find('semantic-alias-cache')[0]['uses'], 0)

    def test_eviction_uses_current_generation_value_not_an_old_meaning_score(self):
        cache = AliasCache(self.lab(), capacity=2)
        self.create(cache, alias='x', message='x')
        self.create(cache, alias='y', message='y')
        def score(alias, value):
            key = cache.key('cell-a', 'research', 'session-1', alias)
            with self.rt.store.transaction():
                self.rt.store.put('semantic-alias-value', key, dict(id=key, generation=1, value=value))
        score('x', 10)
        score('y', 1)
        self.create(cache, alias='z', message='z')
        self.assertEqual({r['alias'] for r in self.rt.store.find('semantic-alias-cache')}, {'x', 'z'})
        score('z', 5)
        self.create(cache, alias='x', message='new-x', expansion='different meaning')
        self.create(cache, alias='w', message='w')
        self.assertEqual({r['alias'] for r in self.rt.store.find('semantic-alias-cache')}, {'z', 'w'})

    def test_concurrent_expansion_cannot_exceed_use_budget(self):
        cache = AliasCache(self.lab(), max_uses=1)
        self.create(cache)
        def use(message):
            try:
                return self.expand(cache, message=message)['status']
            except (Rejected, ValueError):
                return 'refused'
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(use, ['a', 'b']))
        self.assertEqual(results.count('expanded'), 1)
        self.assertEqual(self.rt.store.find('semantic-alias-cache')[0]['uses'], 1)
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])
        self.assertEqual(self.rt.budgets.audit(self.rt.budget_id)['detail']['flops']['held'], 0)

    def test_unfunded_or_oversized_alias_cannot_be_created(self):
        cache = AliasCache(self.lab())
        with self.assertRaises(Rejected):
            self.create(cache, expansion='\u20ac' * 2000)
        hold = self.rt.budgets.hold(self.rt.budget_id, self.rt.principal, {'flops': 100})
        with self.assertRaises(ValueError):
            self.create(cache)
        self.assertEqual(self.rt.store.find('semantic-alias-cache'), [])
        self.rt.budgets.release(hold)
        self.assert_budget(spent=0, held=0)


if __name__ == '__main__':
    unittest.main()
