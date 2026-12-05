"""The shared SQLite connection must never escape its Store mutex."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest

from brainos.kernel.contracts import Refused
from brainos.kernel.store import Store


class CheckedConnection:
    """Keep real SQLite operations; fail at an unprotected connection boundary."""
    def __init__(self, connection, mutex):
        self.connection, self.mutex = connection, mutex

    def __getattr__(self, name):
        if not self.mutex._is_owned():
            raise AssertionError('SQLite accessed without the Store mutex: ' + name)
        return getattr(self.connection, name)


class StoreThreadingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / 'store.db')
        self.addCleanup(self.store.close)
        with self.store.transaction():
            self.store.put('item', 'one', {'value': 1})
        self.store.event('seed')

    def test_public_connection_operations_hold_mutex(self):
        store = self.store
        original = store.db
        store.db = CheckedConnection(original, store.mutex)
        try:
            operations = {
                'get': lambda: store.get('item', 'one'),
                'find': lambda: store.find('item', value=1),
                'count-kind': lambda: store.count('item'),
                'count-all': store.count,
                'event-count': store.event_count,
                'effect-counts': store.effect_counts,
                'read-one': lambda: store.read_one('SELECT COUNT(*) FROM records'),
                'read-rows': lambda: store.read_rows('SELECT body FROM records'),
                'verify-full': store.verify,
                'verify-tip': lambda: store.verify(full=False),
                'put': lambda: store.put('item', 'two', {'value': 2}),
                'close': store.close,
            }
            for name, operation in operations.items():
                with self.subTest(operation=name):
                    operation()
        finally:
            store.db = original
            # close() may have failed after setting closed in the old code.
            store.closed = False

    def test_reader_cannot_observe_rolled_back_value(self):
        store = self.store
        entered = threading.Event()

        def read():
            entered.set()
            return store.get('item', 'one')

        with ThreadPoolExecutor(max_workers=1) as pool:
            try:
                with store.transaction():
                    store.put('item', 'one', {'value': 99})
                    pending = pool.submit(read)
                    self.assertTrue(entered.wait(5))
                    # A bounded wait exposes the old dirty read, while the
                    # fixed reader cannot complete until the rollback below.
                    with self.assertRaises(TimeoutError):
                        pending.result(timeout=0.1)
                    raise Refused('rollback')
            except Refused:
                pass
            self.assertEqual(pending.result(timeout=5), {'value': 1})

    def test_concurrent_read_write_verify_stress(self):
        store = self.store
        barrier = threading.Barrier(4)

        def work(worker):
            barrier.wait(timeout=10)
            for i in range(100):
                if worker == 0:
                    with store.transaction():
                        store.put('item', 'one', {'value': i})
                        store.event('updated', value=i)
                else:
                    self.assertIsInstance(store.get('item', 'one')['value'], int)
                    store.find('item')
                    store.count()
                    store.event_count()
                    store.effect_counts()
                    store.verify(full=(i % 10 == 0))

        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(work, worker) for worker in range(4)]
            for job in jobs:
                job.result(timeout=30)
        self.assertEqual(store.get('item', 'one'), {'value': 99})
        self.assertEqual(store.event_count(), 101)
        self.assertEqual(store.verify(), 101)
