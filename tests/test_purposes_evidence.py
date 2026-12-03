"""S4 operator contracts, guarded jobs, evidence identity and continuation."""
from copy import deepcopy
import ast
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from brainos.app.runtime import Runtime
from brainos.app.continuation import Continuation
from brainos.kernel.contracts import Refused
from brainos.kernel.purposes import Purposes
from brainos.kernel.proposals import Proposal, validate_proposal_v2
from brainos.kernel.governance import governed_job
from brainos.kernel.evidence import observation_metadata, normalize_observation, join_events
from brainos.ecology.exchange import Exchange
from brainos.cognition.epistemic import KnowledgeBase


def proposal(**changes):
    rec = dict(schema=2, id='q', objective='understand', candidate='inspect',
        resources={'flops': 3}, future_resources={'flops': 0}, principal='operator',
        purpose='protect', purpose_version=1, activity='inquiry', operation='inspect',
        context_epoch=0, versions={}, evidence=[], reference={'id':'continue','version':'1'},
        valuation=dict(status='known', reason='fixture', benefit=2, uncertainty=0, risk=0,
                       horizon=1, unit='return', rates={'flops':1}),
        trial=dict(limit=1, stop='cap', evaluate='independent', promote='qualified'),
        recovery_owner='runtime', conflict='activity')
    rec.update(changes)
    return Proposal(**rec)


class PurposeEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='purpose-evidence-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.rt = Runtime(self.root/'runtime.db', capacity={'flops':100}, clock=lambda:1000)
        self.addCleanup(self.rt.close)
        self.owner = Purposes(self.rt.store)
        self.first = self.owner.authorize('protect', utility_unit='return', horizon=5,
            viability='safe-state', constraints=['authorized','finite-budget'], issued_by='operator')
        self.reader = self.owner.readonly()

    def test_non_operator_cannot_create_or_revise_and_history_is_immutable(self):
        before = self.owner.snapshot_state()
        with self.assertRaises(Refused):
            self.owner.authorize('own-purpose', utility_unit='return', horizon=1,
                viability='anything', constraints=[], issued_by='cell-a')
        with self.assertRaises(Refused):
            self.owner.revise('protect', issued_by='cell-a', constraints=[])
        self.assertEqual(before, self.owner.snapshot_state())
        revised = self.owner.revise('protect', issued_by='operator', horizon=3)
        self.assertEqual(revised['version'], 2)
        self.assertEqual(self.reader.get('protect', 1), self.first)
        with self.assertRaises(Refused):
            self.owner.authorize('protect', utility_unit='return', horizon=1,
                viability='safe', constraints=[], issued_by='operator')
        self.assertEqual(self.rt.store.count('purpose-version'), 2)

    def test_learner_public_surface_and_source_do_not_expose_writer(self):
        for name in ('authorize','revise','store','restore_state','register_with'):
            self.assertFalse(hasattr(self.reader, name))
        writers = []
        for path in (ROOT/'src/brainos/cognition').rglob('*.py'):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.endswith('purposes'):
                    if any(a.name == 'Purposes' for a in node.names):
                        writers.append(str(path))
        self.assertEqual(writers, [])
        value = self.reader.get('protect')
        value['constraints'].clear()
        self.assertEqual(self.owner.get('protect'), self.first)

    def test_proposal_resolution_rejects_unknown_missing_stale_unit_and_horizon(self):
        validate_proposal_v2(proposal(), purpose_reader=self.reader, require_purpose=True)
        for changes in ({'purpose':'unknown'}, {'purpose_version':None}, {'purpose_version':True},
                        {'purpose_version':2}):
            with self.subTest(changes=changes), self.assertRaises(Refused):
                validate_proposal_v2(proposal(**changes), purpose_reader=self.reader, require_purpose=True)
        for unit, horizon in (('different',1), ('return',6)):
            p = proposal()
            p['valuation'].update(unit=unit, horizon=horizon)
            with self.assertRaises(Refused):
                validate_proposal_v2(p, purpose_reader=self.reader, require_purpose=True)
        self.owner.revise('protect', issued_by='operator', horizon=2)
        with self.assertRaises(Refused):
            validate_proposal_v2(proposal(), purpose_reader=self.reader, require_purpose=True)
        # Compatibility is deliberately explicit; the legacy path remains off.
        self.assertIsNotNone(validate_proposal_v2(proposal(purpose='not-registered')))

    def test_stale_at_admission_does_not_reserve_or_execute(self):
        check = self.reader.guard(proposal())
        self.owner.revise('protect', issued_by='operator', horizon=2)
        called = []
        with self.assertRaises(Refused):
            governed_job(self.rt, 'stale', target='host', operation='inspect', cap={'flops':3},
                inputs={'purpose':'protect','version':1}, do=lambda:called.append(True),
                commit=lambda r:None, check=check)
        self.assertEqual(called, [])
        self.assertEqual(self.rt.store.find('holding'), [])
        self.assertEqual(self.rt.store.find('governed-job'), [])

    def test_operator_revision_during_work_aborts_commit_and_retains_attempted_cost(self):
        def do():
            self.owner.revise('protect', issued_by='operator', horizon=2)
            return {'done':True}
        with self.assertRaises(Refused):
            governed_job(self.rt, 'revise', target='host', operation='inspect', cap={'flops':3},
                inputs={'purpose':'protect','version':1}, do=do,
                commit=lambda r:self.rt.store.put('effect','effect',r), check=self.reader.guard(proposal()))
        self.assertEqual(self.rt.store.find('effect'), [])
        self.assertEqual(self.rt.store.get('budget',self.rt.budget_id)['spent']['flops'], 3)
        audit = self.rt.budgets.audit(self.rt.budget_id)
        self.assertTrue(audit['balanced'])
        self.assertEqual(audit['detail']['flops']['held'], 0)
        self.assertEqual(self.rt.store.get('governed-job','revise')['status'], 'failed')

    def test_successful_guarded_job_rechecks_and_commits_once(self):
        checked = []
        guard = self.reader.guard(proposal())
        def check():
            checked.append(self.rt.store.db.in_transaction)
            guard()
        args = dict(target='host', operation='inspect', cap={'flops':3}, inputs={'version':1},
            do=lambda:{'value':1}, commit=lambda r:self.rt.store.put('effect','effect',r), check=check)
        self.assertEqual(governed_job(self.rt,'valid',**args), {'value':1})
        self.assertEqual(checked, [True,True])
        self.assertEqual(governed_job(self.rt,'valid',**args), {'value':1})
        self.assertEqual(len(checked), 2)  # Historical result; no new dispatch.
        self.assertEqual(self.rt.store.get('budget',self.rt.budget_id)['spent']['flops'], 3)

    def test_invalid_purpose_and_journal_failure_do_not_partially_write(self):
        before = self.owner.snapshot_state()
        for horizon in (0,-1,True,float('inf')):
            with self.assertRaises(Refused):
                self.owner.revise('protect', issued_by='operator', horizon=horizon)
        with patch.object(self.rt.store,'event',side_effect=RuntimeError('journal failed')):
            with self.assertRaises(RuntimeError):
                self.owner.revise('protect', issued_by='operator', horizon=1)
        self.assertEqual(before, self.owner.snapshot_state())

    def test_continuation_copied_db_preserves_purpose_without_rewinding_live_authority(self):
        profile = Continuation(self.rt, 'purpose-test')
        self.owner.register_with(profile)
        frame = profile.capture(self.root/'cut')
        self.owner.revise('protect', issued_by='operator', horizon=2)
        with self.assertRaises(Refused):
            self.owner.restore_state(frame['owners']['purposes']['state'])
        self.assertEqual(self.owner.get('protect')['version'], 2)
        restored = Runtime(self.root/'cut/runtime.db', resume_budget_id=self.rt.budget_id, clock=lambda:1000)
        try:
            owner = Purposes(restored.store)
            continuation = Continuation(restored, 'purpose-test')
            owner.register_with(continuation)
            continuation.restore_capture(frame)
            self.assertEqual(owner.get('protect'), self.first)
        finally:
            restored.close()

    def test_old_evidence_stays_unknown_and_never_infers_utc_from_observed_at(self):
        legacy = {'source':'sensor','observed_at':123.5,'value':1}
        rec = normalize_observation(legacy)
        for key in ('event_time','collected_at','config','event_id','time_unit'):
            self.assertIsNone(rec[key])
        self.assertEqual(len(join_events([legacy,deepcopy(legacy)])), 2)
        kb = KnowledgeBase(self.rt.store)
        kb.consolidate('legacy','domain',{'x':1},'sensor',0)
        # Simulate an old persisted record lacking all optional metadata.
        with self.rt.store.transaction():
            old = self.rt.store.get('knowledge','legacy')
            for key in ('event_time','collected_at','config','event_id','time_unit'):
                old.pop(key,None)
            self.rt.store.put('knowledge','legacy',old)
        loaded = KnowledgeBase(self.rt.store).lookup('legacy')
        self.assertIsNone(loaded['event_time'])

    def test_same_event_collected_later_joins_by_event_identity_time_and_config(self):
        exchange = Exchange(self.rt)
        ep = exchange.join('a')
        config = {'id':'audit-log','version':'1'}
        a = ep.observe('sensor',{'v':1}, event_time=10000,collected_at=10100,config=config,event_id='ev')
        b = ep.observe('sensor',{'v':1}, event_time=10000,collected_at=19000,config=config,event_id='ev')
        records = [exchange.observation(a),exchange.observation(b)]
        self.assertEqual([r['collected_at'] for r in records],[10100,19000])
        self.assertEqual(len(join_events(records)), 1)
        self.assertEqual(records[0]['observed_at'], 1000)
        for change in ({'event_id':'other'}, {'event_time':9999}, {'source':'other'},
                       {'config':{'id':'audit-log','version':'2'}}, {'environment':'other'}):
            self.assertEqual(len(join_events([records[0],dict(records[1],**change)])), 2)

    def test_invalid_metadata_is_atomic_and_contexts_do_not_rewrite_first_observation(self):
        exchange = Exchange(self.rt)
        ep = exchange.join('a')
        kb = KnowledgeBase(self.rt.store)
        for metadata in ({'event_time':True},{'event_time':10,'collected_at':9},
                         {'config':{'id':'x','version':None}}, {'event_time':1.5}):
            with self.assertRaises(Refused):
                ep.observe('sensor',{},**metadata)
            with self.assertRaises(Refused):
                kb.consolidate('bad','domain',{},'sensor',0,**metadata)
        self.assertEqual(self.rt.store.find('comm-observation'), [])
        self.assertIsNone(kb.lookup('bad'))
        first = kb.consolidate('known','domain',{'v':1},'sensor',0,
            event_time=100,collected_at=200,event_id='ev',config={'id':'x','version':'1'})
        again = kb.consolidate('known','domain',{'v':1},'sensor',1,
            event_time=100,collected_at=300,event_id='ev',config={'id':'x','version':'1'})
        self.assertEqual(again['collected_at'], first['collected_at'])
        self.assertEqual(len(again['observation_contexts']),2)
        self.assertEqual(again['corroborations'],1)


if __name__ == '__main__':
    unittest.main()
