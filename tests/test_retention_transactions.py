"""Failed persistence cannot publish knowledge or executable skill metadata."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from brainos.kernel.store import Store
from brainos.cognition.epistemic import KnowledgeBase
from brainos.capabilities.skills import SkillRegistry, SkillSpec


class RetentionTransactionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name)/'s.db')

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_failed_conflict_write_does_not_contest_in_memory(self):
        kb = KnowledgeBase(self.store)
        kb.consolidate('k', 'd', {'v': 1}, 'source', 0)
        with patch.object(self.store, 'put', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                kb.consolidate('k', 'd', {'v': 2}, 'other', 1)
        self.assertEqual(kb.lookup('k')['status'], 'valid')
        self.assertEqual(self.store.get('knowledge', 'k')['status'], 'valid')

    def test_failed_use_write_does_not_credit_uncommitted_utility(self):
        kb = KnowledgeBase(self.store)
        kb.consolidate('k', 'd', {}, 'source', 0)
        with patch.object(self.store, 'put', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                kb.record_use('k', 5)
        self.assertEqual(kb.lookup('k')['uses'], 0)
        self.assertEqual(kb.lookup('k')['utility'], 0)

    def test_failed_skill_write_does_not_admit_an_unpersisted_skill(self):
        reg = SkillRegistry(self.store)
        spec = SkillSpec(name='x', version=1, initiation='i', policy='p',
                         termination='t', validation='v', rollback='r', cost={}, authority='a')
        with patch.object(self.store, 'put', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                reg.register(spec, tested=True)
        self.assertIsNone(reg.get('x'))

    def test_bounded_knowledge_keeps_history_outside_active_cache(self):
        kb = KnowledgeBase(self.store, max_entries=2)
        for i in range(4):
            kb.consolidate(str(i), 'd', {'i': i}, 'source', i)
        self.assertEqual(len(kb._entries), 2)
        self.assertEqual(self.store.get('knowledge', '0')['status'], 'retired')
        restored = KnowledgeBase(self.store, max_entries=2)
        self.assertEqual(set(restored.valid_entries()), {'2', '3'})

    def test_returned_knowledge_cannot_mutate_validated_cache(self):
        kb = KnowledgeBase(self.store)
        returned = kb.consolidate('k', 'd', {'v': 1}, 'source', 0)
        returned['payload']['v'] = 99
        read = kb.lookup('k')
        read['payload']['v'] = 98
        self.assertEqual(kb.lookup('k')['payload'], {'v': 1})

    def test_skill_metadata_is_not_a_mutable_authority_alias(self):
        reg = SkillRegistry(self.store)
        spec = SkillSpec(name='x', version=1, initiation='i', policy='p',
                         termination='t', validation='v', rollback='r',
                         cost={'flops': 3}, authority='a')
        reg.register(spec, tested=True)
        spec['cost']['flops'] = 0
        read = reg.get('x')
        read['cost']['flops'] = 1
        self.assertEqual(reg.get('x')['cost']['flops'], 3)
