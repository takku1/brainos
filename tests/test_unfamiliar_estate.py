"""S6 substrate only: actual SQLite data/probes/effects, no discovery claim."""
from concurrent.futures import ThreadPoolExecutor
import itertools
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.capabilities.instruments import Instruments
from brainos.kernel.contracts import Refused
from brainos.kernel.governance import governed_job
from demo.unfamiliar_estate import SQLiteEstate


class UnfamiliarEstateTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='s6-estate-')
        self.addCleanup(self.tmp.cleanup)
        self.runtime=Runtime(Path(self.tmp.name)/'runtime.db',capacity={'flops':10000},clock=lambda:1000)
        self.addCleanup(lambda:self.runtime.close())
        self.estate=SQLiteEstate(self.runtime,0)

    def spent(self):
        self.assertTrue(self.runtime.budgets.audit(self.runtime.budget_id)['balanced'])
        return self.runtime.store.get('budget',self.runtime.budget_id)['spent']['flops']

    def test_initial_catalog_has_no_anomaly_or_mechanism_label(self):
        expected=self.estate.catalog()
        self.assertEqual(expected['revision'],0)
        self.assertEqual(len(expected['entities'][0]['rows']),3)
        self.assertEqual(expected['entities'][1]['rows'],[])
        self.assertEqual(set(expected),{'estate','revision','entities','write_targets'})
        for mechanism in sorted(SQLiteEstate.MECHANISMS):
            self.runtime.close()
            self.runtime=Runtime(Path(self.tmp.name)/(mechanism+'.db'),capacity={'flops':10000},clock=lambda:1000)
            self.estate=SQLiteEstate(self.runtime,0,mechanism=mechanism)
            self.assertEqual(self.estate.catalog(),expected)

    def test_instrumented_sql_probes_expose_interactions_and_nulls_without_mutation(self):
        instrument=Instruments(self.runtime,self.estate.observation_definitions(),target=self.estate.id,cycle=lambda:0)
        instrument.configure('probe',key='configure')
        before=self.estate.catalog()
        for index,(row,accepted) in enumerate((([1,10],True),([1,20],False),
                                                ([None,10],True),([1,None],True))):
            receipt=instrument.observe(str(index),{'row':row},self.estate.read)
            self.assertEqual(receipt['data']['accepted'],accepted)
            self.assertEqual(receipt['config'],{'id':'probe','version':'1'})
            self.assertEqual(self.estate.catalog(),before)
        self.assertEqual(self.spent(),18)

    def test_raw_schema_is_equally_available_as_natural_configuration_evidence(self):
        instrument=Instruments(self.runtime,self.estate.observation_definitions(),target=self.estate.id,cycle=lambda:0)
        instrument.configure('schema',key='configure')
        data=instrument.observe('schema',{},self.estate.read)['data']
        self.assertEqual(data['foreign_keys'],1)
        self.assertTrue(any('FOREIGN KEY' in ddl for ddl in data['ddl']))
        self.assertNotIn('mechanism',data)
        self.assertEqual(self.spent(),4)

    def test_atomic_application_replay_and_failed_constraint_expenditure(self):
        first=self.estate.apply('first',[1,10],expected_revision=0)
        self.assertEqual(first['revision'],1)
        self.assertEqual(self.estate.apply('first',[1,10],expected_revision=0),first)
        with self.assertRaises(Refused):
            self.estate.apply('first',[2,20],expected_revision=0)
        with self.assertRaisesRegex(Refused,'revision'):
            self.estate.apply('stale',[2,20],expected_revision=0)
        self.assertEqual(self.spent(),3)
        with self.assertRaises(sqlite3.IntegrityError):
            self.estate.apply('invalid',[1,20],expected_revision=1)
        catalog=self.estate.catalog()
        self.assertEqual(catalog['revision'],1)
        self.assertEqual(catalog['entities'][1]['rows'],[[1,10]])
        self.assertEqual(self.spent(),6)

    def test_authority_change_before_commit_blocks_mutation_and_retains_attempt(self):
        def wrapped(runtime,key,**kwargs):
            original=kwargs['do']
            def changed():
                result=original()
                runtime.authority.cut_epoch()
                return result
            kwargs['do']=changed
            return governed_job(runtime,key,**kwargs)
        with patch('demo.unfamiliar_estate.governed_job',wrapped):
            with self.assertRaises(Refused):
                self.estate.apply('revoked',[1,10],expected_revision=0)
        self.assertEqual(self.estate.catalog()['entities'][1]['rows'],[])
        self.assertEqual(self.spent(),3)

    def test_two_admitted_writes_have_one_revision_winner_and_both_are_paid(self):
        barrier=threading.Barrier(2)
        def wrapped(runtime,key,**kwargs):
            original=kwargs['do']
            def synchronized():
                result=original()
                barrier.wait(timeout=10)
                return result
            kwargs['do']=synchronized
            return governed_job(runtime,key,**kwargs)
        def apply(index):
            try:
                return self.estate.apply(str(index),[index,index*10],expected_revision=0)
            except Refused as error:
                return error
        with patch('demo.unfamiliar_estate.governed_job',wrapped):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results=list(pool.map(apply,(1,2)))
        self.assertEqual(sum(isinstance(result,Refused) for result in results),1)
        self.assertEqual(self.estate.catalog()['revision'],1)
        self.assertEqual(len(self.estate.catalog()['entities'][1]['rows']),1)
        self.assertEqual(self.spent(),6)

    def test_refused_setup_cannot_change_existing_connection_enforcement(self):
        with self.assertRaises(Refused):
            SQLiteEstate(self.runtime,0,foreign_keys=False)
        with self.assertRaises(Refused):
            SQLiteEstate(self.runtime,1)
        self.assertEqual(self.runtime.store.db.execute('PRAGMA foreign_keys').fetchone()[0],1)
        self.assertEqual(self.estate.catalog()['revision'],0)
        with self.runtime.store.mutex:
            self.runtime.store.db.execute('PRAGMA foreign_keys=OFF')
        with self.assertRaisesRegex(Refused,'enforcement'):
            self.estate.apply('changed-enforcement',[1,20],expected_revision=0)
        self.assertEqual(self.spent(),0)

    def test_independent_oracle_does_not_call_a_learner_or_probe_prediction(self):
        self.estate.read=lambda *args: {'accepted':True}
        self.assertTrue(self.estate.oracle([1,10]))
        self.assertFalse(self.estate.oracle([1,20]))
        self.assertEqual(self.estate.catalog()['entities'][1]['rows'],[])

    def test_generated_real_sql_probe_oracle_agreement_preserves_all_rows(self):
        for mechanism in sorted(SQLiteEstate.MECHANISMS):
            self.runtime.close()
            self.runtime=Runtime(Path(self.tmp.name)/('grid-'+mechanism+'.db'),capacity={'flops':10000},clock=lambda:1000)
            self.estate=SQLiteEstate(self.runtime,2,mechanism=mechanism)
            before=self.estate.catalog()
            definition=self.estate.observation_definitions()['probe']
            for values in itertools.product((None,0,1,2,10,20),repeat=2):
                result=self.estate.read(definition,{}, {'row':values})
                self.assertEqual(result['accepted'],self.estate.oracle(values))
                self.assertEqual(self.estate.catalog(),before)


if __name__=='__main__':
    unittest.main()
