"""Compare current serial training with two methods from a pinned Git revision.

Only the baseline methods are substituted; all other code/configuration is
identical. No checkout, live Store or frozen artifact is modified.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]
import observatory_server as O  # noqa: E402
import brainos.ecology.forest as F  # noqa: E402


def baseline_methods(revision):
    source = subprocess.check_output(
        ['git', 'show', f'{revision}:src/brainos/ecology/forest.py'], cwd=ROOT, text=True)
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Forest')
    methods = [node for node in cls.body if isinstance(node, ast.FunctionDef)
               and node.name in {'_train_slot', '_train_sequential'}]
    if len(methods) != 2:
        raise ValueError('baseline must contain both serial training methods')
    namespace = vars(F).copy()
    exec(compile(ast.Module(body=methods, type_ignores=[]), '<pinned serial baseline>', 'exec'), namespace)
    return {node.name: namespace[node.name] for node in methods}, hashlib.sha256(source.encode()).hexdigest()


def run(cycles):
    with tempfile.TemporaryDirectory(prefix='serial-parity-') as directory:
        engine = O.Engine(nets=1, env_name='cyber', edge_mode='dynamic',
                          training_workers=1, work_dir=directory)
        records = []
        started = time.perf_counter()
        try:
            for _ in range(cycles):
                snapshot = engine.step_one()
                records.append(dict(cycle=snapshot['cycle'], regime=snapshot['regime'],
                    models={net.id: net.snapshot() for net in engine.forest.nets},
                    edges={key: edge.snapshot() for key, edge in engine.forest.edges.items()},
                    burn=snapshot['resources']['burn'], reserves=snapshot['resources']['reserves'],
                    charged=snapshot['resources']['spend_truth']['charged_flops_train'],
                    balanced=snapshot['resources']['audit']['balanced']))
        finally:
            engine.store.close()
        return dict(seconds=time.perf_counter() - started, records=records,
                    digest=hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', default='768a84fb78ffbd8f31807df79b88c3aad0bd8f1b')
    parser.add_argument('--cycles', type=int, default=120)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.cycles <= 120:
        parser.error('cycles must be in [1,120]')
    methods, source_digest = baseline_methods(args.baseline)
    with patch.multiple(F.Forest, **methods):
        baseline = run(args.cycles)
    candidate = run(args.cycles)
    result = dict(baseline_revision=args.baseline, baseline_source_sha256=source_digest,
                  cycles=args.cycles, equal=baseline['records'] == candidate['records'],
                  baseline=baseline, candidate=candidate,
                  timing_scope='single pair; correctness comparison, not a speedup claim')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({key: result[key] for key in ('cycles', 'equal', 'timing_scope')}, indent=2))
    return 0 if result['equal'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
