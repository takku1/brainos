"""Opt-in proposal and retained-artifact compatibility, with real producer receipts."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from brainos.app.runtime import Runtime
from brainos.ecology.valuation import proposal_net
from brainos.kernel.artifacts import artifact_reference, resolve_reference
from brainos.kernel.contracts import Refused, digest
from brainos.kernel.governance import governed_job
from brainos.kernel.proposals import Proposal


def proposal():
    return Proposal(
        schema=2,
        id="p",
        objective="competence",
        candidate="practice",
        resources={"flops": 5},
        future_resources={"flops": 1},
        principal="operator",
        purpose="test",
        activity="a",
        operation="practice",
        context_epoch=3,
        versions={"competence": "v1"},
        evidence=["root-1"],
        reference={"id": "continue", "version": "v1"},
        recovery_owner="runtime",
        conflict="a",
        trial={"limit": 2, "stop": "budget", "evaluate": "held-out", "promote": "gain"},
        valuation={
            "status": "known",
            "reason": None,
            "benefit": 10,
            "uncertainty": 2,
            "risk": 1,
            "horizon": 20,
            "unit": "return",
            "rates": {"flops": 0.5},
        },
    )


def net(p, **overrides):
    args = {
        "principal": "operator",
        "epoch": 3,
        "versions": {"competence": "v1"},
        "reference": {"id": "continue", "version": "v1"},
        "horizon": 20,
        "unit": "return",
        "rates": {"flops": 0.5},
    }
    args.update(overrides)
    return proposal_net(p, **args)


class ProposalCompatibilityTest(unittest.TestCase):
    def test_round_trip_and_explicit_resource_conversion(self):
        p = Proposal(json.loads(json.dumps(proposal())))
        self.assertEqual(net(p), 6)
        self.assertEqual(p.lifecycle.stage, "proposed")

    def test_unknown_and_incomparable_are_not_zero(self):
        for status in ("unknown", "incomparable"):
            p = proposal()
            p["valuation"].update(
                status=status, reason="under-sampled", benefit=None, uncertainty=None
            )
            p = Proposal(json.loads(json.dumps(p)))
            self.assertIsNone(net(p))

    def test_context_or_owner_mismatch_refused_before_ranking(self):
        for kw in ({"principal": "forged"}, {"epoch": 4}, {"versions": {"competence": "v2"}}):
            with self.subTest(kw=kw), self.assertRaises(Refused):
                net(proposal(), **kw)

    def test_different_reference_horizon_unit_or_rates_incomparable(self):
        for kw in (
            {"reference": {"id": "continue", "version": "v2"}},
            {"horizon": 21},
            {"unit": "accuracy"},
            {"rates": {"flops": 2}},
        ):
            self.assertIsNone(net(proposal(), **kw))

    def test_invalid_units_duplicates_and_unbounded_trials_refused(self):
        for field, value in (
            ("resources", {"flops": -1}),
            ("resources", {"flops": 1.5}),
            ("resources", {"ticks": 1}),
            ("evidence", ["root-1", "root-1"]),
            ("context_epoch", True),
            ("schema", 3),
            ("trial", {}),
        ):
            with self.subTest(field=field, value=value):
                p = proposal()
                p[field] = value
                with self.assertRaises(Refused):
                    Proposal(p)

    def test_no_estimate_without_uncertainty_or_unknown_reason(self):
        for change in (
            {"uncertainty": None},
            {"benefit": float("inf")},
            {"status": "unknown", "benefit": None, "uncertainty": None, "reason": None},
        ):
            p = proposal()
            p["valuation"].update(change)
            with self.assertRaises(Refused):
                Proposal(p)

    def test_legacy_proposal_does_not_invent_provenance(self):
        p = Proposal(id="old", objective="x", candidate="x", resources={"flops": 1})
        self.assertNotIn("schema", p)
        self.assertNotIn("principal", p)


class RetainedArtifactTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rt = Runtime(Path(self.tmp.name) / "k.db", capacity={"flops": 100})
        self.owned = {}
        self.resolvers = {
            ("test", "competence"): lambda ref: self.owned[(ref["id"], ref["version"])]
        }

    def tearDown(self):
        self.rt.close()
        self.tmp.cleanup()

    def produce(self, key, payload, dependencies=()):
        d = digest(payload)
        governed_job(
            self.rt,
            key,
            target="worker",
            operation="practice",
            cap={"flops": 1},
            inputs={"key": key},
            do=lambda: {"artifact_digest": d},
            commit=lambda r: None,
        )
        ref = artifact_reference(
            namespace="test",
            kind="competence",
            key=key,
            owner="operator",
            version="v1",
            payload_digest=d,
            receipt=key,
            epoch=3,
            verification="verified",
            dependencies=dependencies,
        )
        self.owned[(key, "v1")] = {"reference": deepcopy(ref), "payload": deepcopy(payload)}
        return ref

    def resolve(self, ref, **kw):
        return resolve_reference(
            ref, store=self.rt.store, resolvers=self.resolvers, principal="operator", epoch=3, **kw
        )

    def test_typed_dependency_round_trip_and_independent_payload_copy(self):
        a = self.produce("a", {"weights": [1]})
        b = self.produce("b", {"weights": [2]}, [a])
        value = self.resolve(json.loads(json.dumps(b)))
        value["weights"][0] = 99
        self.assertEqual(self.resolve(b), {"weights": [2]})

    def test_forged_owner_version_receipt_and_stale_epoch_refused(self):
        original = self.produce("a", {"weights": [1]})
        for key, value in (
            ("owner", "intruder"),
            ("version", "v2"),
            ("receipt", "other"),
            ("epoch", 4),
            ("verification", "unverified"),
        ):
            ref = deepcopy(original)
            ref[key] = value
            with self.subTest(key=key), self.assertRaises(Refused):
                self.resolve(ref)

    def test_unrelated_completed_receipt_cannot_certify_payload(self):
        a = self.produce("a", {"weights": [1]})
        b = self.produce("b", {"weights": [2]})
        a["receipt"] = b["receipt"]
        self.owned[("a", "v1")]["reference"] = deepcopy(a)
        with self.assertRaisesRegex(Refused, "does not bind"):
            self.resolve(a)

    def test_dependency_bound_and_invalidated_dependency(self):
        a = self.produce("a", {})
        b = self.produce("b", {"x": 1}, [a])
        with self.assertRaisesRegex(Refused, "bound"):
            self.resolve(b, max_dependencies=1)
        self.owned[("a", "v1")]["reference"]["verification"] = "invalidated"
        with self.assertRaisesRegex(Refused, "typed owner"):
            self.resolve(b)
