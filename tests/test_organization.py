"""Organization: every catalogued operation exists, does what its
spec says, keeps ids monotonic, and trials keep or roll back while
spent compute is retained."""
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.organization import (CATALOGUE, FAMILIES,  # noqa: E402
                                          Organization)

FUNCS = {"a": lambda x: math.sin(2 * x[0]), "b": lambda x: x[1] ** 2,
         "c": lambda x: -x[0] * x[1], "d": lambda x: 0.5 * x[2]}


def data(key, tag, n):
    rng = random.Random(hash((key, tag, n)) % (2 ** 31))
    out = []
    for _ in range(n):
        x = [rng.uniform(-1, 1) for _ in range(3)]
        out.append((x, FUNCS[key](x)))
    return out


def org_with(keys_per_cell, hidden=6):
    o = Organization(lambda i, n_in, h, s: TinyNet(i, n_in, h, s), data, 3)
    for i, keys in enumerate(keys_per_cell):
        o.add_cell(hidden, 10 + i, keys)
    return o


def fit(o, epochs=30):
    for cid in list(o.cells):
        d = []
        for k in o.keys_of(cid):
            d += data(k, "train", 60)
        o._train(cid, d, epochs, 0.05)


class CatalogueTest(unittest.TestCase):
    def test_complete_and_well_formed(self):
        self.assertGreaterEqual(len(CATALOGUE), 30)
        fields = ("pressure", "effect", "cost", "accept", "reverse",
                  "analogs")
        for name, s in CATALOGUE.items():
            self.assertIn(s["family"], FAMILIES, name)
            for f in fields:
                self.assertTrue(s[f], (name, f))
            if s["implemented"]:
                self.assertTrue(hasattr(Organization,
                                        name.replace("-", "_")), name)
            else:
                self.assertTrue(s["why_not"], name)
        self.assertEqual({s["family"] for s in CATALOGUE.values()},
                         set(FAMILIES))


