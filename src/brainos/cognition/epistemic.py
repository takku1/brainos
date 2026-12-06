"""Demand-driven epistemic development: research as a service.

Knowledge acquisition is an organizational function, not a cell
class. Some component acquires information other components cannot
cheaply obtain; validated results become institutional knowledge;
research intensity is regulated by what it is still worth. Domain-
free: the caller supplies `investigate` (how knowledge is obtained
in its world) and reports outcomes back. Nothing here knows any
scenario.

Two separate things, never conflated:
- KnowledgeBase  (substrate): validated, deduplicated entries with
  provenance, use/utility ledger, and per-domain EPOCHS. Changing a
  domain's epoch invalidates its entries without deleting history.
- ResearchService (capability): request queue, retrieval first,
  coalescing of duplicate questions, value-of-information gating,
  governed investigation, learning-progress-regulated intensity,
  change detection, and bottleneck diagnosis.

Science carried in (working mechanisms, not claims of equivalence):
- Value of information / rational metareasoning (Russell & Wefald
  1991; Lieder & Griffiths 2017): research a question only when
      V(q) = c_d * agg(E[dU_i(q)]) - C_research(d) - C_maint
  is positive, where c_d is the domain's learned calibration of
  requesters' gain estimates (realized / expected). Gains must be in
  the same units as costs (callers convert, like Goal-0's W).
- Learning-progress-driven intensity (Oudeyer, Kaplan & Hafner
  2007; Gottlieb et al. 2013): intensity rises with unmet demand
  (retrieval misses) and recent learning progress, and decays as the
  substrate answers more and progress flattens. Graduation is an
  outcome, never a schedule; a detected change sends it back.
- Queueing (utilization rho = lambda / mu): sustained rho > 1 over
  UNIQUE questions is a legitimate division signal; rho > 1 driven by
  duplicates is a consolidation signal instead.

Governance: every retrieval and investigation runs permit -> hold
-> execute -> charge (actual) -> release remainder -> journal. A
failed investigation charges its cap: attempted work is
expenditure. Structural responses (adding/removing researchers) are
governed the same way; WHEN to apply them is caller policy.
"""
import math
from copy import deepcopy

from ..kernel.contracts import Refused, digest
from ..kernel.governance import governed

__all__ = ["KnowledgeBase", "ResearchService", "DIRECTIONS"]

DIRECTIONS = ("reactive", "strategic", "exploratory")
_PRIORITY = {"reactive": 0, "strategic": 0, "exploratory": 1}


