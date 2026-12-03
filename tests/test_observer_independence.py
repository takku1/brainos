"""Metamorphic check: observation frequency cannot change semantic execution."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'demo'))
import observatory_server as O


def canonical(value):
    # UUIDs name resources, not seeded scientific outcomes. Normalize them by
    # first occurrence while preserving all equality/reference relationships.
    # Identifiers may also be embedded in composite keys such as
    # 'framework:<budget>:validation', including dictionary keys.
    identifiers = {}
    def opaque(m):
        return identifiers.setdefault(m.group(0), f'opaque-{len(identifiers)}')
    def visit(v):
        if isinstance(v, str):
            return re.sub(r'(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])', opaque, v)
        if isinstance(v, dict):
            return {visit(k): visit(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [visit(x) for x in v]
        return v
    return visit(value)


def semantic_state(engine):
    engine._save_checkpoint('observer-proof')
    data = json.loads(engine._ckpt_path('observer-proof').read_text())
    # Operator event wall timestamps are explicitly observational metadata.
    # Preserve logical message/deadline times everywhere else.
    for intervention in data.get('manifest', {}).get('interventions', []):
        intervention.pop('t', None)
    data['runtime'] = {
        'clock': engine._rt_clock,
        'cells': {c: x.checkpoint() for c, x in engine.runtime.scheduler.cells.items()},
        'heap': engine.runtime.scheduler._heap,
        'allocator_rng': engine.runtime.scheduler.sunlight.rng.getstate(),
        'allocator_bands': engine.runtime.scheduler.sunlight.bands,
        'medium_topics': {k: list(v) for k, v in engine.runtime.scheduler.medium._topics.items()},
        'medium_gain': engine.runtime.scheduler.medium._gain,
        'medium_pressure': engine.runtime.scheduler.medium._pressure,
        'committed_cell_status': dict(engine.net_status),
    }
    return canonical(data)


class ObserverIndependenceTest(unittest.TestCase):
    @settings(max_examples=10, deadline=None, derandomize=True)
    @given(seed=st.integers(7101, 7110),
           polls=st.lists(st.integers(0, 4), min_size=5, max_size=10))
    def test_seeded_run_is_independent_of_poll_frequency(self, seed, polls):
        with tempfile.TemporaryDirectory() as tmp:
            engines = []
            try:
                for name in ('quiet', 'observed'):
                    root = Path(tmp)/name
                    with patch.multiple(O, WORK=root, DB_PATH=root/'live.db',
                                        CKPT_DIR=root/'checkpoints'):
                        e = O.Engine(nets=3, env_name='cyber', edge_mode='dynamic',
                                     seed_start=seed, divide=True)
                        e.runtime.scheduler.sunlight.rng.seed(123)
                        engines.append(e)
                quiet, observed = engines
                for frequency in polls:
                    quiet.step_one()
                    observed.step_one()
                    for _ in range(frequency):
                        observed.readouts.snapshot(observed._regime(), [], {})
                        observed.readouts.net_detail('n0')
                        observed.entity_history('n0')
                        observed.readouts.cycle_history(observed.forest.cycle)
                        observed.monitor.telemetry.export_jsonl()
                        observed.devmem.summary(observed.forest.cycle)
                self.assertEqual(semantic_state(quiet), semantic_state(observed))
                journals = []
                for e in engines:
                    journals.append(canonical([json.loads(r[0]) for r in
                        e.store.db.execute('SELECT body FROM events ORDER BY seq')]))
                self.assertEqual(journals[0], journals[1])
            finally:
                for e in engines:
                    e.store.close()
