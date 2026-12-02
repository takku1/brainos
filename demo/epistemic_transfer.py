"""Real SQLite/document/retention engineering pilot. No live estate mutation.

python demo/epistemic_transfer.py --source results/epistemic-transfer/foreignkeys.html \
    --out results/epistemic-transfer/report.json
Question templates, SQL actions and qualification cases are supplied scaffolding.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from brainos.app.runtime import Runtime
from brainos.capabilities.primitives import Primitive, PrimitiveExecutor
from brainos.kernel.contracts import Refused

SOURCE_URL = 'https://www.sqlite.org/foreignkeys.html'
ARMS = ('repeat-research', 'retained-relation', 'workflow-cache')


def probe(case, setting=None):
    """Actual SQL outcomes on a fresh isolated connection; no hidden success roll."""
    if type(case) is not int or case < 0 or setting not in (None, 'ON', 'OFF'):
        raise Refused('invalid laboratory probe')
    parent, child = f'entity_{case}', f'link_{case}'
    db = sqlite3.connect(':memory:')
    try:
        db.executescript(f'CREATE TABLE {parent}(id INTEGER PRIMARY KEY); '
                         f'CREATE TABLE {child}(ref INTEGER REFERENCES {parent}(id)); '
                         f'INSERT INTO {parent} VALUES(1);')
        if setting is not None:
            db.execute('PRAGMA foreign_keys = ' + setting)
        facts = db.execute(f'PRAGMA foreign_key_list({child})').fetchall()
        events = []
        for name, value in (('valid', 1), ('missing-parent', 999), ('null', None)):
            db.execute('SAVEPOINT observation')
            try:
                db.execute(f'INSERT INTO {child} VALUES(?)', (value,))
                events.append({'case': name, 'accepted': True})
            except sqlite3.IntegrityError:
                events.append({'case': name, 'accepted': False})
            finally:
                db.execute('ROLLBACK TO observation')
                db.execute('RELEASE observation')
        return dict(case=case, sqlite=sqlite3.sqlite_version,
                    schema=[parent, child], relations=len(facts),
                    setting=db.execute('PRAGMA foreign_keys').fetchone()[0], events=events)
    finally:
        db.close()


def qualified(observation):
    return observation['relations'] == 1 and observation['events'] == [
        {'case': 'valid', 'accepted': True},
        {'case': 'missing-parent', 'accepted': False},
        {'case': 'null', 'accepted': True}]


def run(source, arm, cases=5):
    if arm not in ARMS or type(cases) is not int or cases < 2:
        raise ValueError('known arm and at least two cases required')
    source = bytes(source)
    source_hash = hashlib.sha256(source).hexdigest()
    with tempfile.TemporaryDirectory(prefix='brainos-epistemic-') as tmp:
        rt = Runtime(str(Path(tmp) / 'runtime.db'), capacity={'units': 10000})
        memory = None
        rows, questions = [], []

        def research(args):
            # Extract data from a supplied document. Never execute source SQL.
            text = source.decode('utf-8')
            candidates = list(dict.fromkeys(re.findall(
                r'PRAGMA\s+foreign_keys\s*=\s*(ON|OFF)\s*;', text, re.I)))
            return dict(source_digest=source_hash, candidates=[c.upper() for c in candidates])

        def retain(args):
            rt.store.put('pilot-retained', 'workflow', args['artifact'])
            return {'digest': hashlib.sha256(json.dumps(args, sort_keys=True).encode()).hexdigest()}

        port = PrimitiveExecutor(rt, {
            'observe': Primitive(lambda a: probe(a['case']), 2),
            'research': Primitive(research, max(1, (len(source) + 4095) // 4096)),
            'trial': Primitive(lambda a: probe(a['case'], a['setting']), 3),
            'read-retained': Primitive(lambda a: rt.store.get('pilot-retained', 'workflow'), 1),
            'retain': Primitive(retain, 2),
        }, target='isolated-sqlite-laboratory')

        def perform(operation, **args):
            return port.perform(operation, **args)['observation']

        try:
            for case in range(cases):
                before = rt.store.get('budget', rt.budget_id)['spent'].get('units', 0)
                observation = perform('observe', case=case)
                question = None
                route = 'already-qualified'
                result = observation
                if not qualified(observation):
                    # This conditional question generator is engineered. The
                    # mismatch, rather than the runner's case index, triggers it.
                    question = 'Why is a declared relation not enforced, and which setting changes this?'
                    questions.append(dict(case=case, question=question,
                                          evidence_receipt=port.receipts[-1]['id']))
                    route = 'research'
                    if memory is not None:
                        artifact = perform('read-retained')
                        if (artifact['source_digest'] == source_hash
                                and artifact['sqlite'] == sqlite3.sqlite_version):
                            result = perform('trial', case=case, setting=artifact['setting'])
                            if qualified(result):
                                route = 'retained-and-requalified'
                    if route == 'research':
                        findings = perform('research')
                        for setting in findings['candidates']:
                            result = perform('trial', case=case, setting=setting)
                            if qualified(result):
                                break
                        if not qualified(result):
                            raise Refused('no locally qualified workflow; document is not proof')
                        if arm != 'repeat-research':
                            memory = dict(setting=setting, sqlite=sqlite3.sqlite_version,
                                          source_digest=source_hash,
                                          scope='single-column nullable SQL foreign key on fresh connection')
                            perform('retain', artifact=memory)
                after = rt.store.get('budget', rt.budget_id)['spent']['units']
                rows.append(dict(case=case, schema=observation['schema'], route=route,
                                 qualified=qualified(result), acquisition_units=after - before,
                                 question_generated=question is not None,
                                 before=observation, after=result))
            ledger = rt.store.get('budget', rt.budget_id)
            audit = rt.budgets.audit(rt.budget_id)
            return dict(arm=arm, source_digest=source_hash, cases=rows,
                        questions=questions, total_units=ledger['spent']['units'],
                        later_units=sum(r['acquisition_units'] for r in rows[1:]),
                        maintenance_basis='one read-retained charge per later case; no elapsed-time storage rent',
                        budget_balanced=audit['balanced'],
                        held=audit['detail']['units']['held'],
                        receipts=port.receipts)
        finally:
            rt.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source = args.source.read_bytes()
    rows = [run(source, arm) for arm in ARMS]
    report = dict(status='engineering pilot; no fresh qualification or open-world discovery claim',
                  source_url=SOURCE_URL, source_path=str(args.source),
                  source_digest=hashlib.sha256(source).hexdigest(),
                  source_bytes=len(source), sqlite=sqlite3.sqlite_version,
                  cost_basis='declared proxy units; all governed operations, not physical CPU cost',
                  rows=rows,
                  retention_advantage=rows[1]['total_units'] < rows[0]['total_units'],
                  abstraction_advantage_over_cache=rows[1]['total_units'] < rows[2]['total_units'])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'rows'}, indent=2))
    print(json.dumps([dict(arm=r['arm'], total_units=r['total_units'],
                           later_units=r['later_units'], qualified=all(c['qualified'] for c in r['cases']))
                      for r in rows], indent=2))


if __name__ == '__main__':
    main()
