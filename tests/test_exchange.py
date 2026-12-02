"""Communication Rev2 minimal slice, gates G1-G3 (docs 101/102).

G1 transport: delivery, duplicate, cancellation, expiry, bounded queues.
G2 governance: no double spend, no unauthorized effects, no orphan waits,
   conservation, atomic charge+message, replay across restart, spoofed or
   stale identities, retired commitments never resurrected.
G3 epistemic: copied evidence never counts as a new independent
   observation.
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.app.runtime import Runtime  # noqa: E402
from brainos.ecology.exchange import Endpoint, Exchange  # noqa: E402
from brainos.kernel.contracts import Refused  # noqa: E402


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


CAP = 10 ** 7


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="exchange-"))
        self.clock = Clock()
        self.rt = Runtime(self.dir / "x.db", clock=self.clock,
                          capacity={"flops": CAP})
        self.x = Exchange(self.rt, queue_limit=3)
        self.a = self.x.join("a")
        self.b = self.x.join("b")

    def tearDown(self):
        try:
            self.rt.close()
        except Exception:
            pass
        shutil.rmtree(self.dir, ignore_errors=True)

    def spent(self):
        return self.rt.store.get("budget", self.rt.budget_id) \
            .get("spent", {}).get("flops", 0)

    def balanced(self):
        return self.rt.budgets.audit(self.rt.budget_id)["balanced"]


class G1Transport(Base):
    def test_delivery_receipt_and_charge(self):
        mid = self.a.send("b", "epistemic", {"claim": 1})
        self.assertEqual(self.spent(), self.x.cost({"claim": 1}))
        got = self.b.receive()
        self.assertEqual([m["id"] for m in got], [mid])
        m = got[0]
        self.assertEqual((m["sender"], m["sender_generation"]), ("a", 1))
        self.assertEqual(m["status"], "delivered")
        self.assertEqual(self.b.receive(), [])          # delivered once
        self.assertTrue(self.balanced())

    def test_duplicate_is_idempotent_and_conflict_refused(self):
        m1 = self.a.send("b", "epistemic", {"v": 1}, idempotency_key="k")
        before = self.spent()
        m2 = self.a.send("b", "epistemic", {"v": 1}, idempotency_key="k")
        self.assertEqual(m1, m2)
        self.assertEqual(self.spent(), before)          # no second charge
        with self.assertRaises(Refused):
            self.a.send("b", "epistemic", {"v": 2}, idempotency_key="k")
        self.assertEqual(len(self.b.receive()), 1)
        # Keys are scoped by sender: b may use the same key freely.
        self.b.send("a", "epistemic", {"v": 9}, idempotency_key="k")

    def test_cancel_before_delivery(self):
        mid = self.a.send("b", "intentional", {"do": "x"})
        self.assertTrue(self.a.cancel(mid))
        self.assertEqual(self.b.receive(), [])
        with self.assertRaises(Refused):
            self.b.cancel(mid)                          # not the sender
        with self.assertRaises(Refused):
            self.a.cancel(mid)                          # already terminal

    def test_expiry(self):
        self.a.send("b", "regulatory", {"p": 1}, ttl=5)
        self.clock.t += 6
        self.assertEqual(self.b.receive(), [])
        self.assertEqual(self.x.snapshot()["messages"].get("expired"), 1)

    def test_bounded_queue_backpressure_before_charge(self):
        for i in range(3):
            self.a.send("b", "representational", {"i": i})
        before = self.spent()
        with self.assertRaises(Refused):
            self.a.send("b", "representational", {"i": 3})
        self.assertEqual(self.spent(), before)          # refused, unpaid
        self.assertEqual(len(self.b.receive()), 3)
        self.a.send("b", "representational", {"i": 3})  # room again

    def test_lamport_clock(self):
        for _ in range(3):
            self.a.send("b", "epistemic", {})
        m = self.b.receive()
        self.assertEqual([x["logical_clock"] for x in m], [1, 2, 3])
        # receive: max(local, msg) + 1 per message -> 2, 3, 4; send -> 5
        reply = self.b.send("a", "epistemic", {})
        self.assertEqual(self.b.message(reply)["logical_clock"], 5)

    def test_request_response_once(self):
        rq = self.a.request("b", "intentional", {"need": "evidence"})
        self.assertEqual(self.a.awaiting(), [rq])
        self.b.receive()
        rs = self.b.respond(rq, "epistemic", {"answer": 42})
        self.assertEqual(self.b.respond(rq, "epistemic", {"answer": 42}), rs)
        with self.assertRaises(Refused):
            self.b.respond(rq, "epistemic", {"answer": 43})
        self.assertEqual(self.a.awaiting(), [])
        got = self.a.receive()
        self.assertEqual(got[0]["correlation"], rq)
        self.assertEqual(got[0]["kind"], "response")

    def test_response_bypasses_full_queue(self):
        rq = self.a.request("b", "intentional", {})
        self.b.receive()
        for i in range(3):
            self.b.send("a", "representational", {"i": i})
        self.b.respond(rq, "epistemic", {"ok": True})   # no deadlock
        self.assertEqual(len(self.a.receive()), 4)

    def test_unknown_family_refused(self):
        with self.assertRaises(Refused):
            self.a.send("b", "telepathic", {})


class G2Governance(Base):
    def test_only_addressee_responds(self):
        c = self.x.join("c")
        rq = self.a.request("b", "intentional", {})
        self.b.receive()
        with self.assertRaises(Refused):
            c.respond(rq, "epistemic", {})
        with self.assertRaises(Refused):
            self.a.respond(rq, "epistemic", {})         # requester itself

    def test_respond_requires_receipt_and_open_request(self):
        rq = self.a.request("b", "intentional", {})
        with self.assertRaises(Refused):
            self.b.respond(rq, "epistemic", {})         # not received yet
        self.b.receive()
        self.a.cancel(rq)
        with self.assertRaises(Refused):
            self.b.respond(rq, "epistemic", {})         # cancelled

    def test_retired_identity_and_stale_handle(self):
        self.a.send("b", "epistemic", {"q": 1})
        rq = self.b.request("a", "intentional", {})
        self.x.retire("b")
        with self.assertRaises(Refused):
            self.b.send("a", "epistemic", {})           # stale handle
        with self.assertRaises(Refused):
            self.a.send("b", "epistemic", {})           # retired recipient
        b2 = self.x.join("b")
        self.assertEqual(b2.generation, 2)
        self.assertEqual(b2.receive(), [])              # old mail not resurrected
        # b's request was still queued: cancelled with its sender.
        self.assertEqual(self.rt.store.get("comm-message", rq)["status"],
                         "cancelled")
        with self.assertRaises(Refused):
            self.x.join("b")                            # one live generation

    def test_no_orphan_waits_when_recipient_retires(self):
        rq = self.a.request("b", "intentional", {})
        self.b.receive()
        self.x.retire("b")
        self.assertEqual(self.a.awaiting(), [])
        m = self.rt.store.get("comm-message", rq)
        self.assertEqual((m["status"], m["reason"]),
                         ("failed", "recipient-retired"))

    def test_requester_retires_after_delivery(self):
        rq = self.a.request("b", "intentional", {})
        self.b.receive()
        self.x.retire("a")
        m = self.rt.store.get("comm-message", rq)
        self.assertEqual((m["status"], m["reason"]),
                         ("failed", "requester-retired"))
        with self.assertRaises(Refused):
            self.b.respond(rq, "epistemic", {})         # nobody to answer

    def test_attach_uses_stored_generation(self):
        self.assertEqual(self.x.attach("a").generation, 1)
        self.x.retire("a")
        with self.assertRaises(Refused):
            self.x.attach("a", join=False)
        self.assertEqual(self.x.attach("a").generation, 2)

    def test_evidence_age_is_from_observation_not_message(self):
        o = self.a.observe("s", 1)
        self.clock.t += 30
        m = self.a.send("b", "epistemic", 1, sources=[o])
        self.assertAlmostEqual(self.x.evidence_age([m]), 30.0)
        bare = self.a.send("b", "epistemic", 2)
        self.assertIsNone(self.x.evidence_age([bare]))   # no age, not zero

    def test_no_orphan_waits_after_deadline(self):
        self.a.request("b", "intentional", {}, ttl=3)
        self.clock.t += 4
        self.assertEqual(self.a.awaiting(), [])

    def test_unfunded_send_writes_nothing(self):
        rt = Runtime(self.dir / "poor.db", clock=self.clock,
                     capacity={"flops": 5})          # below any send
        try:
            x = Exchange(rt)
            a, _ = x.join("a"), x.join("b")
            with self.assertRaises(Refused):
                a.send("b", "epistemic", {"x": "y" * 50},
                       idempotency_key="z")
            self.assertEqual(rt.store.find("comm-message"), [])
            self.assertEqual(rt.store.find("comm-idem"), [])
            self.assertTrue(rt.budgets.audit(rt.budget_id)["balanced"])
        finally:
            rt.close()

    def test_failed_commit_rolls_back_charge(self):
        """Crash between charge and effect: the message write fails
        inside the governed unit; no charge, no record, no idem key."""
        x = self.x
        orig = x.store.put

        def boom(kind, key, record):
            if kind == "comm-message":
                raise RuntimeError("disk full")
            return orig(kind, key, record)

        x.store.put = boom
        try:
            with self.assertRaises(RuntimeError):
                self.a.send("b", "epistemic", {}, idempotency_key="r")
        finally:
            x.store.put = orig
        self.assertEqual(self.spent(), 0)
        self.assertEqual(self.rt.store.find("comm-idem"), [])
        self.assertTrue(self.balanced())
        self.a.send("b", "epistemic", {}, idempotency_key="r")  # retry ok

    def test_replay_across_restart_is_not_recharged(self):
        mid = self.a.send("b", "epistemic", {"v": 1}, idempotency_key="k")
        spent = self.spent()
        bid = self.rt.budget_id
        self.rt.close()
        self.rt = Runtime(self.dir / "x.db", clock=self.clock,
                          resume_budget_id=bid)
        x = Exchange(self.rt, queue_limit=3)
        # Identities persist: "a" is still generation 1 and active, so a
        # handle rebuilt for that generation is valid after restart.
        a = Endpoint(x, "a", 1)
        with self.assertRaises(Refused):
            x.join("a")                                 # still live
        self.assertEqual(a.send("b", "epistemic", {"v": 1},
                                idempotency_key="k"), mid)
        self.assertEqual(self.spent(), spent)
        with self.assertRaises(Refused):
            Endpoint(x, "a", 0).send("b", "epistemic", {})  # forged gen
        self.assertTrue(self.balanced())

    def test_conservation_under_mixed_traffic(self):
        for i in range(20):
            try:
                rq = self.a.request("b", "intentional", {"i": i}, ttl=2)
            except Refused:
                self.b.receive()
                continue
            if i % 3 == 0:
                self.a.cancel(rq)
            if i % 4 == 0:
                for m in self.b.receive():
                    if m["kind"] == "request":
                        try:
                            self.b.respond(m["id"], "epistemic", {"i": i})
                        except Refused:
                            pass
            self.clock.t += 1
        self.assertTrue(self.balanced())
        held = [h for h in self.rt.store.find("holding")
                if h["state"] == "HELD"]
        self.assertEqual(held, [])                       # nothing stranded
        charged = sum(m["cost"] for m in self.rt.store.find("comm-message"))
        self.assertEqual(self.spent(), charged)          # one charge each

    def test_snapshot_is_pure(self):
        self.a.send("b", "epistemic", {}, ttl=1)
        self.clock.t += 5
        s1 = self.x.snapshot()
        s2 = self.x.snapshot()
        self.assertEqual(s1, s2)
        self.assertEqual(s1["messages"], {"queued": 1})  # not expired by read


class G3Epistemic(Base):
    def test_copies_do_not_add_independent_support(self):
        c = self.x.join("c")
        o = self.a.observe("sensor-1", {"temp": 20})
        direct = self.a.send("c", "epistemic", {"temp": 20}, sources=[o])
        via_b = self.a.send("b", "epistemic", {"temp": 20}, sources=[o])
        self.b.receive()
        fwd = self.b.send("c", "epistemic", {"temp": 20}, parents=[via_b])
        c.receive()
        s = self.x.independent_support([direct, fwd])
        self.assertEqual(s, {"observations": 1, "sources": 1})

    def test_independent_observations_count_but_share_a_source(self):
        oa = self.a.observe("source-S", 1)
        ob = self.b.observe("source-S", 1)
        ma = self.a.send("b", "epistemic", 1, sources=[oa])
        self.b.receive()
        mb = self.b.send("a", "epistemic", 1, sources=[ob], parents=[ma])
        self.assertEqual(self.x.independent_support([ma, mb]),
                         {"observations": 2, "sources": 1})

    def test_cannot_cite_foreign_or_unreceived_evidence(self):
        o = self.a.observe("s", 1)
        with self.assertRaises(Refused):
            self.b.send("a", "epistemic", 1, sources=[o])   # not b's
        m = self.a.send("b", "epistemic", 1, sources=[o])
        c = self.x.join("c")
        with self.assertRaises(Refused):
            c.send("a", "epistemic", 1, parents=[m])        # c never got it
        with self.assertRaises(Refused):
            self.b.send("a", "epistemic", 1, parents=[m])   # not received yet
        self.b.receive()
        self.b.send("a", "epistemic", 1, parents=[m])       # now allowed


if __name__ == "__main__":
    unittest.main()
