"""S6 raw/schema control: rebuild the estate from its declared schema.

Reads only the governed ``schema`` and ``catalog`` observations every arm may
use, replays the declared DDL and visible rows in an in-memory SQLite and
answers each case by attempting the insert. No probes, no model, no grammar.
If this control is perfect, the environment's relationship is declared, not
hidden, and cannot test acquisition (doc 143, scientific gate).

Usage: python tools/s6_schema_control.py [seed]
"""
from itertools import product
from pathlib import Path
import os
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

CASES = [list(v) for v in product((None, -5, 1, 2, 3, 10, 20, 30, 99), repeat=2)]


def schema_control(composition):
    from demo.relational_development import observe
    store = composition["runtime"].store
    schema = store.get("instrument-receipt", observe(composition, "schema", "control-schema"))["result"]["data"]
    catalog = store.get("instrument-receipt", observe(composition, "catalog", "control-catalog"))["result"]["data"]
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys=%d" % schema["foreign_keys"])
    for sql in schema["ddl"]:
        db.execute(sql)
    for entity in catalog["entities"]:
        if entity["rows"]:
            db.executemany('INSERT INTO "%s" VALUES (?,?)' % entity["name"], entity["rows"])
    target = catalog["write_targets"][0]

    def predict(values):
        db.execute("SAVEPOINT p")
        try:
            db.execute('INSERT INTO "%s" VALUES (?,?)' % target, values)
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            db.execute("ROLLBACK TO p")
            db.execute("RELEASE p")
    return predict


def main(seed=11):
    from demo.relational_development import open_slice
    from demo.unfamiliar_estate import SQLiteEstate
    for mechanism in sorted(SQLiteEstate.MECHANISMS):
        c = open_slice(os.path.join(tempfile.mkdtemp(), "r.db"), seed, mechanism=mechanism)
        rt = c["runtime"]
        try:
            predict = schema_control(c)
            errors = sum(predict(v) != c["estate"].oracle(v) for v in CASES)
            spent = rt.store.get("budget", rt.budget_id)["spent"].get("flops", 0)
            print("%-16s errors %d/%d probes 0 spent %d" % (mechanism, errors, len(CASES), spent))
        finally:
            rt.close()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 11)
