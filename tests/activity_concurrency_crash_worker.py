"""Physical concurrent-activity cuts; tested exits deliberately skip cleanup."""
import os
import sys
import threading

from brainos.app.runtime import Runtime
from brainos.ecology.cell import Cell


def main():
    path,budget,phase=sys.argv[1:]
    runtime=Runtime(path,resume_budget_id=budget,clock=lambda:0)
    for name in ('a','b'):
        runtime.scheduler.add_cell(Cell(name,1,params={'weight':1}))
    barrier=threading.Barrier(2)
    def read(context):
        with runtime.store.transaction():
            runtime.store.event('concurrent-handler-started',job=context['job_id'])
        barrier.wait(timeout=10)
        if phase=='during-work': os._exit(91)
        return dict(value='done',working_state={'done':True})
    activities=runtime.open_activities({'read':read},concurrent=True,workers=2,
        cell_capacity=2,read_only=('slow','read','join'))
    for name in ('a','b'): activities.attach(name)
    result=runtime.scheduler.step_jobs(2)
    if not all(row['status']=='completed' for row in result):
        raise RuntimeError('unexpected crash-worker outcome')
    os._exit(91)


if __name__=='__main__': main()