class KnowledgeBase:
    """Validated knowledge substrate persisted in the kernel store.

    Entry: {key, domain, payload, digest, source, sources, cycle,
    epoch, confidence, verified, corroborations, conflicts, uses,
    utility, status}. An entry answers only while status == 'valid'
    and its epoch equals the domain epoch. Corroboration requires
    the SAME payload (digest) from a DIFFERENT source; a repeat from
    the same source is not corroboration; a disagreeing payload
    marks the entry 'contested' and it stops answering until a
    later result re-establishes the key. Unverified results are
    kept, flagged, and can be excluded from answers.
    """

    KIND = "knowledge"
    EPOCH_KIND = "knowledge-epoch"

    def __init__(self, store, maintenance_per_cycle=1.0, max_entries=None,
                 retention='recent'):
        if max_entries is not None and (type(max_entries) is not int or max_entries < 1):
            raise Refused("positive active knowledge capacity required")
        self.store = store
        self.maintenance_per_cycle = float(maintenance_per_cycle)
        self.max_entries = max_entries
        if retention not in ('recent', 'verified-first'):
            raise Refused('unknown knowledge retention policy')
        self.retention = retention
        self._entries = {r["key"]: r for r in store.find(self.KIND)}
        if max_entries is not None:
            self._entries = {k: v for k, v in self._entries.items() if v["status"] != "retired"}
        self._epochs = {r["domain"]: r["epoch"]
                        for r in store.find(self.EPOCH_KIND)}
        self._valid_cache = None
        self._trim()

    def _trim(self):
        if self.max_entries is None or len(self._entries) <= self.max_entries:
            return
        def rank(key):
            entry = self._entries[key]
            protected = (self.retention == 'verified-first' and entry.get('verified', True)
                         and entry['status'] == 'valid' and entry['epoch'] == self.epoch(entry['domain']))
            return (protected, entry['cycle'], key)
        ranked = sorted(self._entries, key=rank)
        gone = ranked[:len(ranked) - self.max_entries]
        with self.store.transaction():
            for key in gone:
                record = deepcopy(self._entries[key])
                record["status"] = "retired"
                self.store.put(self.KIND, key, record)
                self.store.event("knowledge-retired", key=key, reason="active-cache-capacity")
        for key in gone:
            del self._entries[key]
        self._touch()

    def _touch(self):
        self._valid_cache = None

    def epoch(self, domain):
        return self._epochs.get(domain, 0)

    def lookup(self, key, require_verified=False):
        e = self._entries.get(key)
        if e is None or e["status"] != "valid":
            return None
        if e["epoch"] != self.epoch(e["domain"]):
            return None
        if require_verified and not e.get("verified", True):
            return None
        from ..kernel.evidence import normalize_observation
        return normalize_observation(e)

    def consolidate(self, key, domain, payload, source, cycle,
                    confidence=1.0, verified=True, dep_group=None, *,
                    event_time=None, collected_at=None, config=None, event_id=None):
        """Retain a result. Against a valid entry at the same epoch:
        same payload + new INDEPENDENT source -> corroborated; same
        payload + same source (or same dependency group) -> repeated
        (no corroboration credit); different payload -> contested
        (the entry stops answering). Otherwise a fresh entry is
        (re-)established. dep_group names the lineage group (Rev2
        Section 10): two sources sharing a group are one witness."""
        from ..kernel.evidence import observation_metadata
        metadata = observation_metadata(event_time=event_time, collected_at=collected_at,
                                        config=config, event_id=event_id)
        d = digest(payload)
        cur = self.lookup(key)
        group = dep_group if dep_group is not None else source
        with self.store.transaction():
            if cur is not None and cur.get("digest") == d:
                sources = cur.setdefault("sources", [cur["source"]])
                groups = cur.setdefault("dep_groups", [cur.get("dep_group",
                                                               cur["source"])])
                if source in sources or group in groups:
                    kind = "knowledge-repeated"
                else:
                    sources.append(source)
                    groups.append(group)
                    cur["corroborations"] = len(groups)
                    cur["confidence"] = max(cur["confidence"], confidence)
                    cur["verified"] = bool(cur.get("verified", True)
                                           or verified)
                    kind = "knowledge-corroborated"
                rec = cur
            elif cur is not None:
                cur["status"] = "contested"
                cur["conflicts"] = cur.get("conflicts", 0) + 1
                rec = cur
                kind = "knowledge-contested"
            else:
                old = self._entries.get(key)
                rec = {"key": key, "domain": domain, "payload": payload,
                       "digest": d, "source": source, "sources": [source],
                       "dep_group": group, "dep_groups": [group],
                       "cycle": cycle, "epoch": self.epoch(domain),
                       "confidence": float(confidence),
                       "verified": bool(verified),
                       "corroborations": 1, "conflicts": 0,
                       "uses": old["uses"] if old else 0,
                       "utility": old["utility"] if old else 0.0,
                       "status": "valid"}
                kind = "knowledge-consolidated"
                rec.update(metadata)
            if any(metadata[k] is not None for k in ('event_time', 'collected_at', 'config', 'event_id')):
                context = dict(source=source, dep_group=group, cycle=cycle, **metadata)
                contexts = rec.setdefault('observation_contexts', [])
                if context not in contexts:
                    contexts.append(context)
            self.store.put(self.KIND, key, rec)
            self.store.event(kind, key=key, domain=domain,
                             source=source, cycle=cycle,
                             epoch=rec["epoch"])
        self._entries[key] = rec
        self._touch()
        self._trim()
        return deepcopy(rec)

    def record_use(self, key, utility):
        e = deepcopy(self._entries.get(key))
        if e is None:
            return
        e["uses"] += 1
        e["utility"] += float(utility)
        with self.store.transaction():
            self.store.put(self.KIND, key, e)
        self._entries[key] = e

    def invalidate_domain(self, domain, reason, cycle):
        """Environmental change: bump the epoch so every entry of the
        domain stops answering. History (entries, journal) stays."""
        ep = self.epoch(domain) + 1
        with self.store.transaction():
            self.store.put(self.EPOCH_KIND, domain,
                           {"domain": domain, "epoch": ep})
            self.store.event("knowledge-invalidated", domain=domain,
                             epoch=ep, reason=reason, cycle=cycle)
        self._epochs[domain] = ep
        self._touch()
        return ep

    def valid_entries(self):
        if self._valid_cache is None:
            self._valid_cache = [k for k in self._entries
                                 if self.lookup(k) is not None]
        return list(self._valid_cache)

    def maintenance_cost(self):
        return len(self.valid_entries()) * self.maintenance_per_cycle


