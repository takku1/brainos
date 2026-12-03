"""Governed cell-to-cell exchange: the Communication Rev2 minimal slice.

Spec: docs/specs/BrainOS_Adaptive_Cognitive_Communication_Rev2.html (proposal,
not validated). Audit and design: docs/current/101; evidence: 102.

Scope is the spec's Section 15 slice, gates G1-G3, on the existing
kernel. It adds no ledger, runtime or scheduler of its own:

- every send is one governed operation (permit -> hold -> charge ->
  journal) on the runtime's own budget, wrapped together with the
  message record in ONE store transaction, so a crash can never leave
  a charge without its message or a message without its charge;
- identities are generation-checked. A cell talks only through the
  Endpoint handle that join() returns; the envelope's sender is set by
  that handle, never by the caller. Retiring a cell ends its
  generation; old handles, queued mail and open requests addressed to
  it are refused, cancelled or failed, never resurrected by rejoining;
- queues are bounded per recipient. A full queue refuses the send
  (backpressure) before anything is charged; nothing is dropped
  silently. Responses are exempt (one per request, so already bounded;
  blocking them could deadlock two busy cells);
- an idempotency key is scoped to (principal, sender cell, namespace)
  and stores the digest of the canonical request. A retry, also after
  a restart, returns the original message without a second charge;
  the same key with different content is refused. Records are kept
  (tombstones), so the accepted retry horizon is the store's lifetime;
- messages expire. Delivery marks receipt only: it does not mean
  agreement, execution or usefulness;
- request/response: only the addressed generation may answer, once,
  before expiry and cancellation. When either side retires the
  request fails, so nobody waits on a dead peer (no orphan waits);
- epistemic lineage (G3) is derived by the kernel, not claimed by the
  sender. An observation is registered once with its source; a message
  may cite observations its sender made and messages its sender sent
  or received. A message's roots are the union of what it cites, so a
  forwarded or copied observation is still the same single
  observation. independent_support() counts distinct roots and
  distinct sources (observations from one source are correlated).

Logical clocks are Lamport clocks per identity: send advances the
sender; receive sets max(local, message) + 1. They order events; they
do not establish freshness or independence.

Learned routing, latent encoders, mentorship and relationship trials
are deliberately absent: the spec gates them behind G1-G4.
"""
from copy import deepcopy

from ..kernel.contracts import Refused, digest, encode, positive_time, uid
from ..kernel.governance import governed
from ..kernel.evidence import observation_metadata, normalize_observation

__all__ = ["FAMILIES", "SCHEMA_VERSION", "Exchange", "Endpoint"]

# Section 04 families. Orthogonal axes (push/pull, durable/ephemeral,
# ...) are fields or behaviour, not extra classes.
FAMILIES = ("representational", "epistemic", "developmental",
            "intentional", "regulatory", "historical")
SCHEMA_VERSION = 1
KINDS = ("message", "request", "response")
OPEN = ("queued", "delivered")       # a request still awaiting a reply


