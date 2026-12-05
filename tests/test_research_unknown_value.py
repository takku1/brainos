"""Unknown benefit is retained data, never a made-up zero-valued estimate."""
import unittest

from tests.test_epistemic import Kit
from brainos.kernel.contracts import Refused


class UnknownResearchValueTest(unittest.TestCase):
    def kit(self):
        kit = Kit()
        self.addCleanup(kit.close)
        return kit

    def test_unknown_requires_explicit_exploratory_ungated_profile(self):
        kit = self.kit()
        gated = kit.service()
        with self.assertRaises(Refused):
            gated.request('a', 'q', 'd', None, 0, direction='exploratory')
        service = kit.service(voi_gate=False)
        with self.assertRaises(Refused):
            service.request('a', 'q', 'd', None, 0)
        self.assertEqual(service.queue, {})
        self.assertEqual(kit.spent(), 0)

    def test_unknown_survives_coalescing_restore_and_paid_execution(self):
        kit = self.kit()
        service = kit.service(voi_gate=False, regulate=False, capacity=1)
        ticket = service.request('a', 'q', 'd', None, 0, direction='exploratory')
        self.assertIsNone(ticket['value'])
        service.request('b', 'q', 'd', 1000, 0, direction='exploratory')
        service.request('c', 'known', 'd', 1000, 0, direction='exploratory')
        self.assertIsNone(service.value('d', service.queue['q']['gains']))
        restored = kit.service(voi_gate=False, regulate=False, capacity=1)
        restored.restore_state(service.snapshot_state())
        restored.step(1)
        self.assertEqual(kit.calls, ['known'])
        result = restored.step(2)
        self.assertEqual({row[0] for row in result['delivered']}, {'a', 'b'})
        self.assertEqual(kit.calls, ['known', 'q'])
        self.assertEqual(kit.spent(), 600)
        self.assertTrue(kit.budgets.audit(kit.bid)['balanced'])
        restored.feedback('d', 'q', None, 2)
        self.assertEqual(restored.kb.lookup('q')['uses'], 1)

    def test_failed_unknown_investigation_still_pays_its_reservation(self):
        kit = self.kit()
        def fail(key, domain):
            raise RuntimeError('failed acquisition')
        service = kit.service(investigate=fail, voi_gate=False)
        service.request('a', 'q', 'd', None, 0, direction='exploratory')
        with self.assertRaisesRegex(RuntimeError, 'failed acquisition'):
            service.step(1)
        self.assertEqual(kit.spent(), 500)
        self.assertEqual(service.queue, {})
        self.assertTrue(kit.budgets.audit(kit.bid)['balanced'])

    def test_restore_cannot_bypass_changed_exploration_profile(self):
        kit = self.kit()
        service = kit.service(voi_gate=False)
        service.request('a', 'q', 'd', None, 0, direction='exploratory')
        gated = kit.service()
        gated.restore_state(service.snapshot_state())
        with self.assertRaises(Refused):
            gated.step(1)
        self.assertEqual(kit.spent(), 0)

    def test_unknown_cannot_downgrade_an_existing_reactive_request(self):
        kit = self.kit()
        service = kit.service(voi_gate=False)
        service.request('a', 'q', 'd', 1000, 0)
        with self.assertRaises(Refused):
            service.request('b', 'q', 'd', None, 0, direction='exploratory')
        self.assertEqual(service.queue['q']['gains'], [1000])
