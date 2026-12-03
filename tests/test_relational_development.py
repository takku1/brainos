"""Continuous inquiry -> executable, independently checked retained artifact."""
from itertools import product
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from brainos.kernel.contracts import Refused, digest
from demo.relational_development import (PROFILE, acquire, close_acquisition,
    observe, open_slice, qualify, resolve_skill, run_stage, safe_apply)


class RelationalDevelopmentTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='s6-development-')
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'runtime.db'
        self.c=open_slice(self.path,5)
        self.addCleanup(lambda:self.c['runtime'].close())

    def learned(self):
        result=acquire(self.c)
        close_acquisition(self.c)
        cases=[list(values) for values in product((None,-5,1,2,3,10,20,30,99),repeat=2)]
        qualified=qualify(self.c,result['skill'],cases,key='qualified')
        return result,qualified

    def test_actual_discovery_qualification_delivery_and_no_teacher_inference(self):
        learned,qualified=self.learned()
        self.assertTrue(learned['trace'])
        self.assertTrue(qualified['result']['qualified'],qualified['result'])
        self.assertEqual(qualified['result']['errors'],0)
        self.assertEqual(qualified['result']['coverage'],1)
        reference=qualified['reference']
        self.assertEqual(resolve_skill(self.c['runtime'],reference,0),learned['skill'])
        before=run_stage(self.c,'infer',dict(row=[2,20]),cell='recipient',key='before-delivery')
        self.assertIsNone(before['prediction'])
        sender=self.c['endpoints']['learner']
        message=sender.send('recipient','representational',dict(reference=reference),idempotency_key='skill')
        received=self.c['endpoints']['recipient'].receive()
        self.assertEqual(received[0]['id'],message)
        receipt=observe(self.c,'catalog','recipient-catalog')
        run_stage(self.c,'adopt',dict(message=message,receipt=receipt),cell='recipient',key='adopt')
        for index,values in enumerate(([None,99],[1,10],[1,20],[2,20],[99,10])):
            outcome=run_stage(self.c,'infer',dict(row=values),cell='recipient',key='evaluate:'+str(index))
            self.assertEqual(outcome['prediction'],self.c['estate'].oracle(values))
        rt=self.c['runtime']
        self.assertEqual(rt.store.find('semantic-attempt'),[])
        self.assertEqual(rt.budgets.holding_counts()['live'],0)
        self.assertTrue(rt.budgets.audit(rt.budget_id)['balanced'])

    def test_closed_profile_restores_retained_skill_without_new_funding(self):
        learned,qualified=self.learned()
        ep=self.c['endpoints']['learner']
        message=ep.send('recipient','representational',dict(reference=qualified['reference']))
        self.c['endpoints']['recipient'].receive()
        receipt=observe(self.c,'catalog','recipient-catalog')
        run_stage(self.c,'adopt',dict(message=message,receipt=receipt),cell='recipient',key='adopt')
        budget=self.c['runtime'].budget_id
        before=self.c['runtime'].store.get('budget',budget)
        self.c['runtime'].close()
        self.c=open_slice(self.path,5,resume=budget)
        self.assertEqual(self.c['runtime'].store.get('budget',budget),before)
        self.assertEqual(self.c['runtime'].store.get('s6-phase',PROFILE)['phase'],'evaluating')
        result=run_stage(self.c,'infer',dict(row=[3,30]),cell='recipient',key='after-restart')
        self.assertTrue(result['prediction'])
        with self.assertRaises(Refused):
            run_stage(self.c,'question',key='forbidden-research')

    def test_bad_semantic_style_rule_is_not_published_as_verified(self):
        catalog=self.c['estate'].catalog()
        bad=dict(schema=1,grammar='finite-relational-1',estate=catalog['estate'],revision=0,
            rules=[dict(id='wrong',version='finite-relational-1',payload={'atoms':[]})])
        close_acquisition(self.c)
        with self.assertRaises(Refused): qualify(self.c,bad,[[1,20]],key='malformed')
        self.assertEqual(self.c['runtime'].store.find('s6-qualified-skill'),[])
        self.assertEqual(self.c['runtime'].budgets.holding_counts()['live'],0)
        bad['rules'][0]['id']=digest(bad['rules'][0]['payload'])
        result=qualify(self.c,bad,[[1,20]],key='well-shaped-but-wrong')
        self.assertFalse(result['result']['qualified'])
        self.assertEqual(result['result']['errors'],1)
        self.assertIsNone(result['reference'])
        self.assertEqual(self.c['runtime'].store.find('s6-qualified-skill'),[])

    def test_unrelated_observation_and_unqualified_delivery_are_refused(self):
        with self.assertRaises(Refused):
            run_stage(self.c,'encounter',dict(receipt='invented-observation'),key='forged')
        self.assertIsNone(self.c['runtime'].scheduler.cells['learner'].params.get('models'))
        self.assertEqual(self.c['runtime'].budgets.holding_counts()['live'],0)

    def test_application_requires_certified_continuation_and_preserves_paid_refusal(self):
        _,qualified=self.learned()
        catalog=self.c['estate'].catalog()
        invalid=safe_apply(self.c,qualified['reference'],[1,20],key='invalid')
        self.assertFalse(invalid['applied'])
        no_continuation=safe_apply(self.c,qualified['reference'],[2,20],key='no-witness',continuation=False)
        self.assertFalse(no_continuation['applied'])
        self.assertEqual(self.c['estate'].catalog(),catalog)
        valid=safe_apply(self.c,qualified['reference'],[2,20],key='valid')
        self.assertTrue(valid['applied'])
        self.assertEqual(valid['certificate']['status'],'certified')
        self.assertEqual(self.c['estate'].catalog()['revision'],1)
        with self.assertRaises(Refused): safe_apply(self.c,qualified['reference'],[3,30],key='stale')

    def test_policy_change_during_reasoning_refuses_promotion_and_keeps_charge(self):
        receipt=observe(self.c,'catalog','initial')
        run_stage(self.c,'encounter',dict(receipt=receipt),key='encounter')
        rt=self.c['runtime']
        before=rt.scheduler.cells['learner'].checkpoint()
        def revise(*args,**kwargs):
            rt.purposes.revise(PROFILE,issued_by='operator',constraints=['freeze-all-learning'])
            return dict(status='no-positive-one-step-value',selected=None,alternatives=[])
        with patch('demo.relational_development.choose_probe',revise):
            with self.assertRaises(Refused): run_stage(self.c,'question',key='revoked')
        self.assertEqual(rt.scheduler.cells['learner'].checkpoint(),before)
        self.assertEqual(rt.store.get('governed-job','revoked')['status'],'failed')
        self.assertEqual(rt.budgets.holding_counts()['live'],0)
        self.assertGreaterEqual(rt.store.get('budget',rt.budget_id)['spent']['flops'],3000000)

    def test_semantic_suggestion_guides_a_probe_but_cannot_supply_evaluation(self):
        from tests.test_semantic_proposer import PIN, reply
        self.c['runtime'].close()
        path=Path(self.tmp.name)/'semantic.db'
        calls=[]
        def transport(request):
            calls.append(request)
            answer=reply()
            answer['content']=json.dumps(dict(schema=1,proposals=[dict(kind='question',
                statement='Would this combination be accepted?',payload={'row':[1,20]})]))
            return answer
        self.c=open_slice(path,5,transport=transport,pin=PIN)
        learned=acquire(self.c,semantic=True)
        self.assertEqual(len(calls),1)
        self.assertEqual(learned['trace'][0]['row'],[1,20])
        self.assertEqual(learned['trace'][0]['semantic_proposal_source'],learned['semantic_receipt'])
        close_acquisition(self.c)
        checked=qualify(self.c,learned['skill'],[[None,99],[1,10],[1,20],[99,10]],key='qualified')
        self.assertTrue(checked['result']['qualified'])
        with self.assertRaises(Refused):
            self.c['semantic'].propose('indirect-peer',system='s',user='u')
        budget=self.c['runtime'].budget_id
        self.c['runtime'].close()
        self.c=open_slice(path,5,resume=budget,pin=PIN,transport=transport)
        self.assertNotIn('semantic',self.c['activities'].handlers)
        with self.assertRaises(Refused):
            self.c['semantic'].propose('after-restart',system='s',user='u')
        self.assertEqual(len(calls),1)
        self.assertEqual(len(self.c['runtime'].store.find('semantic-attempt')),1)

    def test_existing_slice_cannot_silently_refill_its_budget(self):
        before=self.c['runtime'].store.find('budget')
        with self.assertRaisesRegex(Refused,'budget identity'): open_slice(self.path,5)
        self.assertEqual(self.c['runtime'].store.find('budget'),before)

    def test_purpose_revocation_blocks_direct_observation_and_semantic_routes(self):
        from tests.test_semantic_proposer import PIN, reply
        self.c['runtime'].close()
        calls=[]
        def transport(request):
            calls.append(request)
            return reply()
        self.c=open_slice(Path(self.tmp.name)/'revoked.db',5,pin=PIN,transport=transport)
        self.c['runtime'].purposes.revise(PROFILE,issued_by='operator',constraints=['new-authorization-required'])
        with self.assertRaises(Refused):
            self.c['semantic'].propose('revoked',system='s',user='u')
        with self.assertRaises(Refused): observe(self.c,'catalog','revoked-observation')
        self.assertEqual(calls,[])
        self.assertEqual(self.c['runtime'].store.find('semantic-attempt'),[])


if __name__=='__main__': unittest.main()
