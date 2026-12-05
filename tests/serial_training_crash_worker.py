"""Child process for durable serial-admission fault injection."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]
from brainos.app.runtime import Runtime  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.seasons import Seasons  # noqa: E402

directory = Path(sys.argv[1])
runtime = Runtime(directory / 'store.db', capacity={'ticks': 100})
measurement = runtime.budgets.create('operator', {'flops': 10000})
forest, budget = runtime.open_forest(n_nets=1, arm='F0', edge_mode='none',
    capacity={'flops': 1000000}, measure_bid=measurement)
train, probe = Seasons(n_train=16).train_block('stationary', 1001)
(directory / 'ids.json').write_text(json.dumps(dict(runtime=runtime.budget_id, training=budget,
    cost=forest.epochs * len(train) * forest.nets[0].n_params())), encoding='utf-8')
original = TinyNet.train


def die_after_compute(net, *args, **kwargs):
    original(net, *args, **kwargs)
    os._exit(41)


TinyNet.train = die_after_compute
forest.run_custom_cycle(train, probe, trainees=['n0'])
raise SystemExit('crash hook did not execute')