class ResearchService:
    """Research capability serving the organism's questions.

    investigate(key, domain) -> (payload, actual_cost). Must perform
    the real acquisition; actual_cost <= cost_cap.
    verify(key, domain, payload) -> confidence in [0, 1] or None to
    reject. Without a verifier results are retained as UNVERIFIED
    (flagged; excluded from answers when require_verified=True).

    `researchers` are capacity slots sharing ONE investigation
    capability (the callback). They scale throughput and are
    credited as the source of what they served; they are not
    independently developing research cells (doc 71, Track C1).

    Benefit across consumers is aggregated as max + (1 - overlap) *
    (sum - max): consumers' gains partly overlap (overlap=1: only
    the best counts; 0: fully independent). Questions declined on
    value keep a latent demand ledger (latent_ttl cycles) so later
    askers can accumulate enough value to justify investigation.
    """

    def __init__(self, store, budgets, authority, principal, budget_id,
                 kb, investigate, *, verify=None, capacity=2,
                 cost_cap=1000, cost_prior=None, retrieval_cost=5,
                 maintenance_horizon=10, intensity_floor=0.25,
                 ewma=0.3, surprise_factor=1.5, surprise_margin=0.02,
                 surprise_k=3, voi_gate=True, regulate=True,
                 detect_change=True, researchers=("r0",),
                 overlap=0.5, require_verified=False, latent_ttl=10):
        self.store, self.budgets, self.authority = store, budgets, authority
        self.principal, self.budget_id, self.kb = principal, budget_id, kb
        self.investigate, self.verify = investigate, verify
        self.capacity = int(capacity)
        self.cost_cap = int(cost_cap)
        self.cost_prior = float(cost_prior if cost_prior is not None
                                else cost_cap)
        self.retrieval_cost = int(retrieval_cost)
        self.maintenance_horizon = maintenance_horizon
        self.floor = intensity_floor
        self.ewma = ewma
        self.surprise_factor = surprise_factor
        self.surprise_margin = surprise_margin
        self.surprise_k = surprise_k
        self.voi_gate, self.regulate = voi_gate, regulate
        self.detect_change = detect_change
        self.researchers = list(researchers)
        self.overlap = float(overlap)
        self.require_verified = require_verified
        self.latent_ttl = latent_ttl
        self.latent = {}           # key -> declined demand ledger
        self.queue = {}            # key -> pending question
        self.intensity = 1.0
        self.calibration = {}      # domain -> realized/expected EWMA
        self.est_cost = {}         # domain -> investigation cost EWMA
        self.lam = 0.0             # unique-miss arrival EWMA
        self.lam_all = 0.0         # all-request arrival EWMA
        self.mu = 0.0              # completion EWMA
        self._cycle_req = self._cycle_miss = self._cycle_dup = 0
        self._cycle_unique = 0
        self.hits = self.misses = self.dups = self.declined = 0
        self.completed = 0
        self.latency = []
        self.subscribers = {}      # domain -> set(requesters)
        self._err = {}             # domain -> {"base", "series", "above"}
        self.lp = {}               # domain -> recent learning progress
        self._lp_max = 1e-9
        self.invalidations = []
        self.history = []
        self.activities = None  # trusted composition; never checkpoint Python owners

    # ---------------- governance ----------------
    def snapshot_state(self):
        """Policy state only; callbacks, authority and knowledge stay external."""
        fields = ("queue", "latent", "intensity", "calibration", "est_cost",
                  "lam", "lam_all", "mu", "_cycle_req", "_cycle_miss", "_cycle_dup",
                  "_cycle_unique", "hits", "misses", "dups", "declined", "completed",
                  "latency", "_err", "lp", "_lp_max", "invalidations", "history", "researchers")
        state = {k: deepcopy(getattr(self, k)) for k in fields}
        state["subscribers"] = {k: sorted(v) for k, v in self.subscribers.items()}
        return dict(version=1, state=state)

    def restore_state(self, saved):
        if saved.get("version") != 1:
            raise Refused("unsupported research state version")
        allowed = set(self.snapshot_state()["state"]) - {"subscribers"}
        for key, value in saved["state"].items():
            if key in allowed:
                setattr(self, key, deepcopy(value))
        self.subscribers = {k: set(v) for k, v in saved["state"].get("subscribers", {}).items()}

    def _governed(self, operation, target, cap, do):
        """Kernel governed boundary; do() -> (result, actual_cost).
        A failed investigation charges its cap (attempted work is
        expenditure) and is journaled as research-failed."""
        try:
            out = governed(
                self.store, self.budgets, self.authority, self.principal,
                self.budget_id, kind="effect", target=target,
                operation=operation, cap=cap, do=do,
                cost=lambda r: r[1], fail_cost=cap,
                journal=lambda r, a: ("research-op",
                                      {"operation": operation,
                                       "target": target}))
        except Refused:
            raise
        except BaseException:
            self.store.event("research-failed", operation=operation,
                             target=target, flops=int(cap))
            raise
        return out[0], max(0, min(int(cap), int(out[1])))

    # ---------------- valuation ----------------
    def aggregate(self, gains):
        """Combined benefit of several consumers' expected gains."""
        gains = [max(0.0, float(g)) for g in gains]
        if not gains:
            return 0.0
        top = max(gains)
        return top + (1.0 - self.overlap) * (sum(gains) - top)

    def value(self, domain, gains):
        """V(q) = c_d * aggregate(E[dU_i]) - C_research - C_maint.
        `gains` is one expected gain or a list (one per consumer).
        None preserves unknown value; no numeric estimate is fabricated."""
        if not isinstance(gains, (list, tuple)):
            gains = [gains]
        if any(gain is None for gain in gains):
            return None
        c = self.calibration.get(domain, 1.0)
        cost = self.est_cost.get(domain, self.cost_prior)
        maint = self.kb.maintenance_per_cycle * self.maintenance_horizon
        return c * self.aggregate(gains) - cost - maint

    # ---------------- requests ----------------
    def request_for_objective(self, requester, key, domain, expected_gain, cycle,
                              *, objective, revision, direction='reactive', intention=None):
        """Adopt exact-revision research through existing Activities and queue.

        Queue admission has no acquisition effects. A cached answer uses the
        existing governed retrieval path outside rollbackable admission work.
        """
        owner = self.activities
        if (owner is None or owner.store is not self.store
                or owner.runtime.principal != self.principal):
            raise Refused('scoped Activities owner required for objective research')
        with self.store.mutex:
            goal = owner.objective_ready(objective, revision)
            if (requester not in owner.runtime.scheduler.cells
                    or (goal['participants'] and requester not in goal['participants'])):
                raise Refused('available responsible research participant required')
            binding = dict(objective=objective, revision=revision,
                           intention=intention or 'research:' + digest([key, requester, objective, revision]))
            if key in self.queue and self.queue[key]['domain'] != domain:
                raise Refused('objective research question domain mismatch')
            previous = self.queue.get(key, {}).get('objective_bindings', {}).get(requester)
            if previous is not None:
                if previous != binding:
                    raise Refused('research waiter already has a different objective commitment')
                return dict(status='coalesced', key=key, intention=binding['intention'])
            cached = (self.kb.lookup(key, require_verified=True) if self.require_verified
                      else self.kb.lookup(key))
            if cached is not None:
                if self.store.db.in_transaction:
                    raise Refused('paid retrieval must be outside objective admission transaction')
                return self.request(requester, key, domain, expected_gain, cycle, direction)
            saved = self.snapshot_state()
            try:
                with self.store.transaction():
                    ticket = self.request(requester, key, domain, expected_gain, cycle, direction)
                    if ticket['status'] in {'queued', 'coalesced'}:
                        existing = self.store.find('activity-intention', id=binding['intention'])
                        if existing:
                            committed = owner._get('intention', binding['intention'])
                            if (committed.get('objective'), committed.get('objective_revision')) != (objective, revision):
                                raise Refused('research intention revision mismatch')
                        else:
                            owner.intention(binding['intention'], purpose=goal['purpose'],
                                resolution=goal['criteria'], objective=objective,
                                objective_revision=revision)
                        self.queue[key].setdefault('objective_bindings', {})[requester] = binding
                        ticket['intention'] = binding['intention']
                    return ticket
            except BaseException:
                self.restore_state(saved)
                raise

    def _revalidate_objective_waiters(self, question, cycle):
        bindings = question.get('objective_bindings') or {}
        if not bindings:
            return
        owner = self.activities
        if owner is None or owner.store is not self.store:
            raise Refused('objective research requires its restored Activities owner')
        waiters, gains = [], []
        with self.store.mutex:
            for waiter, gain in zip(question['waiters'], question['gains']):
                binding = bindings.get(waiter)
                try:
                    if binding:
                        goal = owner.objective_ready(binding['objective'], binding['revision'])
                        commitment = owner._get('intention', binding['intention'])
                        if ((commitment.get('objective'), commitment.get('objective_revision'))
                                != (binding['objective'], binding['revision'])
                                or waiter not in owner.runtime.scheduler.cells
                                or (goal['participants'] and waiter not in goal['participants'])):
                            raise Refused('research commitment or participant changed')
                except Refused as exc:
                    self.store.event('research-waiter-invalidated', key=question['key'],
                        requester=waiter, objective=binding['objective'], cycle=cycle, reason=str(exc))
                    bindings.pop(waiter, None)
                    continue
                waiters.append(waiter)
                gains.append(gain)
            question.update(waiters=waiters, gains=gains)

    def request(self, requester, key, domain, expected_gain, cycle,
                direction="reactive"):
        """Ask a question. Returns a ticket: answered (payload from
        the substrate, governed retrieval), queued, coalesced (joined
        an identical pending question), or declined (not currently
        worth its opportunity cost). Unknown expected gain is admitted only
        in an explicitly ungated exploratory profile (ADR 0025)."""
        if direction not in DIRECTIONS:
            raise Refused("unknown research direction")
        if expected_gain is None:
            if self.voi_gate or direction != 'exploratory':
                raise Refused('unknown benefit requires explicitly ungated exploratory research')
        else:
            expected_gain = float(expected_gain)
            if not math.isfinite(expected_gain):
                raise Refused('finite expected gain or explicit unknown required')
        self._cycle_req += 1
        self.subscribers.setdefault(domain, set()).add(requester)
        # Substrates written against the one-argument lookup (e.g.
        # frozen fixtures' no-retention arm) keep working.
        entry = (self.kb.lookup(key, require_verified=True)
                 if self.require_verified else self.kb.lookup(key))
        if entry is not None:
            self._governed("retrieve", key, self.retrieval_cost,
                           lambda: (None, self.retrieval_cost))
            self.hits += 1
            return {"status": "answered", "key": key,
                    "payload": entry["payload"], "epoch": entry["epoch"]}
        self.misses += 1
        self._cycle_miss += 1
        if key in self.queue:
            q = self.queue[key]
            if expected_gain is None and q['direction'] != 'exploratory':
                raise Refused('unknown benefit cannot join non-exploratory research')
            if requester not in q["waiters"]:
                q["waiters"].append(requester)
                q["gains"].append(expected_gain)
            self.dups += 1
            self._cycle_dup += 1
            return {"status": "coalesced", "key": key}
        waiters, gains = [requester], [expected_gain]
        if self.voi_gate:
            lat = self.latent.setdefault(key, {"domain": domain,
                                               "since": cycle,
                                               "gains": {}})
            lat["gains"][requester] = float(expected_gain)
            waiters = sorted(lat["gains"])
            gains = [lat["gains"][w] for w in waiters]
            v = self.value(domain, gains)
            if v <= 0:
                self.declined += 1
                self.store.event("research-declined", key=key,
                                 domain=domain, value=round(v, 3),
                                 askers=len(waiters), cycle=cycle)
                return {"status": "declined", "key": key, "value": v,
                        "askers": len(waiters)}
            del self.latent[key]   # accumulated demand now justifies it
        else:
            v = self.value(domain, gains)
        self._cycle_unique += 1
        self.queue[key] = {"key": key, "domain": domain,
                           "waiters": waiters, "gains": gains,
                           "asked": cycle, "direction": direction,
                           "epoch": self.kb.epoch(domain)}
        return {"status": "queued", "key": key, "value": v}

    def _effective_capacity(self):
        total = self.capacity * len(self.researchers)
        if not self.regulate:
            return total
        return max(1, int(math.ceil(self.intensity * total)))

    def step(self, cycle):
        """Serve the queue up to regulated capacity: highest value
        first, exploratory only from leftover capacity. Returns
        {delivered: [(requester, key, payload)], notifications:
        [(subscriber, domain, kind)], served, capacity}."""
        cap = self._effective_capacity()
        for key, question in list(self.queue.items()):
            self._revalidate_objective_waiters(question, cycle)
            if not question['waiters']:
                del self.queue[key]
                self.store.event('research-terminal', key=key, cycle=cycle,
                                 status='invalidated', reason='no current objective commitments')
        memo = {}
        for q in self.queue.values():
            if any(gain is None for gain in q['gains']) and (
                    self.voi_gate or q['direction'] != 'exploratory'):
                raise Refused('unknown research no longer has an exploratory admission profile')
            key = (q["domain"], tuple(q["gains"]))
            if key not in memo:
                memo[key] = self.value(q["domain"], q["gains"])
        def priority(q):
            value = memo[(q['domain'], tuple(q['gains']))]
            # Unknown is a separate bucket, never a numeric benefit estimate.
            return (_PRIORITY[q['direction']], value is None,
                    -value if value is not None else 0, q['asked'], q['key'])
        order = sorted(self.queue.values(), key=priority)
        delivered, notes, served = [], [], 0
        for q in order:
            if served >= cap:
                break
            key, dom = q["key"], q["domain"]
            epoch = self.kb.epoch(dom)
            if q.get("epoch", epoch) != epoch:
                del self.queue[key]
                self.store.event("research-invalidated", key=key, domain=dom,
                                 cycle=cycle, reason="context-changed-before-acquisition")
                continue
            attempted = False

            def do(key=key, dom=dom):
                nonlocal attempted
                attempted = True
                return self.investigate(key, dom)
            try:
                payload, actual = self._governed("investigate", key,
                                                 self.cost_cap, do)
            except Refused:
                if attempted:
                    del self.queue[key]
                    self.store.event("research-terminal", key=key, cycle=cycle,
                                     status="failed", reason="source-refused")
                    raise
                break  # unfunded: nothing else can run this cycle
            except BaseException:
                if attempted:
                    del self.queue[key]
                    self.store.event("research-terminal", key=key, cycle=cycle,
                                     status="failed", reason="acquisition-failed")
                raise
            served += 1
            del self.queue[key]
            prev = self.est_cost.get(dom, self.cost_prior)
            self.est_cost[dom] = (1 - self.ewma) * prev + self.ewma * actual
            slot = self.researchers[(served - 1) % len(self.researchers)]
            verified = self.verify is not None
            conf = 1.0 if not verified else self.verify(key, dom, payload)
            if self.kb.epoch(dom) != epoch:
                self.store.event("research-invalidated", key=key, domain=dom,
                                 cycle=cycle, reason="context-changed-during-acquisition")
                continue
            if conf is None:
                self.store.event("research-rejected", key=key,
                                 domain=dom, cycle=cycle)
                continue
            with self.store.mutex:
                self._revalidate_objective_waiters(q, cycle)
                if not q['waiters']:
                    self.store.event('research-terminal', key=key, cycle=cycle,
                                     status='invalidated', reason='objectives changed during acquisition')
                    continue
                self.kb.consolidate(key, dom, payload, source=slot,
                                    cycle=cycle, confidence=conf, verified=verified)
                self.completed += 1
                self.latency.append(cycle - q["asked"])
                for w in q["waiters"]:
                    delivered.append((w, key, payload))
            for s in sorted(self.subscribers.get(dom, ())):
                if s not in q["waiters"]:
                    notes.append((s, dom, "knowledge-updated"))
        self._close_cycle(cycle, served, cap)
        return {"delivered": delivered, "notifications": notes,
                "served": served, "capacity": cap}

    # ---------------- outcomes ----------------
    def feedback(self, domain, key, expected_gain, realized_gain):
        """Consumer reports what the knowledge actually delivered.
        Calibrates future valuation of this domain's questions."""
        self.kb.record_use(key, realized_gain)
        if expected_gain is not None and expected_gain > 0:
            ratio = max(0.0, float(realized_gain)) / float(expected_gain)
            prev = self.calibration.get(domain, 1.0)
            self.calibration[domain] = ((1 - self.ewma) * prev
                                        + self.ewma * min(ratio, 3.0))

    def observe_outcome(self, domain, error, cycle):
        """Consumers APPLYING the domain's current knowledge report
        their operational error (callers must not report outcomes of
        consumers that never used it: their error says nothing about
        the knowledge). Feeds
        learning progress (intensity) and change detection: error
        rising well above the post-knowledge baseline while the
        substrate still claims the domain is a contradiction ->
        invalidate the domain (back to school)."""
        st = self._err.setdefault(domain, {"base": None, "series": [],
                                           "above": 0})
        st["series"].append(float(error))
        s = st["series"]
        if len(s) >= 4:
            old = sum(s[-4:-2]) / 2
            new = sum(s[-2:]) / 2
            self.lp[domain] = max(0.0, (old - new) / old) if old > 0 else 0.0
            self._lp_max = max(self._lp_max, self.lp[domain])
        claimed = any(self.kb._entries[k]["domain"] == domain
                      for k in self.kb.valid_entries())
        if not claimed:
            st["base"], st["above"] = None, 0
            return False
        if st["base"] is None:
            st["base"] = float(error)
            return False
        thresh = st["base"] * self.surprise_factor + self.surprise_margin
        if error > thresh:
            st["above"] += 1
        else:
            # Baseline tracks normal outcomes only (EWMA), so a
            # genuine shift cannot drag its own reference upward.
            st["above"] = 0
            st["base"] = (1 - self.ewma) * st["base"] + self.ewma * error
        if self.detect_change and st["above"] >= self.surprise_k:
            self.kb.invalidate_domain(domain, "contradicted-by-outcomes",
                                      cycle)
            self.invalidations.append((cycle, domain))
            # The domain's gain calibration and cost estimate were
            # learned in the world that just changed: reset them to
            # priors, or stale-era disappointment would veto the very
            # re-research the change demands.
            self.calibration.pop(domain, None)
            self.est_cost.pop(domain, None)
            st["base"], st["above"] = None, 0
            return True
        return False

    # ---------------- regulation + diagnosis ----------------
    def _close_cycle(self, cycle, served, cap):
        for k in [k for k, v in self.latent.items()
                  if cycle - v["since"] >= self.latent_ttl]:
            del self.latent[k]     # stale latent demand expires
        a = self.ewma
        self.lam = (1 - a) * self.lam + a * self._cycle_unique
        self.lam_all = (1 - a) * self.lam_all + a * self._cycle_req
        self.mu = (1 - a) * self.mu + a * served
        miss_frac = (self._cycle_miss / self._cycle_req
                     if self._cycle_req else 0.0)
        lp_norm = (sum(self.lp.values()) / len(self.lp) / self._lp_max
                   if self.lp else 0.0)
        backlog = min(1.0, len(self.queue) / max(1, cap))
        drive = max(miss_frac, lp_norm, backlog)
        target = self.floor + (1 - self.floor) * drive
        self.intensity = (1 - a) * self.intensity + a * target
        self.history.append({
            "cycle": cycle, "intensity": round(self.intensity, 4),
            "miss_frac": round(miss_frac, 4), "lp": round(lp_norm, 4),
            "queue": len(self.queue), "served": served,
            "researchers": len(self.researchers),
            "cap_total": self.capacity * len(self.researchers),
            "rho": round(self.utilization(), 4),
            "dup_frac": round(self._cycle_dup / self._cycle_miss, 4)
            if self._cycle_miss else 0.0,
            "kb_valid": len(self.kb.valid_entries())})
        self._cycle_req = self._cycle_miss = self._cycle_dup = 0
        self._cycle_unique = 0

    def utilization(self):
        """rho over UNIQUE questions vs full (unregulated) capacity."""
        return self.lam / max(1, self.capacity * len(self.researchers))

    def pressure(self, window=3):
        """Diagnosis, not action. divide: unique demand exceeds full
        capacity for `window` cycles (persistent unique backlog, or
        rho > 1 with few duplicates); consolidate:
        overload driven by duplicates; reduce: idle and flat; reactivate:
        a recent invalidation; else steady."""
        h = self.history[-window:]
        if len(h) < window:
            return {"recommendation": "steady", "rho": self.utilization()}
        rho_hi = all(x["rho"] > 1.0 for x in h)
        # Persistent backlog of UNIQUE pending questions beyond full
        # capacity: latency is accumulating (L grows when rho > 1).
        backlog_hi = all(x["queue"] > x["cap_total"] for x in h)
        dup = sum(x["dup_frac"] for x in h) / window
        recent_inval = any(c >= h[0]["cycle"] for c, _ in self.invalidations)
        if recent_inval:
            rec = "reactivate"
        elif backlog_hi or (rho_hi and dup < 0.3):
            rec = "divide"
        elif rho_hi:
            rec = "consolidate"
        elif (all(x["rho"] < 0.25 for x in h) and all(x["lp"] < 0.1
                                                      for x in h)
              and len(self.researchers) > 1):
            rec = "reduce"
        else:
            rec = "steady"
        return {"recommendation": rec, "rho": self.utilization(),
                "dup_frac": dup, "intensity": self.intensity,
                "hit_rate": self.hits / max(1, self.hits + self.misses)}

    def add_researcher(self, rid, cost, cycle):
        """Governed division of the research capability."""
        if rid in self.researchers:
            raise Refused("researcher already exists")
        self._governed("spawn-researcher", rid, cost, lambda: (None, cost))
        self.researchers.append(rid)
        self.store.event("researcher-added", researcher=rid, cycle=cycle)

    def remove_researcher(self, rid, cost, cycle):
        """Governed retirement; the last researcher always remains."""
        if rid not in self.researchers or len(self.researchers) <= 1:
            raise Refused("cannot retire the last researcher")
        self._governed("retire-researcher", rid, cost, lambda: (None, cost))
        self.researchers.remove(rid)
        self.store.event("researcher-retired", researcher=rid, cycle=cycle)
