"""Responsibility routing: who trains on what (doc 90). Domain-free core.

Docs 66/75/86/89 found that cells differentiate when their TRAINING
DIET differs, and that an organization pays when each responsibility
is owned by the cells trained on it. The live loop instead let the
scheduler pick trainees for every campaign, so cells stayed near-
clones and hard campaigns plateaued (doc 76 follow-up review).

This router gives every campaign (regime) a small set of OWNERS. On a
campaign's cycle only its owners train. Ownership changes only by the
cheapest catalogue operations (doc 80), one move per rebalance, each
checked on the campaign's next visits and reverted if it made things
worse:

  inherit      a pruned / missing owner's campaigns go to the best
               remaining cell (heir)
  adopt        a cell owning nothing (newborn, or left idle) co-owns
               the campaign with the worst current error
  reassign     a non-owner is reliably better on a campaign than every
               owner (>= reassign_margin) -> it becomes the owner
  dedicate     (bud) a campaign stuck above stuck_err for
               stuck_visits visits whose owner also owns other campaigns:
               the owner KEEPS the stuck campaign (its training is the
               asset) and hands its other campaigns to the least-loaded
               cells, which relearn the easier work cheaply
  grow         a campaign still stuck whose owner is already dedicated
               to it: capacity, not diet, binds -> request growth
               (applied by the engine through governance)

No cell is spawned here (spawning stays with the caller); routing
only decides who trains on what. Domain-free: the caller passes a
WORLD with two methods,
    live()          -> iterable of live cell ids
    err(key, cell)  -> measured held-out error of `cell` on `key`
                       (None when unmeasured)
so any engine (Forest, Organization, ...) can be routed. A "grow"
move is returned as a request; applying it (governed) is the
caller's job.
"""

from .admission import admit_fairly

__all__ = ["ResponsibilityRouter"]


