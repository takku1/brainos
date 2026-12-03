"""Opt-in bounded dispatch: overlap, capacity, lifecycle and recovery races."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import subprocess
import sys
import unittest
from unittest.mock import patch

from brainos.app.runtime import Runtime
from brainos.cognition.activities import Activities
from brainos.ecology.cell import Cell
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed_job


class Cut(BaseException):
    pass


class ActivityConcurrencyTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='activity-concurrency-')
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'runtime.db'
        self.now=0
        self.rt=Runtime(self.path,capacity={'units':100},clock=lambda:self.now)
        self.addCleanup(lambda:self.rt.close())
        for name in ('a','b','c'):
            self.rt.scheduler.add_cell(Cell(name,1,params={'weight':1}))
        self.started,self.release=threading.Event(),threading.Event()
        self.addCleanup(self.release.set)
        self.calls=[]
        def slow(context):
            self.calls.append(context['job_id'])
            self.started.set()
            if not self.release.wait(5): raise RuntimeError('test release timed out')
            return dict(value='slow',working_state={'seen':True})
        self.handlers={'slow':slow,'read':lambda c:dict(value=c['params']['weight']),
                       'write':slow,'join':lambda c:dict(value=dict(c['evidence']))}
        self.a=self.rt.open_activities(self.handlers,concurrent=True,workers=2,
            cell_capacity=2,read_only=('slow','read','join'))
        self.a.intention('purpose',purpose='bounded parallel research',resolution='qualified outcomes')

    def bind(self,name,cell,activity=None):
        activity=activity or name
        if not self.rt.store.find('activity-activity',id=activity):
            self.a.activity(activity,'purpose')
        self.a.bind(name,activity,cell)

    def submit(self,key,binding,operation='read',**kwargs):
        return self.a.submit(key,binding,operation,cost={'units':1},**kwargs)

    def spent(self,value):
        self.assertEqual(self.rt.store.get('budget',self.rt.budget_id)['spent']['units'],value)
        self.assertTrue(self.rt.budgets.audit(self.rt.budget_id)['balanced'])

    def overlap(self,*,joint=False,same_cell=False):
        self.bind('first','a','joint' if joint else None)
        self.bind('second','a' if same_cell else 'b','joint' if joint else None)
        self.submit('slow','first','slow')
        self.submit('fast','second')
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            second=pool.submit(self.a.execute,'fast')
            try:
                early=second.result(timeout=2)
                self.assertEqual(early['status'],'completed')
                self.assertFalse(pending.done())
            finally:
                self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'completed')
        self.spent(2)

    def test_independent_activities_complete_without_waiting_for_another_cell(self):
        self.overlap()

    def test_different_cells_in_one_activity_both_promote_and_finish_the_activity(self):
        self.overlap(joint=True)
        self.assertEqual(self.a._get('activity','joint')['status'],'terminal')
        self.assertEqual(self.a._get('activity','joint')['reason'],'completed')

    def test_read_only_bindings_can_share_declared_cell_capacity(self):
        self.overlap(same_cell=True)

    def test_parameter_writer_excludes_other_bindings_and_preserves_new_competence(self):
        def write(context):
            self.started.set()
            if not self.release.wait(5): raise RuntimeError('test release timed out')
            return dict(value='updated',params={'weight':2})
        self.a.handlers['write']=write
        self.bind('writer','a')
        self.bind('reader','a')
        self.submit('write','writer','write')
        self.submit('read','reader')
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'write')
            self.assertTrue(self.started.wait(5))
            try:
                deferred=self.a.execute('read')
                self.assertEqual(deferred['status'],'ready')
                self.assertEqual(self.rt.store.count('governed-job'),1)
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'completed')
        self.assertEqual(self.a.execute('read')['result']['value'],2)
        self.spent(2)

    def test_same_binding_and_duplicate_dispatch_do_not_double_execute(self):
        self.bind('binding','a')
        self.submit('first','binding','slow')
        self.submit('next','binding')
        other=Activities(self.rt,self.handlers,concurrent=True,workers=2,
            cell_capacity=2,read_only=('slow','read','join'))
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'first')
            self.assertTrue(self.started.wait(5))
            try:
                self.assertEqual(other.execute('first')['status'],'running')
                self.assertEqual(other.execute('next')['status'],'ready')
                self.assertEqual(self.calls,['first'])
            finally: self.release.set()
            result=pending.result(timeout=5)
        self.assertEqual(other.execute('first'),result)
        self.assertEqual(other.execute('next')['status'],'completed')
        self.spent(2)

    def test_scheduler_reconcile_does_not_misclassify_live_work_as_a_crash(self):
        self.bind('first','a')
        self.bind('second','b')
        self.submit('slow','first','slow')
        self.submit('fast','second')
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            try:
                self.a.reconcile()
                self.assertEqual(self.a._get('job','slow')['status'],'running')
                self.assertEqual(self.rt.scheduler.step_jobs(1)[0]['id'],'fast')
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'completed')
        self.spent(2)

    def test_explicit_fencing_is_terminal_and_cannot_reclaim_a_live_handler(self):
        self.bind('binding','a')
        self.submit('slow','binding','slow')
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            try:
                self.a.reconcile(fence_active=True)
                self.assertEqual(self.a._get('job','slow')['status'],'unknown')
                with self.assertRaises(Refused): self.a.reclaim('binding')
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'unknown')
        self.a.reclaim('binding')
        self.spent(1)

    def test_suspension_and_resume_fence_the_old_generation(self):
        self.bind('binding','a')
        self.submit('slow','binding','slow')
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            try:
                self.a.transition('binding','suspend')
                self.a.transition('binding','resume')
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'failed')
        self.assertEqual(self.a._get('binding','binding')['working_state'],{})
        self.spent(1)

    def test_read_only_declaration_cannot_promote_changed_parameters(self):
        self.a.handlers['read']=lambda c:dict(value='wrong',params={'weight':9})
        self.bind('binding','a')
        self.submit('read','binding')
        self.assertEqual(self.a.execute('read')['status'],'failed')
        self.assertEqual(self.rt.scheduler.cells['a'].params,{'weight':1})
        self.spent(1)

    def test_replacing_a_handler_cannot_publish_an_old_result_under_the_new_handler(self):
        self.bind('binding','a')
        self.submit('slow','binding','slow')
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            try: self.a.handlers['slow']=lambda c:dict(value='new handler')
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'failed')
        self.assertEqual(self.a._get('binding','binding')['working_state'],{})
        self.spent(1)

    def test_detach_during_work_fences_promotion_without_erasing_cost(self):
        self.bind('binding','a')
        self.submit('slow','binding','slow')
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            try: self.rt.scheduler.detach('a')
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'failed')
        self.assertEqual(self.a._get('binding','binding')['working_state'],{})
        self.spent(1)

    def test_dependency_join_is_not_duplicated_and_scheduler_uses_parallel_waves(self):
        barrier=threading.Barrier(2)
        def read(context):
            barrier.wait(timeout=5)
            return dict(value=context['job_id'])
        self.a.handlers['read']=read
        for name in ('a','b','c'): self.bind(name,name,'joint')
        self.submit('a','a')
        self.submit('b','b')
        self.submit('join','c','join',depends=('a','b'))
        result=self.rt.scheduler.step_jobs(3)
        self.assertEqual([r['id'] for r in result],['a','b','join'])
        self.assertTrue(all(r['status']=='completed' for r in result))
        self.assertEqual(result[-1]['result']['value'],{'a':'a','b':'b'})
        self.spent(3)

    def test_unfunded_job_does_no_work_and_other_cells_continue(self):
        self.bind('first','a')
        self.bind('second','b')
        self.a.submit('unfunded','first','slow',cost={'units':101})
        self.submit('funded','second')
        result=self.rt.scheduler.step_jobs(2)
        self.assertEqual([r['status'] for r in result],['blocked','completed'])
        self.assertEqual(self.calls,[])
        self.spent(1)

    def test_periodic_ticks_skip_a_leased_cell_and_keep_its_original_deadline(self):
        self.bind('binding','a')
        self.submit('slow','binding','slow')
        self.now=1
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.a.execute,'slow')
            self.assertTrue(self.started.wait(5))
            try:
                ran=self.rt.scheduler.step(slots=2,cost_per_tick={'units':1})
                self.assertNotIn('a',ran)
                self.assertEqual(self.rt.scheduler.cells['a'].ticks,0)
                self.assertEqual(next(d for d,_,cid in self.rt.scheduler._heap if cid=='a'),1)
            finally: self.release.set()
            self.assertEqual(pending.result(timeout=5)['status'],'completed')
        self.assertIn('a',self.rt.scheduler.step(slots=3,cost_per_tick={'units':1}))
        self.assertEqual(self.rt.scheduler.cells['a'].ticks,1)
        self.spent(4)  # one job and each of three due native cells exactly once

    def test_interruption_before_frontend_transition_is_unknown_not_reexecuted(self):
        self.bind('binding','a')
        self.submit('read','binding')
        def interrupted(runtime,key,**kwargs):
            kwargs['do']=lambda:(_ for _ in ()).throw(Cut())
            return governed_job(runtime,key,**kwargs)
        with patch('brainos.cognition.activities.governed_job',interrupted):
            with self.assertRaises(Cut): self.a.execute('read')
        self.a.reconcile()
        self.assertEqual(self.a._get('job','read')['status'],'unknown')
        self.assertEqual(self.rt.scheduler.step_jobs(2),[])
        self.spent(1)

    def test_execution_profile_is_durable_and_mismatched_restart_refuses(self):
        self.bind('binding','a')
        self.submit('read','binding')
        self.assertEqual(self.a.execute('read')['status'],'completed')
        budget=self.rt.budget_id
        self.rt.close()
        self.rt=Runtime(self.path,resume_budget_id=budget,clock=lambda:self.now)
        self.rt.scheduler.add_cell(Cell('a',1,params={'weight':1}))
        with self.assertRaises(Refused): self.rt.open_activities(self.handlers)
        with self.assertRaises(Refused):
            self.rt.open_activities(self.handlers,concurrent=True,workers=3,cell_capacity=2,
                                   read_only=('slow','read','join'))
        self.a=self.rt.open_activities(self.handlers,concurrent=True,workers=2,cell_capacity=2,
                                      read_only=('slow','read','join'))
        self.a.attach('a')
        self.assertEqual(self.a.execute('read')['status'],'completed')
        self.assertEqual(len(self.rt.store.find('budget')),1)
        self.spent(1)

    def test_worker_limit_bounds_scheduler_waves(self):
        guard=threading.Lock()
        started_two=threading.Event()
        release=threading.Event()
        state={'active':0,'peak':0,'calls':[]}
        def read(context):
            with guard:
                state['active']+=1
                state['peak']=max(state['peak'],state['active'])
                state['calls'].append(context['job_id'])
                if state['active']==2: started_two.set()
            try:
                if not release.wait(5): raise RuntimeError('test release timed out')
                return dict(value=context['job_id'])
            finally:
                with guard: state['active']-=1
        self.a.handlers['read']=read
        for name in ('a','b','c'):
            self.bind(name,name)
            self.submit(name,name)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.rt.scheduler.step_jobs,3)
            self.assertTrue(started_two.wait(5))
            try:
                self.assertEqual(len(state['calls']),2)
                self.assertEqual(self.rt.scheduler.step_jobs(3),[])  # no second dispatcher pool
            finally: release.set()
            result=pending.result(timeout=5)
        self.assertEqual(state['peak'],2)
        self.assertEqual([row['id'] for row in result],['a','b','c'])
        self.spent(3)

    def test_read_only_cell_capacity_cannot_be_exceeded(self):
        barrier=threading.Barrier(3)
        release=threading.Event()
        def slow(context):
            barrier.wait(timeout=5)
            if not release.wait(5): raise RuntimeError('test release timed out')
            return dict(value=context['job_id'])
        self.a.handlers['slow']=slow
        for name in ('first','second','third'):
            self.bind(name,'a')
            self.submit(name,name,'slow' if name!='third' else 'read')
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(self.a.execute,name) for name in ('first','second')]
            barrier.wait(timeout=5)
            try:
                self.assertEqual(self.a.execute('third')['status'],'ready')
                self.assertEqual(self.rt.store.count('governed-job'),2)
            finally: release.set()
            self.assertTrue(all(f.result(timeout=5)['status']=='completed' for f in futures))
        self.assertEqual(self.a.execute('third')['status'],'completed')
        self.spent(3)

    def test_profile_activation_refuses_unresolved_legacy_work(self):
        with tempfile.TemporaryDirectory(prefix='activity-legacy-profile-') as directory:
            runtime=Runtime(Path(directory)/'legacy.db',capacity={'units':10})
            try:
                runtime.scheduler.add_cell(Cell('legacy',1))
                legacy=runtime.open_activities({'read':lambda c:dict(value=1)})
                legacy.intention('purpose',purpose='legacy',resolution='done')
                legacy.activity('activity','purpose')
                legacy.bind('binding','activity','legacy')
                legacy.submit('pending','binding','read',cost={'units':1})
                with self.assertRaisesRegex(Refused,'unresolved'):
                    Activities(runtime,{},concurrent=True)
                self.assertEqual(runtime.store.find('activity-execution-profile'),[])
            finally: runtime.close()

    def test_abrupt_process_death_reconciles_both_attempts_without_reexecution(self):
        for phase in ('during-work','after-commit'):
            with self.subTest(phase=phase):
                self.rt.close()
                path=Path(self.tmp.name)/(phase+'.db')
                self.rt=Runtime(path,capacity={'units':100},clock=lambda:0)
                for name in ('a','b'): self.rt.scheduler.add_cell(Cell(name,1,params={'weight':1}))
                self.a=self.rt.open_activities(self.handlers,concurrent=True,workers=2,
                    cell_capacity=2,read_only=('slow','read','join'))
                self.a.intention('purpose',purpose='physical cut',resolution='both terminal')
                for name in ('a','b'):
                    self.bind(name,name,'joint')
                    self.submit(name,name)
                budget=self.rt.budget_id
                self.rt.close()
                child=subprocess.run([sys.executable,'-m','tests.activity_concurrency_crash_worker',
                    str(path),budget,phase],cwd=Path(__file__).resolve().parents[1],
                    capture_output=True,text=True,timeout=30)
                self.assertEqual(child.returncode,91,child.stderr)
                self.rt=Runtime(path,resume_budget_id=budget,clock=lambda:0)
                for name in ('a','b'): self.rt.scheduler.add_cell(Cell(name,1,params={'weight':1}))
                self.a=self.rt.open_activities(self.handlers,concurrent=True,workers=2,
                    cell_capacity=2,read_only=('slow','read','join'))
                self.a.reconcile()
                self.a.reconcile()
                status='unknown' if phase=='during-work' else 'completed'
                self.assertEqual([self.a._get('job',name)['status'] for name in ('a','b')],[status,status])
                self.assertEqual(self.rt.scheduler.step_jobs(4),[])
                self.assertEqual(self.rt.budgets.holding_counts()['live'],0)
                for name in ('a','b'):
                    self.a.attach(name)
                    self.assertEqual(self.rt.scheduler.cells[name].params,{'weight':1})
                self.spent(2)

    def test_kernel_failure_before_frontend_update_recovers_for_both_profiles(self):
        for concurrent in (False,True):
            with self.subTest(concurrent=concurrent):
                runtime=Runtime(Path(self.tmp.name)/f'failure-window-{concurrent}.db',capacity={'units':10})
                try:
                    runtime.scheduler.add_cell(Cell('worker',1))
                    def fail(context): raise ValueError('failed operation')
                    activities=runtime.open_activities({'fail':fail},concurrent=concurrent)
                    activities.intention('purpose',purpose='failure recovery',resolution='terminal')
                    activities.activity('activity','purpose')
                    activities.bind('binding','activity','worker')
                    activities.submit('job','binding','fail',cost={'units':3})
                    put=activities._put
                    def cut(kind,record):
                        if kind=='job' and record['status']=='failed': raise Cut()
                        return put(kind,record)
                    with patch.object(activities,'_put',cut):
                        with self.assertRaises(Cut): activities.execute('job')
                    self.assertEqual(runtime.store.get('governed-job','job')['status'],'failed')
                    self.assertEqual(activities._get('job','job')['status'],'running')
                    activities.reconcile()
                    self.assertEqual(activities._get('job','job')['status'],'failed')
                    self.assertEqual(runtime.budgets.holding_counts()['live'],0)
                    self.assertEqual(runtime.store.get('budget',runtime.budget_id)['spent']['units'],3)
                finally: runtime.close()


if __name__=='__main__': unittest.main()
