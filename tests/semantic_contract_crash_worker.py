"""Abrupt-exit worker for temporary Semantic Contracts databases; no live-system access."""
import argparse
import json
import os
from pathlib import Path

from tests.semantic_contract_lifecycle import LifecycleLab
from tests.test_semantic_contract_lifecycle import Endpoint
from brainos.app.runtime import Runtime


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--stage', required=True, choices=[
        'after-reserve', 'after-charge', 'after-internal-mutation',
        'after-external-effect', 'after-commit'])
    args = parser.parse_args()
    config = json.loads((args.root/'bootstrap.json').read_text())
    now = config['now']
    rt = Runtime(args.root/'receiver.db', resume_budget_id=config['budget'], clock=lambda: now)
    endpoint = Endpoint(args.root/'endpoint.db', lambda: now)
    def crash(stage):
        if stage == args.stage:
            os._exit(91)  # No Python cleanup, context exit or Store.close.
    lab = LifecycleLab(rt, clock=lambda: now, routes={'review': config['route']},
                       endpoints={'endpoint': endpoint}, hook=crash)
    rec = lab.receive(config['request'], authenticated_sender='cell-a')
    lab.commit(rec['key'])
    endpoint.store.close()
    rt.close()
    raise RuntimeError('requested crash boundary was not reached')


if __name__ == '__main__':
    main()