class ResponsibilityRouter:
    def __init__(self, enabled=True, rebalance_every=10,
                 grow_after=2, memory=None,
                 reassign_margin=0.10, stuck_err=0.2, stuck_visits=3,
                 revert_margin=0.05, verify_visits=2, max_owners=2):
        self.enabled = enabled
        self.rebalance_every = rebalance_every
        self.reassign_margin = reassign_margin
        self.stuck_err = stuck_err
        self.stuck_visits = stuck_visits
        self.revert_margin = revert_margin
        self.verify_visits = verify_visits
        self.max_owners = max_owners
        self.grow_after = grow_after   # stuck checks before growing
        # Optional contextual developmental memory (doc 91): reverted
        # moves become soft failure traces so the same futile move is
        # not re-tried every rebalance; confirmed moves weaken them.
        self.memory = memory
        self.stuck_dedicated = {}      # regime -> consecutive stuck checks
        self.owners = {}        # regime -> [cell ids]
        self.visits = {}        # regime -> [best owner error per visit]
        self.pending = []       # moves awaiting verification
        self.log = []           # applied / confirmed / reverted moves
        self.owner_cycles = 0   # owner-slots offered (owner, cycle)
        self.owner_trained = 0  # of those, actually trained

    # ---------------- persistence ----------------
    def snapshot_state(self):
        return {"enabled": self.enabled, "owners": self.owners,
                "config": {key: getattr(self, key) for key in (
                    "rebalance_every", "grow_after", "reassign_margin",
                    "stuck_err", "stuck_visits", "revert_margin",
                    "verify_visits", "max_owners")},
                "stuck_dedicated": dict(self.stuck_dedicated),
                "memory": (self.memory.snapshot_state()
                           if self.memory is not None else None),
                "visits": self.visits, "pending": self.pending,
                "log": self.log[-200:], "owner_cycles": self.owner_cycles,
                "owner_trained": self.owner_trained}

    def restore_state(self, d):
        self.enabled = d.get("enabled", True)
        for key in ("rebalance_every", "grow_after", "reassign_margin",
                    "stuck_err", "stuck_visits", "revert_margin",
                    "verify_visits", "max_owners"):
            if key in d.get("config", {}):
                setattr(self, key, d["config"][key])
        self.stuck_dedicated = dict(d.get("stuck_dedicated") or {})
        if self.memory is not None and d.get("memory"):
            self.memory.restore_state(d["memory"])
        self.owners = {k: list(v) for k, v in (d.get("owners") or {}).items()}
        self.visits = {k: list(v) for k, v in (d.get("visits") or {}).items()}
        self.pending = list(d.get("pending") or [])
        self.log = list(d.get("log") or [])
        self.owner_cycles = d.get("owner_cycles", 0)
        self.owner_trained = d.get("owner_trained", 0)

    # ---------------- helpers ----------------
    @staticmethod
    def _err(world, regime, cid):
        v = world.err(regime, cid)
        return v if v is not None and v == v and v != float("inf") else None

    def _load(self, cid):
        return sum(cid in o for o in self.owners.values())

    def _blocked(self, kind, regime, cycle):
        m = self.memory
        return m is not None and m.should_skip("route-" + kind, [regime],
                                               cycle, attempt_id=self._attempt_id(
                                                   kind, regime, cycle))

    @staticmethod
    def _attempt_id(kind, regime, cycle):
        return "router:%r" % ((kind, regime, cycle),)

    def _move(self, cycle, kind, regime, new, why, world, baseline=True):
        prev = list(self.owners.get(regime, []))
        self.owners[regime] = list(new)
        rec = {"cycle": cycle, "op": kind, "regime": regime, "from": prev,
               "to": list(new), "why": why}
        self.log.append(rec)
        del self.log[:-200]
        if baseline:
            base = self._best_owner_err(world, regime, prev)
            if base is not None:
                self.pending.append({"regime": regime, "prev": prev,
                                     "new": list(new), "baseline": base,
                                     "after": [], "cycle": cycle,
                                     "op": kind,
                                     "attempt_id": self._attempt_id(
                                         kind, regime, cycle)})
        return rec

    def _best_owner_err(self, world, regime, owners):
        errs = [self._err(world, regime, c) for c in owners]
        errs = [e for e in errs if e is not None]
        return min(errs) if errs else None

    # ---------------- per cycle ----------------
    def reconcile(self, world, cycle):
        """Reconcile lifecycle dependencies before routing or evaluating work."""
        live = set(world.live())
        valid = []
        for p in self.pending:
            if (set(p["prev"]) | set(p["new"])) - live \
                    or self.owners.get(p["regime"], []) != p["new"]:
                self.log.append({"cycle": cycle, "op": "invalidated",
                                 "regime": p["regime"], "why": "participants-or-owners-changed"})
            else:
                valid.append(p)
        self.pending = valid
        for key, owners in list(self.owners.items()):
            remaining = [c for c in owners if c in live]
            if not remaining and live:
                known = {c: self._err(world, key, c) for c in sorted(live)}
                measured = {c: e for c, e in known.items() if e is not None}
                remaining = [min(measured, key=measured.get) if measured else sorted(live)[0]]
            if remaining != owners:
                self.owners[key] = remaining
                self.log.append({"cycle": cycle, "op": "inherit", "regime": key,
                                 "from": owners, "to": remaining,
                                 "why": "owner left the live population"})
        del self.log[:-200]

    def trainees(self, world, regime, *, cycle=None, last_trained=None):
        """Owners of this campaign that are alive; None = let the
        scheduler pick (router off, or no owner known yet)."""
        if not self.enabled:
            return None
        if cycle is not None:
            self.reconcile(world, cycle)
        live = [c for c in self.owners.get(regime, []) if c in set(world.live())]
        if live and cycle is not None and last_trained is not None:
            candidates = [c for c in world.live() if self._load(c) == 0]
            live = admit_fairly(live, candidates, cycle=cycle,
                                last_served=last_trained)
        return live or None

    def observe(self, world, regime, cycle, trained):
        """After a cycle: record the campaign's best-owner error, count
        owner training, and verify pending moves on this campaign."""
        if not self.enabled:
            return
        self.reconcile(world, cycle)
        own = [c for c in self.owners.get(regime, []) if c in set(world.live())]
        self.owner_cycles += len(own)
        self.owner_trained += sum(1 for c in own if c in trained)
        e = self._best_owner_err(world, regime, own)
        if e is not None:
            self.visits.setdefault(regime, []).append(e)
            del self.visits[regime][:-20]
        keep = []
        for p in self.pending:
            if p["regime"] != regime or e is None:
                keep.append(p)
                continue
            p["after"].append(e)
            if len(p["after"]) < self.verify_visits:
                keep.append(p)
                continue
            mean = sum(p["after"]) / len(p["after"])
            rel = (mean - p["baseline"]) / p["baseline"] \
                if p["baseline"] else 0.0
            if mean > p["baseline"] * (1 + self.revert_margin):
                if self.memory is not None:
                    self.memory.record_failure("route-" + p["op"],
                                               [regime], cycle, rel,
                                               evidence_id=p.get("attempt_id"))
                self.owners[regime] = list(p["prev"])
                self.log.append({"cycle": cycle, "op": "revert",
                                 "regime": regime, "from": p["new"],
                                 "to": p["prev"],
                                 "why": "error %.3f after %s vs %.3f before"
                                 % (mean, p["op"], p["baseline"])})
            else:
                if self.memory is not None:
                    self.memory.record_success("route-" + p["op"],
                                               [regime], cycle, rel,
                                               attempt_id=p.get("attempt_id"))
                self.log.append({"cycle": cycle, "op": "confirm",
                                 "regime": regime, "to": p["new"],
                                 "why": "error %.3f vs %.3f before"
                                 % (mean, p["baseline"])})
        self.pending = keep

    def rebalance(self, world, regimes, cycle):
        """At most one ownership move per call, cheapest first."""
        if not self.enabled:
            return None
        self.reconcile(world, cycle)
        if cycle % self.rebalance_every:
            return None
        live = list(world.live())
        if not live:
            return None
        # 0. initialise: each campaign owned by its current best cell
        for r in regimes:
            if r not in self.owners:
                errs = {c: self._err(world, r, c) for c in live}
                known = {c: v for c, v in errs.items() if v is not None}
                if known:
                    self.owners[r] = [min(known, key=known.get)]
        busy = {r for p in self.pending for r in [p["regime"]]}
        # 1. inherit: dead owners hand campaigns to the best live cell
        for r in regimes:
            own = self.owners.get(r, [])
            alive = [c for c in own if c in set(world.live())]
            if own and not alive:
                errs = {c: self._err(world, r, c) for c in live}
                known = {c: v for c, v in errs.items() if v is not None}
                heir = min(known, key=known.get) if known else live[0]
                return self._move(cycle, "inherit", r, [heir],
                                  "owners %s left the population" % own,
                                  world, baseline=False)
            if len(alive) < len(own):
                self.owners[r] = alive
        # 2. adopt: an unowned cell co-owns the campaign with the worst
        #    error that still has room
        unowned = [c for c in live if self._load(c) == 0]
        if unowned:
            room = [r for r in regimes if r in self.owners
                    and r not in busy
                    and len(self.owners[r]) < self.max_owners]
            scored = [(self._best_owner_err(world, r, self.owners[r]), r)
                      for r in room]
            scored = [(e, r) for e, r in scored if e is not None]
            scored = [(e, r) for e, r in scored
                      if not self._blocked("adopt", r, cycle)]
            if scored:
                e, r = max(scored)
                return self._move(cycle, "adopt", r,
                                  self.owners[r] + [unowned[0]],
                                  "%s owned nothing; %s has the worst "
                                  "error (%.3f)" % (unowned[0], r, e),
                                  world)
        # 3. reassign: a non-owner reliably better than every owner
        for r in regimes:
            if r in busy or r not in self.owners:
                continue
            ob = self._best_owner_err(world, r, self.owners[r])
            if ob is None:
                continue
            errs = {c: self._err(world, r, c) for c in live
                    if c not in self.owners[r]}
            known = {c: v for c, v in errs.items() if v is not None}
            if known:
                c = min(known, key=known.get)
                if known[c] < ob * (1 - self.reassign_margin) and \
                        not self._blocked("reassign", r, cycle):
                    return self._move(cycle, "reassign", r, [c],
                                      "%s %.3f beats owners %.3f by >= %d%%"
                                      % (c, known[c], ob,
                                         self.reassign_margin * 100),
                                      world)
        # 4. dedicate (bud): the stuck campaign's owner sheds its OTHER
        #    campaigns; 5. grow: already dedicated and still stuck
        for r in regimes:
            if r in busy or r not in self.owners:
                continue
            v = self.visits.get(r, [])[-self.stuck_visits:]
            if len(v) < self.stuck_visits or min(v) <= self.stuck_err \
                    or v[-1] < v[0] * 0.95:
                self.stuck_dedicated.pop(r, None)
                continue
            own = [c for c in self.owners[r] if c in set(world.live())]
            shared = [c for c in own if self._load(c) > 1]
            if shared and not self._blocked("dedicate", r, cycle):
                keeper = shared[0]
                others = [q for q, o in self.owners.items()
                          if keeper in o and q != r and q not in busy]
                # The trigger campaign r is not the one being moved. Protect
                # q's existing trial too, so another stuck owner cannot hand
                # it back before its actual verification visits arrive.
                if not others:
                    continue
                q = others[0]
                cands = [c for c in live if c != keeper]
                if not cands:
                    continue
                to = min(cands, key=lambda x: (
                    self._load(x), self._err(world, q, x) or 9.9))
                new = [to if c == keeper else c for c in self.owners[q]]
                new = list(dict.fromkeys(new))
                return self._move(cycle, "dedicate", q, new,
                                  "%s stuck at %.3f for %d visits: its "
                                  "owner %s keeps it and hands %s to %s"
                                  % (r, v[-1], len(v), keeper, q, to),
                                  world)
            n = self.stuck_dedicated.get(r, 0) + 1
            self.stuck_dedicated[r] = n
            if n >= self.grow_after and own:
                self.stuck_dedicated[r] = 0
                rec = {"cycle": cycle, "op": "grow", "regime": r,
                       "from": own, "to": own, "cell": own[0],
                       "why": "%s stuck at %.3f with a dedicated owner: "
                              "capacity binds" % (r, v[-1])}
                self.log.append(rec)
                del self.log[:-200]
                return rec
        return None

    def block(self, world):
        """Read-only view for the snapshot."""
        return {
            "enabled": self.enabled,
            "owners": {r: [c for c in o] for r, o in self.owners.items()},
            "load": {c: self._load(c) for c in world.live()},
            "pending": [{"regime": p["regime"], "op": p["op"],
                         "after": len(p["after"])} for p in self.pending],
            "recent": self.log[-12:],
            "memory": (self.memory.summary(0)
                       if self.memory is not None else None),
            "owner_learning_fraction": (self.owner_trained
                                        / self.owner_cycles
                                        if self.owner_cycles else None)}
