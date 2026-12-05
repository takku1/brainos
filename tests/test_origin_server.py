from http.server import ThreadingHTTPServer
from pathlib import Path
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from demo.origin_development import OriginApplication
from demo.origin_server import OriginMonitor, handler_for


class OriginServerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = OriginApplication(Path(self.temp.name) / 'origin.db', components=3)
        self.monitor = OriginMonitor(self.app)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(self.monitor))
        self.worker = threading.Thread(target=self.server.serve_forever)
        self.worker.start()
        self.base = 'http://127.0.0.1:' + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()
        self.app.close()
        self.temp.cleanup()

    def post(self, op, origin=None):
        headers = {'Content-Type': 'application/json'}
        if origin:
            headers['Origin'] = origin
        request = urllib.request.Request(self.base + '/api/control',
            data=json.dumps({'op': op}).encode(), headers=headers, method='POST')
        return urllib.request.urlopen(request, timeout=5)

    def test_monitor_gets_do_not_dispatch_research_or_expose_hidden_frontier(self):
        before = self.app.runtime.store.event_count()
        for _ in range(2):
            with urllib.request.urlopen(self.base + '/api/snapshot', timeout=5) as response:
                snapshot = json.load(response)
            self.assertEqual(snapshot['cells'], 1)
            self.assertEqual(snapshot['known'], 1)
            self.assertEqual(snapshot['goals'], [])
            self.assertEqual(len(snapshot['components']), 1)
        self.assertEqual(before, self.app.runtime.store.event_count())
        with urllib.request.urlopen(self.base + '/', timeout=5) as response:
            self.assertIn('autonomous functional specialization remain unimplemented', response.read().decode())

    def test_pause_resume_and_foreign_origin_fence(self):
        with self.post('pause') as response:
            self.assertTrue(json.load(response)['ok'])
        self.monitor.step()
        self.assertEqual(self.app.state['cycle'], 0)
        with self.assertRaises(urllib.error.HTTPError) as rejected:
            self.post('resume', 'https://untrusted.example')
        self.assertEqual(rejected.exception.code, 403)
        rejected.exception.close()
        self.assertFalse(self.monitor.running)
        with self.post('resume', self.base) as response:
            self.assertTrue(json.load(response)['ok'])
        self.assertTrue(self.monitor.running)
        with self.assertRaises(urllib.error.HTTPError) as rejected:
            self.post('reset')
        self.assertEqual(rejected.exception.code, 400)
        rejected.exception.close()
