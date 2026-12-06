"""DevelopmentLoop (doc 80): measured pressures lead to the right
catalogue operations on tiny worlds with known structure."""
import random
import hashlib
import json
import os
import statistics
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.cognition.development import PRESSURES, DevelopmentLoop  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.organization import CATALOGUE, Organization  # noqa: E402

F = {"up": lambda x: x[0], "down": lambda x: -x[0],
     "same1": lambda x: x[1], "same2": lambda x: x[1]}


def data(key, tag, n):
    # Python's string hash is salted per process; it was silently selecting
    # different training/probe worlds in each nominally identical test run.
    identity=json.dumps([key,tag,n],separators=(',',':')).encode('utf-8')
    rng = random.Random(int.from_bytes(hashlib.sha256(identity).digest()[:8],'big'))
    out = []
    for _ in range(n):
        x = [rng.uniform(-1, 1) for _ in range(2)]
        out.append((x, F[key](x)))
    return out


def make(keys_per_cell, hidden=6):
    o = Organization(lambda i, n, h, s: TinyNet(i, n, h, s), data, 2)
    for i, ks in enumerate(keys_per_cell):
        o.add_cell(hidden, 7 + i, ks)
    probe = {k: data(k, "eval", 80) for k in F}

    def ev(org, keys=None):
        ks = keys or sorted({k for c in org.cells for k in org.keys_of(c)})
        return statistics.mean(org.error(k, probe[k]) for k in ks)

    def train(org, cycles=3):
        for c in range(cycles):
            for cid in sorted(org.cells):
                d = []
                for k in org.keys_of(cid):
                    d += data(k, "train%d" % c, 60)
                org._train(cid, d, 5, 0.05)
    return o, ev, train


class LoopTest(unittest.TestCase):
    def test_integrated_diagnosis_rotates_without_population_pair_scan(self):
        from unittest.mock import patch
        org, evaluate, _ = make([['up'], ['down'], ['same1']])
        loop = DevelopmentLoop(org, evaluate, integrated=True)
        scopes = []
        for window in range(9):
            loop.current_entry = {}
            with patch.object(loop, '_probe', wraps=loop._probe) as probe:
                loop.measure(window)
            if window == 0:
                self.assertEqual(probe.call_count, 1)
            scope = loop.current_entry['diagnosis']
            self.assertEqual(scope['status'], 'complete')
            self.assertFalse(scope['population_complete'])
            scopes.append((scope['kind'], tuple(scope['targets'])))
        self.assertEqual(len(set(scopes)), 9)
        self.assertEqual(sum(kind == 'cell' for kind, _ in scopes), 3)

    def test_interrupted_diagnosis_advances_and_does_not_claim_completion(self):
        from unittest.mock import patch
        org, evaluate, _ = make([['up'], ['down']])
        loop = DevelopmentLoop(org, evaluate, integrated=True)
        loop.current_entry = {}
        with patch.object(loop, '_probe', side_effect=RuntimeError('budget')):
            with self.assertRaisesRegex(RuntimeError, 'budget'):
                loop.measure(1)
        self.assertEqual(loop.diagnosis_cursor, 1)
        self.assertEqual(loop.current_entry['diagnosis']['status'], 'running')

    def test_fixture_data_is_process_independent(self):
        script=('from tests.test_development_loop import data; import hashlib; '
                'print(hashlib.sha256(repr(data("up","train",5)).encode()).hexdigest())')
        outputs=[]
        for seed in ('0','1'):
            result=subprocess.run([sys.executable,'-c',script],capture_output=True,text=True,
                check=True,env=dict(os.environ,PYTHONHASHSEED=seed),
                cwd=Path(__file__).resolve().parents[1])
            outputs.append(result.stdout.strip())
        self.assertEqual(outputs[0],outputs[1])

    def test_pressures_map_to_catalogue_operations(self):
        for p, ops in PRESSURES.items():
            for op in ops:
                self.assertIn(op, CATALOGUE, (p, op))

    def test_conflicting_responsibilities_get_divided(self):
        o, ev, train = make([["up", "down"]])
        loop = DevelopmentLoop(o, ev, persist=1,
                               retrain=lambda org: train(org, 4))
        kept, seen = [], set()
        for w in range(4):
            train(o)
            e = loop.step(w)
            seen |= {p for p, _ in e["pressures"]}
            if e["kept"]:
                kept.append(e["kept"][0])
        self.assertIn("interference", seen)
        self.assertTrue({"split", "bud"} & set(kept))
        self.assertGreaterEqual(len(o.cells), 2)

    def test_redundant_cells_consolidate(self):
        o, ev, train = make([["same1"], ["same2"]])
        for _ in range(4):
            train(o)
        loop = DevelopmentLoop(o, ev, persist=1,
                               retrain=lambda org: train(org, 2))
        e = loop.step(0)
        found = {p for p, _ in e["pressures"]}
        self.assertTrue({"redundancy", "low-value"} & found)
        self.assertIn(e["kept"][0] if e["kept"] else None,
                      ("absorb", "merge", "retire"))
        self.assertEqual(len(o.cells), 1)

    def test_growth_blocked_until_persistent(self):
        o, ev, train = make([["up", "down"]])
        train(o)
        loop = DevelopmentLoop(o, ev, persist=3,
                               retrain=lambda org: train(org, 2))
        e = loop.step(0)
        self.assertIsNone(e["kept"])
        self.assertTrue(all("blocked" in str(t[2]) for t in e["tried"]
                            if t[0] in ("bud", "split")))


if __name__ == "__main__":
    unittest.main()


class SequentialTest(unittest.TestCase):
    def test_trial_accept_override(self):
        o, ev, train = make([["up"]])
        r = o.trial(lambda org: org.clone("c0"), ev,
                    accept=lambda b, a: True)
        self.assertTrue(r["accepted"])
        self.assertIn("c1", o.cells)
        r = o.trial(lambda org: org.clone("c0"), ev,
                    accept=lambda b, a: False)
        self.assertFalse(r["accepted"])
        self.assertNotIn("c2", o.cells)

    def test_sequential_accepts_consistent_small_gains(self):
        o, ev, train = make([["up", "down"]])
        loop = DevelopmentLoop(o, ev, persist=1, margin=0.99,  # bar unreachable
                               seq_k=2, seq_min=0.0001,
                               retrain=lambda org: train(org, 3))
        kept = []
        for w in range(6):
            train(o)
            e = loop.step(w)
            if e["kept"]:
                kept.append(e["kept"][0])
        self.assertTrue({"bud", "split"} & set(kept))

    def test_without_sequential_the_bar_blocks(self):
        o, ev, train = make([["up", "down"]])
        loop = DevelopmentLoop(o, ev, persist=1, margin=0.99,
                               retrain=lambda org: train(org, 3))
        for w in range(4):
            train(o)
            loop.step(w)
        self.assertEqual(len(o.cells), 1)

    def test_backoff_stops_retrying_null_changes(self):
        o, ev, train = make([["up", "down"]])
        loop = DevelopmentLoop(o, ev, persist=1, margin=0.99,
                               seq_k=50, seq_min=0.99, backoff_k=2,
                               retrain=lambda org: train(org, 2))
        for w in range(5):
            train(o)
            e = loop.step(w)
        self.assertTrue(any("backed off" in str(t[2]) for t in e["tried"]))
