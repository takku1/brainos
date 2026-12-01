"""Self-directed creation (demo-only): a cyber node that thinks
"what do I need?", researches it, and creates it — together.

Pipeline (every step measured, journaled by the server):
  1. NEED      — a demonstrated deficiency: a campaign where even
                 the best node is weak, or a signal family no
                 formed node attends to. Not a timer, not a quota.
  2. RESEARCH  — gather the evidence: per-campaign best/own MSE,
                 formed-focus coverage across the population.
  3. PROPOSE   — a creation proposal naming the need, the
                 evidence, and the training curriculum (the child
                 starts BLANK; curriculum is what it will be
                 trained on, never an assigned identity).
  4. AGREE     — n nodes must agree. Each node votes from its own
                 measured view of the need (its own MSE on that
                 campaign). Quorum is configurable: 1-of-1 for a
                 lone founder, 2 in a small group, majority as the
                 population grows. Disagreement is recorded, and a
                 rejected proposal spawns nothing.
  5. SPAWN     — one blank child (fresh weights, no inherited
                 role, no inherited weights to copy a parent's
                 blind spots), registered in every Forest registry.
  6. TRAIN     — the child is trained on the deficiency's data
                 under a governed budget charge, then joins normal
                 population training; its identity forms (or not)
                 from its own measurements, like every node.

src/ is untouched: spawn mechanics reuse demo/division.py's
registry code; the framework itself still has no spawn mechanism.
"""
import hashlib
import math

from brainos.ecology.nets import TinyNet
from brainos.kernel.contracts import Refused

NEED_MEDIAN_MSE = 0.15   # median node above this = pop-level deficiency
VOTE_OWN_MSE = 0.25      # a node agrees only if ITS OWN deficiency
                         # is confident (> need bar): weak-but-unsure
                         # nodes abstain by voting no, so quorum can
                         # genuinely reject a researched need
MAX_POP = 8
COOLDOWN = 6             # cycles between creation attempts


def quorum_required(pop):
    """n-agreeing rule: 1 for a lone node, 2 for 2-4, majority 5+."""
    if pop <= 1:
        return 1
    if pop <= 4:
        return 2
    return pop // 2 + 1


def _seed(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return eff % (2 ** 31)


class CreationController:
    def __init__(self, registry, max_pop=MAX_POP):
        self.registry = registry      # DivisionController (registry)
        self.max_pop = max_pop  # int, or callable -> current cap
        self.last_attempt = -10 ** 9
        self.proposals = []           # accepted AND rejected, with votes
        self.creations = []

    def cap(self):
        return int(self.max_pop() if callable(self.max_pop)
                   else self.max_pop)

    # ---- research -------------------------------------------------
    def research(self, forest, competence):
        """Find the strongest demonstrated need, with evidence.
        competence = {net_id: {campaign: mse}} (science block)."""
        campaigns = {}
        for nid, per in (competence or {}).items():
            for camp, mse in (per or {}).items():
                if mse is not None:
                    campaigns.setdefault(camp, []).append((nid, mse))
        needs = []
        for camp, vals in campaigns.items():
            xs = sorted(v for _, v in vals)
            median = xs[len(xs) // 2]
            if median > NEED_MEDIAN_MSE:
                needs.append({"kind": "campaign-deficiency",
                              "campaign": camp, "best_mse": min(xs),
                              "median_mse": median,
                              "evidence": {n: round(v, 4)
                                           for n, v in vals}})
        if not needs:
            return None
        return max(needs, key=lambda d: d["median_mse"])

    # ---- agreement ------------------------------------------------
    def vote(self, forest, competence, need):
        """Each node votes from its OWN measured view only."""
        votes = {}
        for net in forest.nets:
            own = ((competence or {}).get(net.id) or {}).get(
                need["campaign"])
            votes[net.id] = bool(own is not None
                                 and own > VOTE_OWN_MSE)
        return votes

    # ---- propose -> agree -> spawn --------------------------------
    def attempt(self, forest, competence):
        """One creation cycle. Returns a proposal record (spawned
        or rejected), or None when there is no demonstrated need,
        the population is at cap, or cooldown has not elapsed."""
        if len(forest.nets) >= self.cap():
            return None
        if forest.cycle - self.last_attempt < COOLDOWN:
            return None
        need = self.research(forest, competence)
        if need is None:
            return None
        self.last_attempt = forest.cycle
        votes = self.vote(forest, competence, need)
        quorum = quorum_required(len(forest.nets))
        agreed = sum(1 for v in votes.values() if v)
        proposal = {"cycle": forest.cycle, "need": need,
                    "votes": votes, "agreed": agreed,
                    "quorum": quorum,
                    "curriculum": need["campaign"],
                    "spawned": None}
        if agreed >= quorum:
            prev_hw = getattr(self.registry, "_id_highwater", 0)
            child_id = self.registry._next_id(forest)
            child = TinyNet(child_id, 4, forest.nets[0].n_hidden,
                            _seed("creation", need["campaign"],
                                  forest.cycle))
            # Blank: fresh weights, no parent copy, no identity.
            child.curriculum = need["campaign"]
            # Sponsor = currently least-deficient node on this
            # campaign. Not a parent (child copies no weights); in
            # non-dynamic modes the sponsor gives the blank child
            # candidate intel links that must still earn activation.
            sponsor = min(
                forest.nets,
                key=lambda n: (need["evidence"].get(n.id) or 1e9))
            try:
                rec = self.registry.register_child(
                    forest, child, None, forest.cycle,
                    reason="created-for-need:" + need["campaign"],
                    evidence={"need": need["kind"],
                              "best_mse": need["best_mse"],
                              "sponsor": sponsor.id,
                              "agreed": agreed, "quorum": quorum})
            except Refused as exc:
                self.registry._id_highwater = prev_hw
                proposal["refused"] = str(exc)
            else:
                if getattr(forest, "edge_mode", None) != "dynamic":
                    from brainos.ecology.edges import EdgeAdapter
                    from brainos.ecology.topology import edge_seed
                    for src, tgt in ((sponsor.id, child_id),
                                     (child_id, sponsor.id)):
                        eid = "e%s->%s" % (src, tgt)
                        if eid not in forest.edges:
                            forest.edges[eid] = EdgeAdapter(
                                eid, src, tgt,
                                seed=edge_seed(forest.cycle, eid),
                                born_cycle=forest.cycle)
                proposal["spawned"] = child_id
                proposal["sponsor"] = sponsor.id
                proposal["lineage"] = rec
                self.creations.append(proposal)
        self.proposals.append(proposal)
        return proposal
