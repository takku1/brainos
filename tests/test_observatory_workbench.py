"""Committed owner projections and read/command boundaries on scratch engines."""
import json
import queue
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from tests.test_observatory_http import get, start_server, tmpwork


class ObservatoryWorkbenchTest(unittest.TestCase):
    def setUp(self):
        self.engine,self.httpd,self.port=start_server(tmpwork(),env_name='seasons')
        self.addCleanup(self.engine.store.close)
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def test_poll_preserves_committed_training_delivery_and_burn(self):
        for _ in range(3): committed=self.engine.step_one()
        self.assertGreater(sum(committed['resources']['burn'].values()),0)
        before=self.engine.store.db.execute('SELECT MAX(seq) FROM events').fetchone()[0]
        for _ in range(3):
            snapshot=self.engine.operator_snapshot()
            self.assertEqual(snapshot['resources']['burn'],committed['resources']['burn'])
            self.assertEqual(snapshot['trained'],committed['trained'])
            self.assertEqual(snapshot['metrics']['deliveries'],committed['metrics']['deliveries'])
            self.assertEqual([(e['id'],e['delta']) for e in snapshot['edges']],
                             [(e['id'],e['delta']) for e in committed['edges']])
        after=self.engine.store.db.execute('SELECT MAX(seq) FROM events').fetchone()[0]
        self.assertEqual(before,after)

    def test_returned_view_cannot_corrupt_retained_cycle_or_cross_fresh_owner(self):
        self.engine.step_one()
        before=self.engine.operator_snapshot()
        changed=self.engine.operator_snapshot()
        changed['resources']['burn']['cell_train']=-999
        changed['nets'][0]['status']='invented'
        after=self.engine.operator_snapshot()
        self.assertEqual(after['resources']['burn'],before['resources']['burn'])
        self.assertEqual(after['nets'][0]['status'],before['nets'][0]['status'])
        self.engine.control('fresh',{'env':'seasons'})
        fresh=self.engine.operator_snapshot()
        self.assertEqual(fresh['cycle'],0)
        self.assertEqual(fresh['trained'],[])
        self.assertEqual(sum(fresh['resources']['burn'].values()),0)

    def test_goal0_get_never_starts_a_probe(self):
        mon=self.engine.monitor
        mon.goal0_cache=None
        mon.goal0_status='idle'
        with patch.object(mon,'start_goal0_probe',return_value=False) as start:
            code,body=get(self.port,'/api/goal0')
            self.assertEqual(code,202)
            self.assertEqual(json.loads(body)['status'],'idle')
            code,_=get(self.port,'/api/goal0?run=1')
            self.assertEqual(code,400)
            start.assert_not_called()

    def test_poll_refreshes_owner_state_without_losing_committed_deltas(self):
        self.engine.step_one()
        before=self.engine.operator_snapshot()
        self.engine.control('topup',{'flops':12345})
        after=self.engine.operator_snapshot()
        self.assertEqual(after['resources']['burn'],before['resources']['burn'])
        self.assertEqual(after['resources']['reserves'],before['resources']['reserves']+12345)

    def test_same_origin_command_is_accepted(self):
        request=urllib.request.Request(f'http://127.0.0.1:{self.port}/api/control',
            data=b'{"op":"pause"}',method='POST',
            headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{self.port}'})
        with urllib.request.urlopen(request,timeout=10) as response:
            self.assertTrue(json.load(response)['ok'])
        self.assertFalse(self.engine.running)

    def test_foreign_origin_cannot_execute_an_operator_command(self):
        request=urllib.request.Request(f'http://127.0.0.1:{self.port}/api/control',
            data=b'{"op":"pause"}',method='POST',
            headers={'Content-Type':'text/plain','Origin':'https://untrusted.example'})
        with patch.object(self.engine,'control') as control:
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request,timeout=10)
            self.assertEqual(error.exception.code,403)
            error.exception.close()
            control.assert_not_called()

    def test_slow_viewer_keeps_latest_bounded_snapshots(self):
        subscriber=queue.Queue(maxsize=2)
        self.engine.viewers.subscribe(subscriber)
        for cycle in range(20):
            self.engine.viewers.broadcast({'type':'snapshot','snapshot':{'cycle':cycle}})
        self.assertEqual(subscriber.qsize(),2)
        received=[json.loads(subscriber.get_nowait())['snapshot']['cycle'] for _ in range(2)]
        self.assertEqual(received,[18,19])
        self.engine.viewers.unsubscribe(subscriber)

    def test_workbench_distinguishes_current_population_and_budget_scopes(self):
        self.engine.step_one()
        with self.engine.store.transaction():
            self.engine.store.put('cell','historical',{'id':'historical','state':'active'})
        self.engine.budgets.create('operator',{'flops':999999999})
        code,body=get(self.port,'/api/overview')
        self.assertEqual(code,200)
        overview=json.loads(body)
        self.assertEqual(overview['schema'],1)
        self.assertEqual(overview['population']['scheduled'],len(self.engine.runtime.scheduler.cells))
        self.assertGreater(overview['population']['stored_states']['active'],overview['population']['scheduled'])
        pools={role:pool for pool in overview['resources']['pools'] for role in pool['roles']}
        self.assertEqual(pools['training']['id'],self.engine.budget_id)
        self.assertEqual(pools['training']['capacity'],
            self.engine.store.get('budget',self.engine.budget_id)['capacity'])
        self.assertNotIn(999999999,[pool['capacity'].get('flops') for pool in pools.values()])
        self.assertEqual(overview['evidence']['kind'],'validation-observations')
        self.assertFalse(overview['evidence']['independent_knowledge_verification'])


if __name__=='__main__': unittest.main()
