"""Isolated, deterministic topology comparison evidence (no live-state mutation).

Run: py tools/topology_comparison.py --output results/topology-comparison.json
Uses synthetic compositional tasks, never sealed qualification evidence.
"""
import argparse
import hashlib
import json
import random
import sys
import tempfile
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from brainos.app.runtime import Runtime
from brainos.ecology.forest_development import ForestDevelopment
from brainos.ecology.seasons import Seasons


def run_case(width, tasks, seed):
    with tempfile.TemporaryDirectory(prefix='brainos-topology-') as directory:
        runtime = Runtime(str(Path(directory)/'trial.db'), capacity={'ticks': 100})
        try:
            forest, bid = runtime.open_forest(n_nets=2, hidden=width,
                capacity={'flops': 5000000}, seed=seed, seasons=Seasons())
            def data(key, tag, n, window):
                identity = f'{seed}/{key}/{tag}/{window}'.encode()
                rng = random.Random(int.from_bytes(hashlib.sha256(identity).digest()[:8], 'big'))
                samples = []
                for _ in range(n):
                    x = [rng.uniform(-1., 1.) for _ in range(4)]
                    y = x[0]*x[1] + .4*x[2]*x[3]
                    samples.append((x, y if key == 'composition' else -y))
                return samples
            development = ForestDevelopment(forest, runtime, data, topology=True,
                comparative=True, integrated=True, persist=1, probe_n=12, train_n=12,
                arm_flops=40000, budget_fraction=.5, max_window_flops=1000000)
            owners = {key: ['n0'] for key in ['composition', 'opposite'][:tasks]}
            windows = []
            for window in range(3):
                report = development.step(window, owners)
                owners = report['owners']
                windows.append(report)
                if (report.get('entry') or {}).get('comparison'):
                    break
            return dict(seed=seed, starting_width=width, responsibilities=tasks,
                environment='synthetic compositional fixture; no pretraining',
                policy=development.comparison_policy(), windows=windows,
                final_architectures={n.id: n.architecture() for n in forest.nets},
                balanced=runtime.budgets.audit(bid)['balanced'],
                scientific_qualification=False)
        finally:
            runtime.store.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=3)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('--seeds must be positive')
    result = dict(schema=1, created_at=datetime.now(timezone.utc).isoformat(),
        source_identity={name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
            ['src/brainos/ecology/nets.py', 'src/brainos/ecology/forest_development.py',
             'src/brainos/ecology/organization.py', 'src/brainos/cognition/development.py',
             'tools/topology_comparison.py']}, comparison='equal native acquisition ceilings, independent confirmation',
        cases=[run_case(width, tasks, seed) for width, tasks in [(12, 1), (134, 1), (12, 2)]
               for seed in range(args.seeds)])
    for case in result['cases']:
        assert case['balanced']
        for window in case['windows']:
            for arm in (window.get('entry') or {}).get('opportunities', []):
                if 'ceiling_flops' in arm:
                    assert arm['actual_flops'] <= arm['ceiling_flops']
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    comparisons = [w for c in result['cases'] for w in c['windows']
                   if (w.get('entry') or {}).get('comparison')]
    print(json.dumps(dict(cases=len(result['cases']), comparisons=len(comparisons),
        structural_adoptions=sum((w['entry'].get('kept') or ['continue'])[0] != 'continue'
                                 for w in comparisons), balanced=True, output=str(args.output))))


if __name__ == '__main__':
    main()
