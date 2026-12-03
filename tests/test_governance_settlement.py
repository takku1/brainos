"""Doc 128.0.4: no silent pricing failures or unsettled governed attempts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from brainos.app.runtime import Runtime
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed


class GovernanceSettlementTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='governance-settlement-')
        self.rt = Runtime(Path(self.tmp.name) / 'run.db', capacity={'flops': 100, 'ticks': 10})

    def tearDown(self):
        self.rt.close()
        self.tmp.cleanup()

    def execute(self, **kwargs):
        options = dict(kind='effect', target='target', operation='work',
                       cap={'flops': 40, 'ticks': 4}, do=lambda: 'result')
        options.update(kwargs)
        rt = self.rt
        return governed(rt.store, rt.budgets, rt.authority, rt.principal,
                        rt.budget_id, **options)

    def assert_settled(self, flops, ticks):
        ledger = self.rt.store.get('budget', self.rt.budget_id)
        self.assertEqual(ledger['spent'], {'flops': flops, 'ticks': ticks})
        self.assertFalse([h for h in self.rt.store.find('holding') if h['state'] == 'HELD'])
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])
        self.rt.store.verify()

    def events(self, kind):
        return [r for body, in self.rt.store.db.execute('SELECT body FROM events')
                if (r := json.loads(body))['kind'] == kind]

    def test_success_pricing_exception_charges_cap_and_releases(self):
        error = RuntimeError('success meter failed')
        def price(result):
            self.assertEqual(result, 'result')
            raise error
        with self.assertRaises(RuntimeError) as caught:
            self.execute(cost=price)
        self.assertIs(caught.exception, error)
        self.assert_settled(40, 4)
        self.assertEqual(len(self.events('governed-pricing-failed')), 1)

    def test_invalid_success_costs_fail_closed_and_settle(self):
        for invalid in (None, -1, float('nan'), float('inf'), 1.5, True, '3', {'flops': -1}):
            with self.subTest(report=invalid):
                # One independent reservation/budget per invalid report.
                self.rt.budget_id = self.rt.budgets.create(self.rt.principal,
                                                         {'flops': 100, 'ticks': 10})
                with self.assertRaises(Refused):
                    self.execute(cost=lambda _: invalid)
                self.assert_settled(40, 4)

    def test_invalid_cap_refuses_before_execution(self):
        calls = []
        with self.assertRaises(Refused):
            self.execute(cap=-1, do=lambda: calls.append(True))
        self.assertEqual(calls, [])
        self.assert_settled(0, 0)

    def test_success_overrun_is_visible_and_refused(self):
        with self.assertRaisesRegex(Refused, 'exceeds reserved'):
            self.execute(cost={'flops': 50, 'ticks': 2, 'io': 9})
        self.assert_settled(40, 2)
        event = self.events('governed-overrun')[-1]
        self.assertEqual(event['reported'], {'flops': 50, 'ticks': 2, 'io': 9})
        self.assertEqual(event['reserved'], {'flops': 40, 'ticks': 4})

    def test_zero_cap_cannot_hide_reported_work(self):
        with self.assertRaisesRegex(Refused, 'exceeds reserved'):
            self.execute(cap=0, cost=1)
        self.assert_settled(0, 0)
        self.assertEqual(len(self.events('governed-overrun')), 1)

    def test_failed_work_preserves_original_error_and_reports_overrun(self):
        error = RuntimeError('work failed')
        def fail():
            raise error
        with self.assertRaises(RuntimeError) as caught:
            self.execute(do=fail, fail_cost=lambda exc: {'flops': 400, 'ticks': 2})
        self.assertIs(caught.exception, error)
        self.assert_settled(40, 2)
        self.assertEqual(len(self.events('governed-overrun')), 1)
        self.assertIn('exceeds reserved', ' '.join(error.__notes__))

    def test_invalid_failed_work_price_charges_cap(self):
        error = RuntimeError('work failed')
        def fail():
            raise error
        with self.assertRaises(RuntimeError) as caught:
            self.execute(do=fail, fail_cost={'flops': -2})
        self.assertIs(caught.exception, error)
        self.assert_settled(40, 4)

    def test_journal_callback_failure_does_not_refund_or_leak(self):
        def journal(*args):
            raise RuntimeError('journal callback failed')
        with self.assertRaisesRegex(RuntimeError, 'journal callback'):
            self.execute(cost=12, journal=journal)
        self.assert_settled(12, 0)

    def test_event_failure_after_settlement_does_not_strand_hold(self):
        original = self.rt.store.event
        def event(kind, **fields):
            if kind == 'result-event':
                raise RuntimeError('event write failed')
            return original(kind, **fields)
        with patch.object(self.rt.store, 'event', event):
            with self.assertRaisesRegex(RuntimeError, 'event write'):
                self.execute(cost=12, journal=('result-event', {}))
        self.assert_settled(12, 0)

    def test_refused_charge_releases_reservation(self):
        with patch.object(self.rt.budgets, 'charge', side_effect=Refused('injected charge refusal')):
            with self.assertRaisesRegex(Refused, 'charge refusal'):
                self.execute(cost=12)
        self.assert_settled(0, 0)

    def test_refused_permit_or_hold_never_runs(self):
        calls = []
        with patch.object(self.rt.authority, 'check', side_effect=Refused('no authority')):
            with self.assertRaises(Refused):
                self.execute(do=lambda: calls.append(True))
        with self.assertRaises(Refused):
            self.execute(cap=1000, do=lambda: calls.append(True))
        self.assertEqual(calls, [])
        self.assert_settled(0, 0)


if __name__ == '__main__':
    unittest.main()
