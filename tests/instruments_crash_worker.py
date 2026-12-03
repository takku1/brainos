"""Abrupt S5 cuts; deliberately no Python cleanup on the tested exit path."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from tests.test_instruments import configurations


def main():
    path, budget, phase = sys.argv[1:]
    runtime=Runtime(path,resume_budget_id=budget,clock=lambda:1000)
    instrument=Instruments(runtime,configurations(),target='logs',cycle=lambda:0)
    def observe(*args):
        with runtime.store.transaction():
            runtime.store.event('instrument-crash-observation-start')
        if phase=='during-observation':
            os._exit(91)
        return 'durable observation'
    instrument.observe('crash',{},observe)
    os._exit(91)


if __name__=='__main__':
    main()
