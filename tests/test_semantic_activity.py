"""Semantic proposals through existing activities; fake model, actual SQLite."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import subprocess
import sys
import unittest
from unittest.mock import patch

from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from brainos.capabilities.semantic import SemanticProposer
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused
from demo.unfamiliar_estate import SQLiteEstate
from tests.test_semantic_proposer import PIN,reply


class Cut(BaseException): pass


class SemanticActivityTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='semantic-activity-')
        self.addCleanup(self.tmp.cleanup)
        self.rt=Runtime(Path(self.tmp.name)/'runtime.db',capacity=dict(
            units=100,flops=30,semantic_calls=2,prompt_tokens=16384,output_tokens=256))
        self.addCleanup(self.rt.close)
        for name in ('a','b'): self.rt.scheduler.add_cell(Cell(name,1))
        self.started,self.release=threading.Event(),threading.Event()
        self.addCleanup(self.release.set)
        self.calls=[]
        def transport(request):
            self.calls.append(request)
            self.started.set()
            if not self.release.wait(5): raise RuntimeError('test release timed out')
            return reply()
        self.cap=SemanticProposer(self.rt,transport,PIN,target='research',access=lambda:True,
                                  max_output_tokens=128)
        self.handler=self.cap.activity_handler()
        self.estate=SQLiteEstate(self.rt,3)
        instrument=Instruments(self.rt,self.estate.observation_definitions(),target=self.estate.id,cycle=lambda:0)
        instrument.configure('catalog',key='catalog-config')
        def inspect(context):
            return dict(value=instrument.observe(context['job_id'],{},self.estate.read)['data'])
        self.a=self.rt.open_activities({'semantic':self.handler,'inspect':inspect},
            concurrent=True,workers=2,read_only=('semantic','inspect'))
        self.a.intention('purpose',purpose='independent investigations',resolution='both qualified')
        for name in ('a','b'):
            self.a.activity(name,'purpose')
            self.a.bind(name,name,name)

    def model_job(self):
        self.a.submit('model-job','a','semantic',args={'system':'data only','user':'observations'},
                      cost={'units':1})

    def test_model_wait_does_not_block_another_nodes_real_data_observation(self):
        self.model_job()
        self.a.submit('inspect-job','b','inspect',cost={'units':1})
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'model-job')
            self.assertTrue(self.started.wait(5))
            try:
                self.a.reconcile()
                self.assertEqual(self.a._get('job','model-job')['status'],'running')
                result=self.rt.scheduler.step_jobs(1)[0]
                self.assertEqual(result['id'],'inspect-job')
                self.assertEqual(result['status'],'completed')
                self.assertEqual(len(result['result']['value']['entities']),2)
                self.assertFalse(pending.done())
            finally: self.release.set()
            model=pending.result(timeout=5)
        self.assertEqual(model['status'],'completed')
        self.assertEqual(model['result']['value']['status'],'unverified')
        self.assertEqual(len(self.calls),1)
        spent=self.rt.store.get('budget',self.rt.budget_id)['spent']
        self.assertEqual(spent,dict(units=2,flops=3,semantic_calls=1,prompt_tokens=8192,output_tokens=128))
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])
        self.assertEqual(self.rt.budgets.holding_counts()['live'],0)

    def interrupted(self):
        def transport(request):
            self.calls.append(request)
            raise Cut()
        self.cap._transport=transport
        self.model_job()
        with self.assertRaises(Cut): self.a.execute('model-job')
        self.assertEqual(self.rt.budgets.holding_counts()['live'],2)

    def test_parent_and_child_unknown_attempts_settle_once_without_model_calls(self):
        self.interrupted()
        self.cap.disable()
        self.a.reconcile()
        self.a.reconcile()
        self.assertEqual(self.a._get('job','model-job')['status'],'unknown')
        self.assertTrue(all(r['status']=='unknown' for r in self.rt.store.find('governed-job')
                            if r['operation'] in ('semantic','semantic.propose')))
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.rt.budgets.holding_counts()['live'],0)
        spent=self.rt.store.get('budget',self.rt.budget_id)['spent']
        self.assertEqual(spent['units'],1)
        self.assertEqual(spent['semantic_calls'],1)
        self.assertEqual(spent['prompt_tokens'],8192)
        self.assertEqual(self.rt.scheduler.step_jobs(2),[])

    def test_recovery_interruption_and_frontend_reclamation_cannot_strand_child_debt(self):
        self.interrupted()
        with patch.object(self.handler,'reconcile',side_effect=Cut):
            with self.assertRaises(Cut): self.a.reconcile()
        self.assertEqual(self.a._get('job','model-job')['status'],'unknown')
        self.assertEqual(self.rt.budgets.holding_counts()['live'],1)
        self.a.reclaim('a')
        self.cap.disable()
        self.a.reconcile()
        self.assertEqual(self.rt.budgets.holding_counts()['live'],0)
        self.assertEqual(len(self.calls),1)
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])

    def test_disabled_provider_is_not_reactivated_by_a_queued_activity(self):
        self.model_job()
        self.cap.disable()
        result=self.rt.scheduler.step_jobs(1)[0]
        self.assertEqual(result['status'],'failed')
        self.assertEqual(self.calls,[])
        self.assertEqual(self.rt.store.find('semantic-attempt'),[])
        self.assertEqual(self.rt.store.get('budget',self.rt.budget_id)['spent']['semantic_calls'],0)
        self.assertEqual(self.rt.budgets.holding_counts()['live'],0)

    def test_handler_cannot_accept_privilege_or_parameter_fields_from_args(self):
        self.a.submit('forged','a','semantic',args=dict(system='s',user='u',params={'weight':99}),
                      cost={'units':1})
        result=self.rt.scheduler.step_jobs(1)[0]
        self.assertEqual(result['status'],'failed')
        self.assertEqual(self.calls,[])
        self.assertEqual(self.rt.scheduler.cells['a'].params,{})

    def test_model_gate_also_blocks_a_peer_cell_route(self):
        self.a.handlers['peer-consult']=self.cap.activity_handler()
        self.model_job()
        self.a.submit('peer','b','peer-consult',args={'system':'data only','user':'observations'},cost={'units':1})
        self.cap.disable()
        results=self.rt.scheduler.step_jobs(2)
        self.assertTrue(all(r['status']=='failed' for r in results))
        self.assertEqual(self.calls,[])
        self.assertEqual(self.rt.store.find('semantic-attempt'),[])
        self.assertEqual(self.rt.store.get('budget',self.rt.budget_id)['spent']['semantic_calls'],0)

    def test_physical_crash_settles_linked_holds_and_disabled_restore_does_not_call_model(self):
        for phase in ('during-inference','after-commit'):
            with self.subTest(phase=phase):
                with tempfile.TemporaryDirectory(prefix='semantic-activity-cut-') as directory:
                    path=Path(directory)/'runtime.db'
                    parent=Runtime(path,capacity=dict(units=10,semantic_calls=1,prompt_tokens=8192,output_tokens=128))
                    try:
                        for name in ('a','b'): parent.scheduler.add_cell(Cell(name,1))
                        cap=SemanticProposer(parent,lambda request:self.fail('parent invoked model'),PIN,
                            target='research',access=lambda:False,max_output_tokens=128)
                        activities=parent.open_activities({'semantic':cap.activity_handler()},concurrent=True,
                            workers=2,read_only=('semantic','inspect'))
                        activities.intention('purpose',purpose='physical cut',resolution='terminal')
                        activities.activity('activity','purpose')
                        activities.bind('binding','activity','a')
                        activities.submit('model-job','binding','semantic',args={'system':'data only','user':'observations'},
                                          cost={'units':1})
                        budget=parent.budget_id
                    finally: parent.close()
                    child=subprocess.run([sys.executable,'-m','tests.semantic_activity_crash_worker',
                        str(path),budget,phase],cwd=Path(__file__).resolve().parents[1],
                        capture_output=True,text=True,timeout=30)
                    self.assertEqual(child.returncode,91,child.stderr)
                    restored=Runtime(path,resume_budget_id=budget)
                    try:
                        for name in ('a','b'): restored.scheduler.add_cell(Cell(name,1))
                        disabled=SemanticProposer(restored,lambda request:self.fail('recovery invoked model'),PIN,
                            target='research',access=lambda:False,max_output_tokens=128)
                        activities=restored.open_activities({'semantic':disabled.activity_handler()},concurrent=True,
                            workers=2,read_only=('semantic','inspect'))
                        activities.reconcile()
                        activities.reconcile()
                        expected='unknown' if phase=='during-inference' else 'completed'
                        self.assertEqual(activities._get('job','model-job')['status'],expected)
                        self.assertEqual(restored.scheduler.step_jobs(2),[])
                        self.assertEqual(restored.budgets.holding_counts()['live'],0)
                        self.assertEqual(restored.store.get('budget',budget)['spent'],
                            dict(units=1,semantic_calls=1,prompt_tokens=8192,output_tokens=128))
                        self.assertTrue(restored.budgets.audit(budget)['balanced'])
                    finally: restored.close()


if __name__=='__main__': unittest.main()
