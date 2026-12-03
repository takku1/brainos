"""Actual SQLite, not the learner interpreter, determines expected outcomes."""
from itertools import product
from pathlib import Path
import tempfile
import unittest

from brainos.app.runtime import Runtime
from brainos.kernel.contracts import Refused
from demo.relational_inquiry import (CONFIG, candidates, check_semantic_rule,
    choose_probe, consensus, new_models, predict, query_rows)
from demo.unfamiliar_estate import SQLiteEstate


class RelationalInquiryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='relational-inquiry-')
        self.addCleanup(self.tmp.cleanup)
        self.runtime = Runtime(Path(self.tmp.name)/'runtime.db', capacity={'flops':10000})
        self.addCleanup(self.runtime.close)
        self.estate = SQLiteEstate(self.runtime, 7)
        self.catalog = self.estate.catalog()

    def test_grammar_is_derived_from_raw_entities_and_contains_joint_rules(self):
        family = candidates(self.catalog)
        self.assertEqual(len(family), 92)
        self.assertEqual(len({c['id'] for c in family}), len(family))
        self.assertFalse(any('pair-reference' in str(c) for c in family))
        self.assertTrue(any(len(c['payload']['atoms']) == 2 for c in family))
        self.assertTrue(any(a.get('columns') == [0,1] and a['kind'] == 'member'
                            for c in family for a in c['payload']['atoms']))
        self.assertLessEqual(len(query_rows(self.catalog)), 64)

    def test_matching_relation_generalizes_to_unseen_values_against_real_sql(self):
        # Test-only identification of a true family member; the learner never
        # receives this selection. All expected labels come from SQLite.
        for mechanism in ('none','single-reference','pair-reference','unique-pair','ordered-pair'):
            with self.subTest(mechanism=mechanism), tempfile.TemporaryDirectory() as directory:
                rt = Runtime(Path(directory)/'runtime.db', capacity={'flops':1000})
                try:
                    estate = SQLiteEstate(rt, 13, mechanism=mechanism)
                    estate.apply('existing', [1,10], expected_revision=0)
                    catalog = estate.catalog()
                    rows = list(product((None,-4,1,2,3,10,20,30,99), repeat=2))
                    labels = [estate.oracle(values) for values in rows]
                    fitting = [c for c in candidates(catalog)
                               if all(predict(c,dict(catalog=catalog,row=list(r))) == label
                                      for r,label in zip(rows,labels))]
                    self.assertTrue(fitting, mechanism)
                finally: rt.close()

    def test_actual_unmodeled_sql_mechanism_empties_the_family(self):
        with tempfile.TemporaryDirectory() as directory:
            rt=Runtime(Path(directory)/'runtime.db',capacity={'flops':1000})
            try:
                estate=SQLiteEstate(rt,23,mechanism='even-sum')
                catalog=estate.catalog()
                models=new_models(catalog)
                for index,values in enumerate(query_rows(catalog)):
                    observed=estate.read({'parameters':{'view':'probe'}},{},{'row':values})
                    models.update(dict(catalog=catalog,row=values),observed['accepted'],
                                  config=CONFIG,evidence=str(index))
                    if not models.members: break
                self.assertEqual(models.members,[])
                self.assertIsNone(consensus(models,catalog,[2,20]))
                result=choose_probe(models,catalog,[[2,20]],decisions=[[2,20]],cost=0.01)
                self.assertEqual(result['status'],'inconsistent-model-set')
            finally: rt.close()

    def test_questions_resolve_a_real_interaction_without_labels_from_the_oracle(self):
        models = new_models(self.catalog)
        for index, values in enumerate(([None,10],[1,10],[1,20],[2,20],[2,10],[1,None],[99,10])):
            observed = self.estate.read({'parameters':{'view':'probe'}}, {}, {'row':values})
            models.update(dict(catalog=self.catalog,row=values), observed['accepted'],
                          config=CONFIG,evidence=str(index))
        # Previous null evidence did not distinguish a pair relation from a
        # second-column-only relation. Preserve that uncertainty, then probe it.
        self.assertIsNone(consensus(models,self.catalog,[None,77]))
        question = choose_probe(models,self.catalog,[[None,77]],decisions=[[None,77]],cost=0.01)
        values = question['selected']['row']
        observed = self.estate.read({'parameters':{'view':'probe'}}, {}, {'row':values})
        models.update(dict(catalog=self.catalog,row=values),observed['accepted'],
                      config=CONFIG,evidence='null-counterexample')
        for values in ([None,77],[1,10],[1,20],[2,20],[99,10]):
            prediction = consensus(models,self.catalog,values)
            self.assertIsNotNone(prediction)
            self.assertEqual(prediction,self.estate.oracle(values))
        result = choose_probe(models,self.catalog,[[1,10],[1,20]], decisions=[[1,10],[1,20]],cost=0.01)
        self.assertEqual(result['status'],'no-positive-one-step-value')

    def test_new_affordance_generates_valuable_question_without_anomaly(self):
        models = new_models(self.catalog)
        result = choose_probe(models,self.catalog,query_rows(self.catalog),
                              decisions=[[1,10],[1,20],[99,10]], cost=0.01)
        self.assertEqual(result['status'],'selected')
        self.assertGreater(result['selected']['value']['net'],0)
        self.assertEqual(self.catalog['revision'],0)
        self.assertEqual(models.members,new_models(self.catalog).members)

    def test_valid_shape_does_not_make_a_semantic_proposal_supported(self):
        proposal = dict(kind='hypothesis',statement='the first value must exist',
                        payload={'atoms':[{'kind':'nonnull','columns':[0]}]})
        result = check_semantic_rule(proposal,self.catalog,[dict(row=[None,10],accepted=True)])
        self.assertEqual(result['status'],'refuted')
        self.assertFalse(result['qualified'])
        self.assertEqual(len(result['counterexamples']),1)
        proposal['payload']={'atoms':[]}
        result = check_semantic_rule(proposal,self.catalog,[])
        self.assertEqual(result['status'],'not-yet-refuted')
        self.assertFalse(result['qualified'])
        proposal['payload']={'sql':'DROP TABLE target'}
        with self.assertRaises(Refused): check_semantic_rule(proposal,self.catalog,[])


if __name__ == '__main__': unittest.main()