class Exchange:
    """Bounded, governed message transport over one Runtime.

    runtime: an object with store, budgets, authority, principal,
      budget_id and clock (brainos.app.runtime.Runtime qualifies).
    queue_limit: max queued (undelivered) messages per recipient.
    base_cost / byte_cost: flops charged per send: base + bytes of
      the canonical payload. A proxy for encoding and delivery work,
      declared here so experiments can price it explicitly.
    """

    def __init__(self, runtime, *, queue_limit=16, base_cost=8,
                 byte_cost=1, namespace="comm"):
        if type(queue_limit) is not int or queue_limit < 1:
            raise Refused("queue_limit must be a positive int")
        if any(type(v) is not int or v < 0 for v in (base_cost, byte_cost)):
            raise Refused("costs must be nonnegative ints")
        self.rt = runtime
        self.store = runtime.store
        self.queue_limit = queue_limit
        self.base_cost = base_cost
        self.byte_cost = byte_cost
        self.namespace = namespace

    # ------------------------------------------------------ identity
    def _identity(self, cell):
        try:
            return self.store.get("comm-identity", cell)
        except Refused:
            return None

    def join(self, cell):
        """Start a new generation for `cell`; return its Endpoint.
        Joining an active cell is refused: one live generation each."""
        if not isinstance(cell, str) or not cell:
            raise Refused("cell id must be a nonempty string")
        with self.store.transaction():
            rec = self._identity(cell)
            if rec is not None and rec["active"]:
                raise Refused("cell already joined")
            gen = 1 if rec is None else rec["generation"] + 1
            clock = 0 if rec is None else rec["clock"]
            self.store.put("comm-identity", cell, {
                "id": cell, "generation": gen, "active": True,
                "clock": clock})
            self.store.event("comm-joined", cell=cell, generation=gen)
        return Endpoint(self, cell, gen)

    def attach(self, cell, *, join=True):
        """Endpoint for the cell's CURRENT live generation, for trusted
        setup code reattaching its own identity after a restart (the
        generation comes from the store, never from the caller). With
        join=True an unknown or retired cell starts a new generation."""
        rec = self._identity(cell)
        if rec is not None and rec["active"]:
            return Endpoint(self, cell, rec["generation"])
        if not join:
            raise Refused("cell is not active")
        return self.join(cell)

    def retire(self, cell):
        """End the cell's generation. Its queued outbound mail is
        cancelled, its undelivered inbound fails, and every open request
        it sent or must answer fails, all in one transaction."""
        with self.store.transaction():
            rec = self._identity(cell)
            if rec is None or not rec["active"]:
                raise Refused("cell is not active")
            gen = rec["generation"]
            rec["active"] = False
            self.store.put("comm-identity", cell, rec)
            for m in self._query(self._OPEN_SQL):
                mine_out = (m["sender"] == cell
                            and m["sender_generation"] == gen)
                mine_in = (m["recipient"] == cell
                           and m["recipient_generation"] == gen)
                if mine_out and m["status"] == "queued":
                    self._close(m, "cancelled", "sender-retired")
                elif mine_in and m["status"] == "queued":
                    self._close(m, "failed", "recipient-retired")
                elif m["kind"] == "request" and (mine_out or mine_in):
                    self._close(m, "failed",
                                "requester-retired" if mine_out
                                else "recipient-retired")
            self.store.event("comm-retired", cell=cell, generation=gen)

    def _check_live(self, cell, generation):
        rec = self._identity(cell)
        if rec is None or not rec["active"] \
                or rec["generation"] != generation:
            raise Refused("stale or retired identity: %s/%s"
                          % (cell, generation))
        return rec

    # ------------------------------------------------------ helpers
    def _query(self, where="", params=()):
        """Messages matching a filter, evaluated inside SQLite so a send
        or receive does not decode every message ever written."""
        import json
        sql = ("SELECT body FROM records WHERE kind='comm-message'"
               + (" AND " + where if where else ""))
        return [json.loads(b) for (b,) in
                self.store.db.execute(sql, tuple(params))]

    _OPEN_SQL = "json_extract(body,'$.status') IN (%s)" % ",".join(
        "'%s'" % s for s in OPEN)

    def _close(self, m, status, reason):
        m["status"] = status
        m["reason"] = reason
        self.store.put("comm-message", m["id"], m)
        self.store.event("comm-" + status, message=m["id"], reason=reason)

    def _now(self):
        return float(self.rt.clock())

    def _expire_overdue(self):
        now = self._now()
        n = 0
        with self.store.transaction():
            for m in self._query(self._OPEN_SQL + " AND json_extract("
                                 "body,'$.expires_at') <= ?", (now,)):
                self._close(m, "expired", "deadline")
                n += 1
        return n

    def sweep(self):
        """Expire every open message past its deadline. Returns count."""
        return self._expire_overdue()

    def cost(self, payload):
        return self.base_cost + self.byte_cost * len(encode(payload))

    def _roots(self, sender, generation, sources, parents):
        """Kernel-derived lineage: the observation roots a message
        carries, from records only (never from sender claims)."""
        roots = set()
        for oid in sources:
            try:
                o = self.store.get("comm-observation", oid)
            except Refused:
                raise Refused("unknown observation: %s" % oid) from None
            if o["observer"] != sender:
                raise Refused("a cell may cite only its own observations;"
                              " forward the message that carried it")
            roots.add(oid)
        for pid in parents:
            try:
                p = self.store.get("comm-message", pid)
            except Refused:
                raise Refused("unknown parent message: %s" % pid) from None
            sent = p["sender"] == sender
            got = (p["recipient"] == sender
                   and p["status"] in ("delivered", "responded"))
            if not (sent or got):
                raise Refused("a cell may cite only messages it sent or"
                              " received")
            roots.update(p["roots"])
        return sorted(roots)

    # ------------------------------------------------------ sending
    def _send(self, ep, recipient, family, payload, *, kind, ttl,
              activity=None, correlation=None, sources=(), parents=(),
              idempotency_key=None, on_commit=None):
        self._check_live(ep.cell, ep.generation)
        if family not in FAMILIES:
            raise Refused("unknown message family: %r" % (family,))
        if kind not in KINDS:
            raise Refused("unknown message kind")
        positive_time(ttl)
        encode(payload)
        sources, parents = list(sources), list(parents)
        canonical = {"recipient": recipient, "family": family,
                     "payload": payload, "kind": kind,
                     "activity": activity, "correlation": correlation,
                     "sources": sources, "parents": parents,
                     "schema_version": SCHEMA_VERSION}
        scoped = None
        if idempotency_key is not None:
            if not isinstance(idempotency_key, str) or not idempotency_key:
                raise Refused("idempotency key must be a nonempty string")
            scoped = digest({"principal": self.rt.principal,
                             "sender": ep.cell, "ns": self.namespace,
                             "key": idempotency_key})
            try:
                prior = self.store.get("comm-idem", scoped)
            except Refused:
                prior = None
            if prior is not None:
                if prior["digest"] != digest(canonical):
                    raise Refused("idempotency key reused with different"
                                  " content")
                return prior["message"]        # retry: no new charge
        rrec = self._identity(recipient)
        if rrec is None or not rrec["active"]:
            raise Refused("recipient is not active: %s" % recipient)
        queued = self.store.db.execute(
            "SELECT COUNT(*) FROM records WHERE kind='comm-message'"
            " AND json_extract(body,'$.recipient')=?"
            " AND json_extract(body,'$.recipient_generation')=?"
            " AND json_extract(body,'$.status')='queued'",
            (recipient, rrec["generation"])).fetchone()[0]
        # Responses are exempt: each request admits at most one, so they
        # are already bounded, and blocking them on a full queue could
        # deadlock two busy cells waiting on each other's replies.
        if kind != "response" and queued >= self.queue_limit:
            raise Refused("recipient queue full (backpressure)")
        roots = self._roots(ep.cell, ep.generation, sources, parents)
        cost = self.cost(payload)
        mid = uid()
        now = self._now()

        def commit():
            srec = self._check_live(ep.cell, ep.generation)
            srec["clock"] += 1
            self.store.put("comm-identity", ep.cell, srec)
            env = dict(canonical, id=mid, sender=ep.cell,
                       sender_generation=ep.generation,
                       recipient_generation=rrec["generation"],
                       correlation=correlation or mid,
                       created_at=now, expires_at=now + ttl,
                       logical_clock=srec["clock"], roots=roots,
                       idempotency_key=idempotency_key, cost=cost,
                       status="queued", reason=None, delivered_at=None)
            self.store.put("comm-message", mid, env)
            if scoped is not None:
                self.store.put("comm-idem", scoped, {
                    "id": scoped, "digest": digest(canonical),
                    "message": mid})
            if on_commit is not None:
                on_commit(env)
            return mid

        # One transaction: permit, hold, message record, charge and the
        # journal row commit together or not at all.
        with self.store.transaction():
            return governed(
                self.store, self.rt.budgets, self.rt.authority,
                self.rt.principal, self.rt.budget_id,
                kind="effect", target=recipient, operation="comm-" + kind,
                cap=cost, do=commit, fail_cost=None,
                journal=("comm-sent", {"message": mid, "msg_kind": kind,
                                       "family": family,
                                       "sender": ep.cell,
                                       "recipient": recipient}),
                idempotency_key=idempotency_key)

    # ------------------------------------------------------ receiving
    def _receive(self, ep, limit=None):
        self._expire_overdue()
        with self.store.transaction():
            rec = self._check_live(ep.cell, ep.generation)
            mail = sorted(self._query(
                "json_extract(body,'$.recipient')=? AND json_extract(body,"
                "'$.recipient_generation')=? AND json_extract(body,"
                "'$.status')='queued'", (ep.cell, ep.generation)),
                          key=lambda m: (m["logical_clock"], m["created_at"],
                                         m["id"]))
            if limit is not None:
                mail = mail[:limit]
            now = self._now()
            for m in mail:
                rec["clock"] = max(rec["clock"], m["logical_clock"]) + 1
                m["status"] = "delivered"
                m["delivered_at"] = now
                self.store.put("comm-message", m["id"], m)
                self.store.event("comm-delivered", message=m["id"])
            self.store.put("comm-identity", ep.cell, rec)
        return [deepcopy(m) for m in mail]

    def _respond(self, ep, request_id, family, payload, ttl, sources,
                 parents):
        self._expire_overdue()
        req = self.store.get("comm-message", request_id)
        if req["kind"] != "request":
            raise Refused("not a request")
        if req["recipient"] != ep.cell \
                or req["recipient_generation"] != ep.generation:
            raise Refused("only the addressed generation may respond")
        # "responded" falls through to the idempotent send below: the
        # same reply returns the original id, a different one is refused.
        if req["status"] not in ("delivered", "responded"):
            raise Refused("request is %s, not awaiting a response"
                          % req["status"])
        self._check_live(req["sender"], req["sender_generation"])

        def mark(env):
            r = self.store.get("comm-message", request_id)
            if r["status"] != "delivered":
                raise Refused("request no longer awaiting a response")
            r["status"] = "responded"
            r["reason"] = env["id"]
            self.store.put("comm-message", request_id, r)

        return self._send(ep, req["sender"], family, payload,
                          kind="response", ttl=ttl,
                          activity=req["activity"],
                          correlation=req["correlation"],
                          sources=sources,
                          parents=[request_id] + list(parents),
                          idempotency_key="respond:" + request_id,
                          on_commit=mark)

    def _cancel(self, ep, message_id):
        with self.store.transaction():
            self._check_live(ep.cell, ep.generation)
            m = self.store.get("comm-message", message_id)
            if m["sender"] != ep.cell \
                    or m["sender_generation"] != ep.generation:
                raise Refused("only the sending generation may cancel")
            if m["status"] == "queued" or (m["kind"] == "request"
                                           and m["status"] == "delivered"):
                self._close(m, "cancelled", "sender-cancelled")
                return True
            raise Refused("message is %s; nothing to cancel" % m["status"])

    # ------------------------------------------------------ evidence
    def _observe(self, ep, source, value, *, event_time=None, collected_at=None, config=None, event_id=None):
        self._check_live(ep.cell, ep.generation)
        encode(value)
        metadata = observation_metadata(event_time=event_time, collected_at=collected_at,
                                        config=config, event_id=event_id)
        oid = uid()
        with self.store.transaction():
            self.store.put("comm-observation", oid, {
                "id": oid, "observer": ep.cell,
                "generation": ep.generation, "source": source,
                "value": value, "observed_at": self._now(), **metadata})
            self.store.event("comm-observed", observation=oid,
                             observer=ep.cell, source=source)
        return oid

    def observation(self, observation_id):
        """Typed read of old/new evidence; never infer event time from a clock."""
        return normalize_observation(self.store.get('comm-observation', observation_id))

    def evidence_age(self, message_ids, now=None):
        """Age of information (Section 09; Kaul, Yates & Gruteser 2012):
        time since the NEWEST observation behind these messages was
        made, not since the message arrived. None when no observation
        backs them (an unsupported claim has no age, not age zero)."""
        newest = None
        for mid in message_ids:
            for oid in self.store.get("comm-message", mid)["roots"]:
                t = self.store.get("comm-observation", oid)["observed_at"]
                newest = t if newest is None else max(newest, t)
        if newest is None:
            return None
        return (self._now() if now is None else now) - newest

    def independent_support(self, message_ids):
        """Distinct evidence behind a set of messages: observation roots
        and the sources they came from. Copies and forwards add nothing;
        two observations of one source are two observations but one
        source (correlated, not independent witnesses)."""
        roots = set()
        for mid in message_ids:
            roots.update(self.store.get("comm-message", mid)["roots"])
        sources = {self.store.get("comm-observation", o)["source"]
                   for o in roots}
        return {"observations": len(roots), "sources": len(sources)}

    # ------------------------------------------------------ observation
    def snapshot(self):
        """Read-only counts for observers. Never expires, delivers or
        advances anything (observer purity)."""
        rows = self.store.db.execute(
            "SELECT json_extract(body,'$.status'), COUNT(*),"
            " SUM(json_extract(body,'$.cost')) FROM records"
            " WHERE kind='comm-message' GROUP BY 1").fetchall()
        ids = self.store.find("comm-identity")
        return {"messages": {st: n for st, n, _ in rows},
                "active": sorted(r["id"] for r in ids if r["active"]),
                "charged": sum(c or 0 for _, _, c in rows)}


