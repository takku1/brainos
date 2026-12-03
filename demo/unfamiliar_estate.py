"""S6 execution substrate: an isolated SQLite estate, not a learner/controller.

Trusted setup generates opaque entities. Observations are actual database
queries; probes roll back; governed writes share the Runtime Store transaction.
No user/model SQL is accepted. No live estate is opened or migrated.
"""
from copy import deepcopy
import random
import re
import sqlite3

from brainos.kernel.contracts import Refused, digest, encode
from brainos.kernel.governance import governed_job


def _quote(name):
    if not isinstance(name,str) or re.fullmatch(r'e_[a-f0-9]{12}',name) is None:
        raise Refused('only trusted generated identifiers are SQL identifiers')
    return '"'+name+'"'


def _row(values):
    if (not isinstance(values,(list,tuple)) or len(values)!=2
            or any(value is not None and (type(value) is not int or not -2**31<=value<2**31)
                   for value in values)):
        raise Refused('two bounded integer/null values required')
    return list(values)


class SQLiteEstate:
    """Trusted fixture composition. Give learners governed capabilities only.

    The finite mechanism family is a test fixture, not an engine taxonomy or
    acquired knowledge. Raw catalog/schema access must be equal across arms.
    """
    MECHANISMS=frozenset({'none','single-reference','pair-reference','unique-pair','ordered-pair','even-sum'})

    def __init__(self,runtime,seed,*,mechanism='pair-reference',foreign_keys=True):
        if type(seed) is not int or mechanism not in self.MECHANISMS or type(foreign_keys) is not bool:
            raise Refused('trusted estate seed/mechanism/enforcement setup required')
        self.runtime,self.store=runtime,runtime.store
        rng=random.Random(seed)
        names=[]
        while len(names)<6:
            name='e_'+f'{rng.getrandbits(48):012x}'
            if name not in names:
                names.append(name)
        self.reference,self.target,self.left,self.right,self.first,self.second=names
        self.id=digest(dict(estate_seed=seed))
        self._mechanism,self._foreign_keys=mechanism,foreign_keys
        reference_sql=(f'CREATE TABLE {_quote(self.reference)} ('
            f'{_quote(self.first)} INTEGER, {_quote(self.second)} INTEGER, '
            f'PRIMARY KEY({_quote(self.first)}, {_quote(self.second)}), UNIQUE({_quote(self.first)}))')
        constraints={
            'none':'',
            'single-reference':f', FOREIGN KEY({_quote(self.left)}) REFERENCES {_quote(self.reference)}({_quote(self.first)})',
            'pair-reference':f', FOREIGN KEY({_quote(self.left)}, {_quote(self.right)}) REFERENCES {_quote(self.reference)}({_quote(self.first)}, {_quote(self.second)})',
            'unique-pair':f', UNIQUE({_quote(self.left)}, {_quote(self.right)})',
            'ordered-pair':f', CHECK({_quote(self.left)} <= {_quote(self.right)})',
            'even-sum':f', CHECK((({_quote(self.left)} + {_quote(self.right)}) % 2) = 0)'}
        target_sql=(f'CREATE TABLE {_quote(self.target)} ({_quote(self.left)} INTEGER, '
                    f'{_quote(self.right)} INTEGER{constraints[mechanism]})')
        definition=dict(id=self.id,seed=seed,principal=runtime.principal,budget=runtime.budget_id,
            ddl=[reference_sql,target_sql],foreign_keys=foreign_keys)
        with self.store.mutex:
            if self.store.db.in_transaction:
                raise Refused('configure SQLite enforcement outside a transaction')
            existing=self.store.find('s6-estate-definition')
            if existing and (len(existing)!=1 or encode(existing[0])!=encode(definition)):
                # Enforcement is connection-global. One estate owns it; a
                # refused constructor must not change another owner's setting.
                raise Refused('estate definition differs from durable owner')
            self.store.db.execute('PRAGMA foreign_keys='+('ON' if foreign_keys else 'OFF'))
            if self.store.db.execute('PRAGMA foreign_keys').fetchone()[0]!=int(foreign_keys):
                raise Refused('SQLite enforcement readback did not match setup')
            with self.store.transaction():
                if self.store.find('s6-estate-definition',id=self.id):
                    if encode(self.store.get('s6-estate-definition',self.id))!=encode(definition):
                        raise Refused('estate definition differs from durable owner')
                else:
                    for sql in definition['ddl']:
                        self.store.db.execute(sql)
                    self.store.db.executemany(f'INSERT INTO {_quote(self.reference)} VALUES (?,?)',[(1,10),(2,20),(3,30)])
                    self.store.put('s6-estate-definition',self.id,definition)
                    self.store.put('s6-estate-state',self.id,dict(id=self.id,revision=0))
                    self.store.event('s6-estate-created',estate=self.id,definition_digest=digest(definition))
        self._definition=definition

    @staticmethod
    def observation_definitions():
        return {name:dict(version='1',configure={'flops':1},observe={'flops':cost},
            maintenance={'flops':1},parameters={'view':name})
            for name,cost in (('catalog',1),('schema',2),('probe',4))}

    def _check(self,expected_revision=None):
        if encode(self.store.get('s6-estate-definition',self.id))!=encode(self._definition):
            raise Refused('estate definition changed')
        if self.store.db.execute('PRAGMA foreign_keys').fetchone()[0]!=int(self._foreign_keys):
            raise Refused('estate enforcement differs from captured configuration')
        state=self.store.get('s6-estate-state',self.id)
        if expected_revision is not None and state['revision']!=expected_revision:
            raise Refused('estate revision changed')
        return state

    def catalog(self):
        """Raw observable objects, not role labels or the hidden mechanism id."""
        with self.store.mutex:
            state=self._check()
            entities=[]
            for name,columns in ((self.reference,[self.first,self.second]),(self.target,[self.left,self.right])):
                rows=self.store.db.execute(f'SELECT * FROM {_quote(name)} ORDER BY rowid').fetchall()
                entities.append(dict(name=name,columns=columns,rows=[list(row) for row in rows]))
            return dict(estate=self.id,revision=state['revision'],entities=entities,
                        write_targets=[self.target])

    def read(self,definition,capture,inputs):
        """Trusted callback for existing Instruments.observe admission/receipts."""
        view=definition['parameters']['view']
        if view=='catalog':
            return self.catalog()
        if view=='schema':
            with self.store.mutex:
                state=self._check()
                # Natural configuration data, equally available to controls.
                return dict(estate=self.id,revision=state['revision'],
                    ddl=[self.store.db.execute('SELECT sql FROM sqlite_master WHERE name=?',(name,)).fetchone()[0]
                         for name in (self.reference,self.target)],
                    foreign_keys=self.store.db.execute('PRAGMA foreign_keys').fetchone()[0])
        if view!='probe':
            raise Refused('unknown observation view')
        values=_row(inputs['row'])
        with self.store.transaction():
            state=self._check()
            self.store.db.execute('SAVEPOINT s6_probe')
            try:
                try:
                    self.store.db.execute(f'INSERT INTO {_quote(self.target)} VALUES (?,?)',values)
                    accepted=True
                except sqlite3.IntegrityError:
                    accepted=False
            finally:
                self.store.db.execute('ROLLBACK TO s6_probe')
                self.store.db.execute('RELEASE s6_probe')
            return dict(estate=self.id,revision=state['revision'],row=values,accepted=accepted)

    def apply(self,key,values,*,expected_revision,check=None):
        """Internal Store mutation; caller binds trusted purpose/S2 checks.

        This endpoint does not accept a caller assertion of S2 certification.
        The complete S6 composition must supply its trusted admission callback.
        """
        values=_row(values)
        if not isinstance(key,str) or not key or len(key.encode('utf-8'))>256:
            raise Refused('bounded nonempty application key required')
        if type(expected_revision) is not int or expected_revision<0:
            raise Refused('explicit nonnegative estate revision required')
        if check is not None and not callable(check):
            raise Refused('trusted admission callback required')
        def guard():
            self._check(expected_revision)
            if check is not None and check() is False:
                raise Refused('estate application admission refused')
        result=dict(estate=self.id,row=values,revision=expected_revision+1,accepted=True)
        def commit(out):
            self.store.db.execute(f'INSERT INTO {_quote(self.target)} VALUES (?,?)',out['row'])
            self.store.put('s6-estate-state',self.id,dict(id=self.id,revision=out['revision']))
            self.store.event('s6-estate-applied',estate=self.id,revision=out['revision'])
        return governed_job(self.runtime,'estate:'+digest([self.id,key]),target=self.id,
            operation='estate.apply',cap={'flops':3},
            inputs=dict(row=values,expected_revision=expected_revision),
            do=lambda:deepcopy(result),commit=commit,check=guard)

    def oracle(self,values):
        """Evaluator-only actual SQLite execution on a separate connection.

        Never register this as a learner capability or expose its hidden DDL.
        It includes the current operational rows to test uniqueness as well.
        """
        values=_row(values)
        with self.store.mutex:
            self._check()
            db=sqlite3.connect(':memory:')
            try:
                db.execute('PRAGMA foreign_keys='+('ON' if self._foreign_keys else 'OFF'))
                for sql in self._definition['ddl']:
                    db.execute(sql)
                for name in (self.reference,self.target):
                    rows=self.store.db.execute(f'SELECT * FROM {_quote(name)}').fetchall()
                    db.executemany(f'INSERT INTO {_quote(name)} VALUES (?,?)',rows)
                try:
                    db.execute(f'INSERT INTO {_quote(self.target)} VALUES (?,?)',values)
                    return True
                except sqlite3.IntegrityError:
                    return False
            finally:
                db.close()
