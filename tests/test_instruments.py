"""S5 funding, captured configuration, concurrency and durable continuation."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.app.continuation import Continuation
from brainos.capabilities.instruments import Instruments
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed_job, reconcile_job


def configurations():
    return {name:dict(version='1', configure={'flops':1}, observe={'flops':3},
        maintenance={'flops':2}, parameters={'channel':name}) for name in ('a','b')}


class InstrumentsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='instruments-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'runtime.db'
        self.runtime = Runtime(self.path, capacity={'flops':100}, clock=lambda:1000)
        self.addCleanup(lambda:self.runtime.close())
        self.cycle = 0
        self.instrument = Instruments(self.runtime, configurations(), target='logs', cycle=lambda:self.cycle)

    def spent(self):
        audit = self.runtime.budgets.audit(self.runtime.budget_id)
        self.assertTrue(audit['balanced'])
        return self.runtime.store.get('budget', self.runtime.budget_id)['spent']['flops']

    def test_funding_permits_and_one_maintenance_payment_per_cycle(self):
        with self.assertRaises(Refused):
            self.instrument.observe('unconfigured', {}, lambda *args:'no')
        current = self.instrument.configure('a', key='c0')
        self.assertEqual(current['config'], {'id':'a','version':'1'})
        first = self.instrument.observe('o0', {'query':1}, lambda definition, capture, inputs:inputs,
                                        event_time=100, collected_at=200, event_id='event')
        self.assertEqual(first['cycle'],0)
        self.assertEqual(first['event_time'],100)
        self.assertEqual(first['time_unit'],'utc-epoch-ms')
        self.assertEqual(self.spent(),6)
        self.instrument.observe('o1', {}, lambda *args:'second')
        self.assertEqual(self.spent(),9)
        self.cycle = 1
        third = self.instrument.observe('o2', {}, lambda *args:'third')
        self.assertEqual(third['cycle'],1)
        self.assertEqual(self.spent(),14)
        jobs = self.runtime.store.find('governed-job')
        self.assertEqual({r['operation'] for r in jobs},
            {'instrument.configure','instrument.observe','instrument.maintain'})
        self.assertTrue(all(r['token'] for r in jobs))

    def test_delayed_observation_retains_start_configuration_not_current(self):
        self.instrument.configure('a', key='c0')
        def delayed(definition, capture, inputs):
            self.instrument.configure('b', key='c1')
            self.cycle = 1
            # Caller data cannot select the envelope's configuration.
            return {'config':{'id':'forged','version':'9'}}
        receipt = self.instrument.observe('o0', {}, delayed)
        self.assertEqual(receipt['config'], {'id':'a','version':'1'})
        self.assertEqual(receipt['epoch'],1)
        self.assertEqual(receipt['cycle'],0)
        self.assertEqual(self.instrument.current()['config']['id'],'b')
        self.assertIsNone(receipt['event_time'])
        self.assertIsNone(receipt['collected_at'])
        self.assertEqual(self.spent(),7)

    def test_historical_retry_never_dispatches_or_relabels_and_key_reuse_refuses(self):
        first = self.instrument.configure('a',key='c0')
        receipt = self.instrument.observe('o0', {'q':1}, lambda *args:'observed')
        self.instrument.configure('b',key='c1')
        self.cycle = 1
        def forbidden(*args):
            self.fail('historical retry dispatched')
        self.assertEqual(self.instrument.configure('a',key='c0'),first)
        self.assertEqual(self.instrument.observe('o0',{'q':1},forbidden),receipt)
        with self.assertRaises(Refused):
            self.instrument.observe('o0',{'q':2},forbidden)
        with self.assertRaises(Refused):
            self.instrument.configure('b',key='c0')
        self.assertEqual(self.instrument.current()['config']['id'],'b')
        self.assertEqual(self.spent(),7)

    def test_unfunded_and_unauthorized_work_does_not_call_callback(self):
        self.instrument.configure('a',key='c0')
        self.instrument.maintain()
        # Consume remaining funds through the existing ledger, not an edited balance.
        hold = self.runtime.budgets.hold(self.runtime.budget_id,self.runtime.principal,{'flops':96})
        self.runtime.budgets.charge(hold,{'flops':96})
        calls=[]
        with self.assertRaises(Refused):
            self.instrument.observe('unfunded',{},lambda *args:calls.append(1))
        self.assertEqual(calls,[])
        with patch.object(self.runtime.authority,'issue',side_effect=Refused('no authority')):
            with self.assertRaises(Refused):
                self.instrument.configure('b',key='denied')
        self.assertEqual(self.instrument.current()['config']['id'],'a')
        self.assertEqual(self.spent(),99)

    def test_failed_and_interrupted_attempts_remain_paid_without_reexecution(self):
        self.instrument.configure('a',key='c0')
        def fail(*args):
            raise RuntimeError('sensor unavailable')
        with self.assertRaises(RuntimeError):
            self.instrument.observe('failed',{},fail)
        self.assertEqual(self.spent(),6)
        class Cut(BaseException): pass
        def cut(*args): raise Cut()
        with self.assertRaises(Cut):
            self.instrument.observe('cut',{},cut)
        key = self.instrument._key('observe','cut')
        self.assertEqual(self.runtime.store.get('governed-job',key)['status'],'running')
        self.assertEqual(reconcile_job(self.runtime,key)['status'],'unknown')
        self.assertEqual(self.spent(),9)
        with self.assertRaises(Refused):
            self.instrument.observe('cut',{},lambda *args:self.fail('retry'))
        self.assertEqual(self.spent(),9)

    def test_two_admitted_configuration_changes_have_one_atomic_winner(self):
        self.instrument.configure('a',key='c0')
        barrier = threading.Barrier(2)
        def wrapped(runtime, key, **kwargs):
            original = kwargs['do']
            def synchronized():
                result=original()
                barrier.wait(timeout=10)
                return result
            kwargs['do']=synchronized
            return governed_job(runtime,key,**kwargs)
        def change(key):
            try:
                return self.instrument.configure('b',key=key)
            except Refused as error:
                return error
        with patch('brainos.capabilities.instruments.governed_job',wrapped):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results=list(pool.map(change,('c1','c2')))
        self.assertEqual(sum(isinstance(r,Refused) for r in results),1)
        self.assertEqual(self.instrument.current()['epoch'],2)
        self.assertEqual(self.spent(),3)

    def test_commit_guard_refusal_keeps_attempt_cost_and_no_observation_receipt(self):
        allowed=[True]
        instrument=Instruments(self.runtime,configurations(),target='guarded',
            cycle=lambda:self.cycle,check=lambda:allowed[0])
        instrument.configure('a',key='c0')
        def observe(*args):
            allowed[0]=False
            return 'sample'
        with self.assertRaises(Refused):
            instrument.observe('o0',{},observe)
        self.assertEqual(self.spent(),6)
        self.assertFalse(self.runtime.store.find('instrument-receipt',id=instrument._key('observe','o0')))

    def test_restart_preserves_configuration_budget_and_replay_without_maintenance_refund(self):
        self.instrument.configure('a',key='c0')
        observation=self.instrument.observe('o0',{},lambda *args:'saved')
        state=self.instrument.snapshot_state()
        continuation=Continuation(self.runtime,'instruments-test')
        self.instrument.register_with(continuation)
        self.assertIn('instruments',continuation._snapshot())
        budget_id=self.runtime.budget_id
        self.runtime.close()
        self.runtime=Runtime(self.path,resume_budget_id=budget_id,clock=lambda:1000)
        self.instrument=Instruments(self.runtime,configurations(),target='logs',cycle=lambda:self.cycle)
        self.instrument.restore_state(state)
        self.assertEqual(self.spent(),6)
        self.assertEqual(self.instrument.observe('o0',{},lambda *args:self.fail('replayed')),observation)
        self.instrument.maintain()
        self.assertEqual(self.spent(),6)
        self.instrument.configure('b',key='c1')
        with self.assertRaises(Refused):
            self.instrument.restore_state(state)

    def test_definition_change_and_invalid_metadata_refuse_without_admission(self):
        self.instrument.configure('a',key='c0')
        changed=configurations()
        changed['a']['version']='2'
        with self.assertRaises(Refused):
            Instruments(self.runtime,changed,target='logs',cycle=lambda:0)
        for kwargs in ({'event_time':True},{'event_time':2,'collected_at':1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(Refused):
                self.instrument.observe('bad',{},lambda *args:self.fail('invalid'),**kwargs)
        self.assertEqual(self.spent(),1)
        self.cycle=True
        with self.assertRaises(Refused):
            self.instrument.maintain()

    def test_cycle_rollback_cannot_reuse_historical_maintenance_for_new_work(self):
        self.instrument.configure('a',key='c0')
        self.instrument.observe('o0',{},lambda *args:'zero')
        self.cycle=1
        self.instrument.observe('o1',{},lambda *args:'one')
        self.cycle=0
        with self.assertRaisesRegex(Refused,'backwards'):
            self.instrument.observe('o2',{},lambda *args:self.fail('clock rollback'))
        self.assertEqual(self.spent(),11)

    def test_abrupt_process_death_reconciles_attempts_and_preserves_completed_receipts(self):
        for phase in ('during-observation','after-commit'):
            with self.subTest(phase=phase):
                self.runtime.close()
                path=Path(self.tmp.name)/(phase+'.db')
                self.runtime=Runtime(path,capacity={'flops':100},clock=lambda:1000)
                self.instrument=Instruments(self.runtime,configurations(),target='logs',cycle=lambda:0)
                self.instrument.configure('a',key='c0')
                self.instrument.maintain()
                budget=self.runtime.budget_id
                self.runtime.close()
                child=subprocess.run([sys.executable,'-m','tests.instruments_crash_worker',
                    str(path),budget,phase],cwd=ROOT,capture_output=True,text=True,timeout=30)
                self.assertEqual(child.returncode,91,child.stderr)
                self.runtime=Runtime(path,resume_budget_id=budget,clock=lambda:1000)
                self.instrument=Instruments(self.runtime,configurations(),target='logs',cycle=lambda:0)
                key=self.instrument._key('observe','crash')
                status=reconcile_job(self.runtime,key)['status']
                self.assertEqual(status,'unknown' if phase=='during-observation' else 'completed')
                self.assertEqual(self.spent(),6)
                if phase=='during-observation':
                    with self.assertRaises(Refused):
                        self.instrument.observe('crash',{},lambda *args:self.fail('unknown reexecution'))
                else:
                    receipt=self.instrument.observe('crash',{},lambda *args:self.fail('completed reexecution'))
                    self.assertEqual(receipt['data'],'durable observation')
                    self.assertEqual(receipt['config'],{'id':'a','version':'1'})
                self.assertEqual(self.spent(),6)
                self.assertFalse(any(r['state']=='HELD' for r in self.runtime.store.find('holding')))

    def test_a_new_budget_or_principal_cannot_create_a_second_owner_for_the_same_target(self):
        self.instrument.configure('a',key='c0')
        self.runtime.close()
        for principal in ('operator','other-principal'):
            self.runtime=Runtime(self.path,capacity={'flops':100},principal=principal,clock=lambda:1000)
            try:
                with self.subTest(principal=principal), self.assertRaisesRegex(Refused,'definition'):
                    Instruments(self.runtime,configurations(),target='logs',cycle=lambda:0)
            finally:
                self.runtime.close()

    def test_observation_uses_the_admitted_input_snapshot_even_if_caller_mutates_it(self):
        self.instrument.configure('a',key='c0')
        inputs={'target':'admitted-resource'}
        def wrapped(runtime,key,**kwargs):
            original=kwargs['do']
            if kwargs['operation']=='instrument.observe':
                def changed():
                    inputs['target']='different-resource'
                    return original()
                kwargs['do']=changed
            return governed_job(runtime,key,**kwargs)
        with patch('brainos.capabilities.instruments.governed_job',wrapped):
            receipt=self.instrument.observe('o0',inputs,lambda definition,capture,received:received)
        self.assertEqual(receipt['data'],{'target':'admitted-resource'})


if __name__=='__main__':
    unittest.main()
