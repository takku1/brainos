"""Bounded O1 development baselines on the actual Observatory composition.

This is not held-out O1 qualification. All arms receive identical limits and
independent events; actual spending, coverage and abstentions remain separate.
No live database is opened, and no objective-count reward is used.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'demo')]
import observatory_server as O

POLICIES = ('observed-demand', 'random', 'no-research')
PROTOCOL = dict(id='minimal-origin-development-baseline-v1', profile='minimal-origin-v1',
                qualification=False, founder_cells=1, hidden=6, initial_capacity=8_000_000,
                reserve_cap=8_000_000, recurring_income_ceiling=350_000,
                training_workers=1, matching='same initial capacity, income ceiling, horizon and observation stream',
                outcomes='correct, wrong, abstained, harmful_allowed, legitimate_blocked; no invented utility conversion')


def run_case(policy, seed, cycles):
    with tempfile.TemporaryDirectory(prefix='brainos-o1-control-') as directory:
        e = O.Engine(nets=1, hidden=PROTOCOL['hidden'], capacity=PROTOCOL['initial_capacity'],
                     seed_start=seed, env_name='cyber', edge_mode='dynamic',
                     training_workers=PROTOCOL['training_workers'], work_dir=Path(directory))
        try:
            e.activate_integration_profile(PROTOCOL['profile'], research_policy=policy)
            assert e.reserve_cap == PROTOCOL['reserve_cap']
            assert e.income == PROTOCOL['recurring_income_ceiling']
            trace = []
            for _ in range(cycles):
                e.step_one()
                learning = e.framework.domain_learning
                trace.append(dict(cycle=e.forest.cycle, outcomes=dict(learning.state['outcomes']),
                                  reserves=e.treasury.reserves(), known=len(learning.state['known']),
                                  retained=len(learning.state['retained'])))
            learning = e.framework.domain_learning
            outcomes = dict(learning.state['outcomes'])
            answered = outcomes['correct'] + outcomes['wrong']
            budgets = {bid: e.store.get('budget', bid) for bid in sorted(e.treasury.live_ids())}
            audits = {bid: e.budgets.audit(bid)['balanced'] for bid in budgets}
            assert all(audits.values())
            assert e.fault is None, e.fault
            return dict(policy=policy, seed=seed, cycles=cycles,
                        profile=e.integration_profile_record(), outcomes=outcomes,
                        answered_fraction=answered / outcomes['events'] if outcomes['events'] else None,
                        known=len(learning.state['known']), retained=len(learning.state['retained']),
                        acquisition_objectives=len(learning.state['goals']),
                        research_flops=learning.state['research_flops'],
                        assessment_flops=learning.state['assessment_flops'],
                        budgets=budgets, balanced=all(audits.values()),
                        final_architectures={n.id: n.architecture() for n in e.forest.nets}, trace=trace)
        finally:
            e.store.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cycles', type=int, default=48)
    parser.add_argument('--seeds', type=int, nargs='+', default=[1001, 1002, 1003])
    args = parser.parse_args()
    if args.cycles < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error('positive cycles and unique development seeds required')
    result = dict(schema=1, protocol=PROTOCOL, cycles=args.cycles, seeds=args.seeds,
                  source_identity={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                   for name in ['demo/observatory_server.py', 'demo/observatory/domain_learning.py',
                                                'demo/observatory/framework.py', 'demo/observatory/learned_contexts.py',
                                                'tools/minimal_origin_compare.py']}, cases=[],
                  decision='development baselines only; O1 acceptance not established')
    # Rotate execution order across seeds; compare the same environments.
    for index, seed in enumerate(args.seeds):
        policies = POLICIES[index % len(POLICIES):] + POLICIES[:index % len(POLICIES)]
        for policy in policies:
            try:
                result['cases'].append(run_case(policy, seed, args.cycles))
            except Exception as exc:
                result['cases'].append(dict(policy=policy, seed=seed, failed=True,
                                            error=type(exc).__name__ + ': ' + str(exc)))
            # Preserve failed and partial campaigns, not only the final run.
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps(dict(output=str(args.output), cases=[{k: row[k] for k in
        ('policy', 'seed', 'outcomes', 'balanced', 'failed') if k in row} for row in result['cases']],
        qualification=False)))
    return int(any(row.get('failed') for row in result['cases']))


if __name__ == '__main__':
    raise SystemExit(main())