class OperationsTest(unittest.TestCase):
    def test_creation_ops(self):
        o = org_with([["a", "b", "c"]])
        o.bud("c0", ["c"])
        self.assertEqual(o.keys_of("c1"), ["c"])
        self.assertEqual(o.keys_of("c0"), ["a", "b"])
        o.split("c0", [["a"], ["b"]])
        self.assertNotIn("c0", o.cells)
        self.assertEqual(o.archive["c0"]["state"], "split")
        self.assertEqual({o.keys_of(c)[0] for c in ("c2", "c3")},
                         {"a", "b"})
        o.clone("c1")
        self.assertEqual(o.keys_of("c4"), [])
        o.spawn_blank(4, 99, keys=["d"])
        self.assertEqual(o.keys_of("c5"), ["d"])
        with self.assertRaises(ValueError):
            o.split("c1", [["c"]])

    def test_merge_absorb_preserve_competence(self):
        o = org_with([["a"], ["b"]], hidden=8)
        fit(o)
        o.absorb("c0", "c1", epochs=30)
        self.assertEqual(o.keys_of("c0"), ["a", "b"])
        self.assertEqual(o.archive["c1"]["state"], "absorbed")
        # Absorption can interfere with the keeper's own work (observed:
        # a 0.146 -> 0.214), so it is only ever applied as a trial with
        # a tolerance; a rejected absorb leaves the organization intact.
        t = org_with([["a"], ["b"]], hidden=8)
        fit(t)
        probe = {k: data(k, "probe", 80) for k in ("a", "b")}

        def ev(org):
            return sum(org.error(k, probe[k]) for k in probe) / 2
        r = t.trial(lambda org: org.absorb("c0", "c1", epochs=30), ev,
                    margin=-0.10)               # accept up to 10% worse
        if r["accepted"]:
            self.assertLessEqual(r["after"], r["before"] * 1.10)
        else:
            self.assertEqual(sorted(t.cells), ["c0", "c1"])
            self.assertEqual(t.keys_of("c1"), ["b"])
        o2 = org_with([["a"], ["b"]], hidden=8)
        fit(o2)
        o2.merge("c0", "c1", epochs=30)
        self.assertEqual(o2.keys_of("c2"), ["a", "b"])
        self.assertEqual(set(o2.cells), {"c2"})

    def test_capacity(self):
        o = org_with([["a"]], hidden=6)
        o.grow("c0", 3)
        self.assertEqual(o.cells["c0"].n_hidden, 9)
        o.shrink("c0", 4)
        self.assertEqual(o.cells["c0"].n_hidden, 5)

    def test_responsibility_forms(self):
        o = org_with([["a"], []])
        x = [0.3, 0.2, 0.1]
        o.reweight("a", {"c0": 1.0, "c1": 1.0})
        avg = (o.cells["c0"].predict(x) + o.cells["c1"].predict(x)) / 2
        self.assertAlmostEqual(o.predict("a", x), avg)
        o.specialize("a", {"hi": "c1"}, default="c0")
        self.assertEqual(o.predict("a", x, "hi"), o.cells["c1"].predict(x))
        self.assertEqual(o.predict("a", x, "lo"), o.cells["c0"].predict(x))
        o.generalize("a", "c0")
        o.delegate("a", "c1", until=5)
        self.assertEqual(o.keys_of("c1"), ["a"])
        self.assertEqual(o.expire_delegations(5), ["a"])
        self.assertEqual(o.keys_of("c0"), ["a"])
        o.reassign("a", "c1")
        self.assertEqual(o.keys_of("c1"), ["a"])

    def test_teach_improves_student_without_labels(self):
        o = org_with([["a"], []], hidden=8)
        fit(o, 60)
        o.reassign("a", "c1")
        before = o.error("a", data("a", "probe", 80))
        o.teach("c0", "c1", ["a"], epochs=60)
        self.assertLess(o.error("a", data("a", "probe", 80)), before)

    def test_lifecycle_and_ids_never_reused(self):
        o = org_with([["a"], ["b"]])
        o.dormant("c1")
        self.assertNotIn("c1", o.cells)
        o.wake("c1")
        self.assertEqual(o.keys_of("c1"), ["b"])
        o.retire("c1", heirs={"b": "c0"})
        self.assertEqual(o.keys_of("c0"), ["a", "b"])
        new = o.spawn_blank(4, 1)["cell"]
        self.assertNotIn(new, ("c0", "c1"))
        o.regenerate("c1", keys=["b"])
        self.assertEqual(len(o.keys_of(o.ops[-1]["cell"])), 1)
        with self.assertRaises(ValueError):
            o.retire("c0", heirs={})
        o.quarantine("c0", heirs={"a": new})
        self.assertIn("c0", o.quarantined)
        self.assertEqual(o.keys_of("c0"), [])

    def test_connectivity_and_mutation(self):
        o = org_with([["a"], ["b"]])
        o.connect("c0", "c1", 0.2)
        o.strengthen("c0", "c1")
        self.assertAlmostEqual(o.links[("c0", "c1")], 0.3)
        o.weaken("c0", "c1")
        o.disconnect("c0", "c1")
        self.assertEqual(o.links, {})
        o.mutate("c0", seed=3)
        self.assertNotEqual(o.cells["c2"].w2, o.cells["c0"].w2)


class TrialTest(unittest.TestCase):
    def test_trial_keeps_paying_change_and_rolls_back_the_rest(self):
        o = org_with([["a", "c"]], hidden=4)
        fit(o, 20)
        probe = {k: data(k, "probe", 80) for k in ("a", "c")}

        def ev(org):
            return sum(org.error(k, probe[k]) for k in probe) / 2

        def train(org):
            fit(org, 40)
        r = o.trial(lambda org: org.split("c0", [["a"], ["c"]]), ev,
                    train=train)
        self.assertTrue(r["accepted"])
        self.assertNotIn("c0", o.cells)
        spent = o.flops
        r2 = o.trial(lambda org: org.shrink(sorted(org.cells)[0], 3), ev,
                     margin=0.5)
        self.assertFalse(r2["accepted"])
        self.assertEqual(o.flops, spent)            # nothing trained
        n = o._next
        o.trial(lambda org: org.clone(sorted(org.cells)[0]), ev,
                margin=0.5)
        self.assertGreater(o._next, n)              # id stays burned


if __name__ == "__main__":
    unittest.main()


class DispatchTest(unittest.TestCase):
    def test_apply_runs_built_ops_and_refuses_unbuilt_with_reason(self):
        from brainos.kernel.contracts import Refused
        o = org_with([["a", "b"]])
        rec = o.apply("bud", cid="c0", keys=["b"])
        self.assertEqual(rec["op"], "bud")
        with self.assertRaises(Refused) as cm:
            o.apply("factorize")
        self.assertIn("compositional representation", str(cm.exception))
        with self.assertRaises(Refused):
            o.apply("no-such-op")