class Endpoint:
    """A generation-bound capability for one cell. All sends and
    receives go through it; the sender identity is never a parameter."""

    def __init__(self, exchange, cell, generation):
        self._x = exchange
        self.cell = cell
        self.generation = generation

    def send(self, recipient, family, payload, *, ttl=60.0, activity=None,
             sources=(), parents=(), idempotency_key=None):
        return self._x._send(self, recipient, family, payload,
                             kind="message", ttl=ttl, activity=activity,
                             sources=sources, parents=parents,
                             idempotency_key=idempotency_key)

    def request(self, recipient, family, payload, *, ttl=60.0,
                activity=None, sources=(), parents=(),
                idempotency_key=None):
        return self._x._send(self, recipient, family, payload,
                             kind="request", ttl=ttl, activity=activity,
                             sources=sources, parents=parents,
                             idempotency_key=idempotency_key)

    def respond(self, request_id, family, payload, *, ttl=60.0,
                sources=(), parents=()):
        return self._x._respond(self, request_id, family, payload, ttl,
                                sources, parents)

    def receive(self, limit=None):
        return self._x._receive(self, limit)

    def cancel(self, message_id):
        return self._x._cancel(self, message_id)

    def observe(self, source, value, **metadata):
        return self._x._observe(self, source, value, **metadata)

    def awaiting(self):
        """Requests this generation sent that are still open."""
        self._x._expire_overdue()
        return [m["id"] for m in self._x._query(
            self._x._OPEN_SQL + " AND json_extract(body,'$.kind')='request'"
            " AND json_extract(body,'$.sender')=? AND json_extract(body,"
            "'$.sender_generation')=?", (self.cell, self.generation))]

    def message(self, message_id):
        """Read one message this generation sent or received."""
        m = self._x.store.get("comm-message", message_id)
        if self.cell not in (m["sender"], m["recipient"]):
            raise Refused("not a party to this message")
        return deepcopy(m)
