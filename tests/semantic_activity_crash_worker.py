"""Crash an activity with a nested governed semantic call; fake inference only."""
import os
import sys

from brainos.app.runtime import Runtime
from brainos.capabilities.semantic import SemanticProposer
from brainos.ecology.cell import Cell
from tests.test_semantic_proposer import PIN,reply


def main():
    path,budget,phase=sys.argv[1:]
    runtime=Runtime(path,resume_budget_id=budget)
    for name in ('a','b'): runtime.scheduler.add_cell(Cell(name,1))
    def transport(request):
        if phase=='during-inference': os._exit(91)
        return reply()
    proposer=SemanticProposer(runtime,transport,PIN,target='research',access=lambda:True,
                              max_output_tokens=128)
    activities=runtime.open_activities({'semantic':proposer.activity_handler()},
        concurrent=True,workers=2,read_only=('semantic','inspect'))
    activities.attach('a')  # only this cell has a durable activity binding
    result=runtime.scheduler.step_jobs(1)
    if result[0]['status']!='completed': raise RuntimeError('worker did not commit')
    os._exit(91)


if __name__=='__main__': main()
