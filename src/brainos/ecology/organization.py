"""Organization: every way cells change, as one generalized substrate.

Doc 80. Domain-free. An Organization holds cells (any learner with
the TinyNet-style API: predict, train, evaluate, snapshot, restore,
n_hidden, n_in, flops; grow/shrink optional), RESPONSIBILITIES (what
each cell is answerable for), LINKS between cells, an ARCHIVE of
dormant / retired cells, LINEAGE, and a monotonic id allocator.

Structural change happens only through named OPERATIONS from one
CATALOGUE. Each operation records what pressure it answers, what it
does to the organization, its cost, how it is judged, and how it is
reversed. `trial` applies any operation transactionally: evaluate
before, apply, evaluate after, keep only if it pays by a margin,
otherwise roll back; compute spent is kept either way (attempted
development is expenditure).

The caller supplies, never this module:
- `factory(cell_id, n_in, n_hidden, seed)` to build a new cell;
- `data(key, tag, n)` -> [(x, y)] for a responsibility (inputs are
  used for distillation even when labels are absent);
- the evaluation used by `trial`;
- WHEN to apply an operation (cognition.regulation decides).

Responsibility forms (per key):
    owner      one cell answers                    {"cell": id}
    ensemble   weighted average of cells           {"weights": {id: w}}
    context    a cell per context label            {"context": {ctx: id},
                                                    "default": id}
"""
import copy
import random

from ..kernel.contracts import Refused

__all__ = ["Organization", "CATALOGUE", "OperationSpec", "FAMILIES"]

FAMILIES = ("creation", "consolidation", "capacity", "responsibility",
            "transfer", "lifecycle", "connectivity", "population",
            "exploration")


class OperationSpec(dict):
    """Catalogue entry (a dict, JSON-safe)."""


def _spec(name, family, pressure, effect, cost, accept, reverse,
          growth, analogs, implemented=True, why_not=None):
    return OperationSpec(name=name, family=family, pressure=pressure,
                         effect=effect, cost=cost, accept=accept,
                         reverse=reverse, growth=growth, analogs=analogs,
                         implemented=implemented, why_not=why_not)


CATALOGUE = {s["name"]: s for s in [
    # ---------------- creation ----------------
    _spec("spawn-blank", "creation",
          "unmet responsibility, or persistent unresolved disagreement "
          "that no existing cell can fix (doc 77)",
          "new uncommitted cell; optionally takes named responsibilities",
          "creation + training to competence + maintenance",
          "after its trial window it beats the previous owner on held-"
          "out data by margin, or covers an uncovered responsibility",
          "retire the child; responsibilities return to previous owners",
          True, "stem-cell differentiation; neurogenesis; progressive "
          "networks (Rusu et al. 2016)"),
    _spec("clone", "creation",
          "load on one cell exceeds its capacity for identical work; "
          "redundancy needed for critical responsibility",
          "exact copy of a cell (weights, gains), new id, no "
          "responsibilities moved",
          "creation + full maintenance of a duplicate",
          "duplicate earns its keep (throughput or redundancy value > "
          "upkeep), else it is retired",
          "retire the clone", True,
          "mitosis without differentiation; replication for fault "
          "tolerance"),
    _spec("bud", "creation",
          "a cell's responsibilities interfere (negative transfer) and "
          "one subset can leave while the parent keeps the rest",
          "asymmetric division: child copies parent and takes a subset; "
          "parent keeps the remainder and its id",
          "copy + both continue training",
          "joint held-out error of parent+child beats parent alone "
          "after the trial window",
          "merge child back (absorb) or retire child and return subset",
          True, "asymmetric stem-cell division; yeast budding; "
          "corporate spin-off"),
    _spec("split", "creation",
          "sustained interference across a cell's responsibilities "
          "(lookahead transfer < 0, doc 67)",
          "symmetric fission: parent replaced by two children "
          "partitioning its responsibilities; parent archived",
          "two copies + training; parent upkeep released",
          "children beat continued parent by margin (budget-matched "
          "trial, doc 67)",
          "restore the archived parent with its responsibilities",
          True, "binary fission; task grouping (Standley et al. 2020; "
          "Fifty et al. 2021)"),
    _spec("regenerate", "creation",
          "a retired cell's responsibilities are still deficient "
          "after redistribution",
          "new cell initialized from the retired cell's archived "
          "weights (or blank) takes them back",
          "creation (+ training)",
          "deficiency closes within the trial window",
          "retire the regenerated cell", True,
          "tissue regeneration; replacing a departed specialist"),
    _spec("recombine", "creation",
          "two cells each solve part of a problem that neither solves "
          "alone (complementary errors)",
          "new child distilled from BOTH parents on the union of their "
          "responsibilities; parents keep theirs during the trial",
          "creation + distillation compute",
          "child beats both parents on the union by margin",
          "retire the child", True,
          "sexual recombination / crossover; ensemble distillation "
          "(Hinton et al. 2015)"),
    # ---------------- consolidation ----------------
    _spec("merge", "consolidation",
          "two cells are functionally equivalent or their "
          "responsibilities cooperate strongly (positive transfer); "
          "upkeep of two is not justified",
          "one new cell distilled from both on the union; both parents "
          "archived",
          "distillation; then ONE cell's upkeep",
          "merged cell is no worse than the parents on every "
          "responsibility (within tolerance) at lower upkeep",
          "restore both parents from the archive", False,
          "cell fusion; model merging via distillation; corporate "
          "merger"),
    _spec("absorb", "consolidation",
          "a cell's responsibilities can be served by another with "
          "spare capacity at lower total cost",
          "keeper distills the absorbed cell's responsibilities from it; "
          "absorbed cell retires; keeper inherits its links",
          "distillation; upkeep of one cell released",
          "keeper's error on the absorbed responsibilities within "
          "tolerance of the absorbed cell's",
          "regenerate the absorbed cell from the archive", False,
          "phagocytosis of function; acquisition"),
    _spec("factorize", "consolidation",
          "several cells repeatedly learn the same sub-computation",
          "extract the shared computation into one reusable component "
          "used by all",
          "extraction + retraining of dependents",
          "dependents keep accuracy at lower total cost; the "
          "component transfers to new tasks",
          "re-inline the component", False,
          "shared trunks in multi-task nets; neural reuse (Anderson "
          "2010)", implemented=False,
          why_not="needs a compositional representation; TinyNet has "
          "no separable sub-computations (doc 71 Track D)"),
    # ---------------- capacity ----------------
    _spec("grow", "capacity",
          "a cell is saturated: training error plateaus above target "
          "and gain per flop is positive (capacity, not data, binds)",
          "add hidden units that start near-silent (function preserved "
          "at birth)",
          "larger upkeep per sample",
          "gain per flop after growth beats before",
          "shrink back by the added units", True,
          "Net2Net function-preserving growth (Chen et al. 2016); "
          "dendritic growth"),
    _spec("shrink", "capacity",
          "low-salience units: capacity is paid for but unused",
          "remove the least salient hidden units",
          "saves upkeep; small accuracy risk",
          "held-out error within tolerance at lower upkeep",
          "restore the snapshot (rollback)", False,
          "synaptic pruning; magnitude pruning (Han et al. 2015)"),
    _spec("branch", "capacity", "parallel internal processing may help",
          "add independent parallel residual paths", "two branch matrices and execution",
          "beats continuation and cost gate", "restore snapshot", True,
          "parallel residual pathways"),
    _spec("bottleneck", "capacity", "a compact hierarchy may improve representation",
          "distill into two dense tanh hidden layers", "teacher inference and candidate training",
          "beats trained continuation on held-out evidence", "restore snapshot", True,
          "two-hidden-layer representation learning"),
    _spec("deepen", "capacity", "representation mismatch is a hypothesis",
          "append an identity-initialized nonlinear residual block",
          "quadratic width-dependent training and maintenance",
          "beats trained continuation on held-out evidence",
          "restore snapshot", True, "identity residual network morphism"),
    _spec("flatten", "capacity", "depth may be unnecessary",
          "remove final residual block", "lower execution and maintenance",
          "beats trained continuation", "restore snapshot", False,
          "structural compression"),
    # ---------------- responsibility ----------------
    _spec("reassign", "responsibility",
          "another cell is reliably more accurate on a responsibility "
          "(doc 77 'reweight' with a clear winner)",
          "move a responsibility to another cell (migration)",
          "nearly free; the new owner may need training",
          "new owner's error lower by margin",
          "move it back", False,
          "task migration; job rotation"),
    _spec("specialize", "responsibility",
          "each cell is right under different conditions (doc 77 "
          "'specialize')",
          "route a responsibility by context to different cells",
          "free structurally; needs a context signal",
          "context routing beats the best single owner",
          "collapse to the best single owner", False,
          "contextual gating; mixture of experts (Jacobs et al. 1991)"),
    _spec("generalize", "responsibility",
          "a context-specialized split no longer pays (contexts merged "
          "or one specialist dominates everywhere)",
          "collapse context routing to one owner (dedifferentiation)",
          "free", "single owner no worse than the routing",
          "restore the routing", False,
          "dedifferentiation; generalist reversion"),
    _spec("reweight", "responsibility",
          "several cells are partially right; none dominates",
          "ensemble the responsibility with reliability weights",
          "every weighted cell runs on that responsibility",
          "weighted ensemble beats the best member",
          "restore previous weights", False,
          "weighted majority (Littlestone & Warmuth 1994); "
          "population coding"),
    _spec("delegate", "responsibility",
          "an owner is temporarily overloaded or unavailable",
          "responsibility handed to another cell until an expiry",
          "upkeep moves with it",
          "service maintained during the window",
          "automatic return at expiry", False,
          "delegation; temporary task transfer"),
    # ---------------- transfer ----------------
    _spec("teach", "transfer",
          "a student is worse than a peer on a responsibility it owns "
          "and the peer can transfer (doc 19)",
          "student trains on the teacher's outputs for that "
          "responsibility (distillation; labels not needed)",
          "teacher inference + student training",
          "student's own error improves by margin (measured alone)",
          "restore the student's snapshot", False,
          "distillation (Hinton et al. 2015); apprenticeship"),
    _spec("inherit", "transfer",
          "a new or regenerated cell faces a responsibility an "
          "ancestor already mastered",
          "initialize from the ancestor's archived weights",
          "copy cost only",
          "time to competence beats blank start (doc 69: 0.20x cost)",
          "reinitialize blank", False,
          "cultural inheritance; transfer initialization"),
    # ---------------- lifecycle ----------------
    _spec("dormant", "lifecycle",
          "a cell's value is low NOW but likely to be needed again "
          "(seasonal / recurrent demand)",
          "snapshot to archive, stop compute and upkeep; keeps id and "
          "responsibilities pointer for reactivation",
          "rebuild-on-wake cost later",
          "upkeep saved > expected rebuild cost x reuse probability "
          "(valuation.lifecycle_costs)",
          "wake", False,
          "quiescence (G0 phase); hibernation"),
    _spec("wake", "lifecycle",
          "demand returns for a dormant cell's responsibilities",
          "restore from archive; responsibilities reattached",
          "upkeep resumes",
          "restored cell is competent without retraining from scratch",
          "dormant again", False, "reactivation from quiescence"),
    _spec("retire", "lifecycle",
          "no demonstrated marginal value over a window, and no "
          "expected reuse",
          "archive permanently; responsibilities go to named heirs; "
          "id never reused",
          "loses the cell; saves upkeep",
          "organization error within tolerance after removal",
          "regenerate from archive", False,
          "apoptosis (programmed cell death)"),
    _spec("quarantine", "lifecycle",
          "a cell diverges (non-finite or exploding error) or its "
          "outputs are contradicted by outcomes",
          "cell keeps its weights but loses responsibilities and links "
          "until diagnosed",
          "upkeep of an idle cell",
          "after diagnosis: rollback, retrain, or retire",
          "release from quarantine", False,
          "immune isolation; circuit breaker"),
    _spec("rollback", "lifecycle",
          "a change made a cell worse (failed trial, divergence)",
          "restore a cell's previous snapshot; spent compute is kept",
          "free (state only)",
          "error returns to the pre-change level",
          "re-apply the change", False,
          "error correction; transaction rollback"),
    # ---------------- connectivity ----------------
    _spec("connect", "connectivity",
          "a cell's errors are predictable from another cell's outputs "
          "(consultation would help, doc 09 gate)",
          "form a link source -> target with a weight",
          "message inference each use",
          "removal delta > 0 and value per flop beats training (doc 76)",
          "disconnect", False,
          "synaptogenesis; forming a working relationship"),
    _spec("strengthen", "connectivity",
          "a link's measured value per flop is high",
          "increase its weight", "free", "value rises", "weaken", False,
          "long-term potentiation (Hebbian strengthening)"),
    _spec("weaken", "connectivity",
          "a link's value per flop is low",
          "decrease its weight", "free", "no loss of value", "strengthen",
          False, "long-term depression"),
    _spec("disconnect", "connectivity",
          "a link has no measured value (removal delta <= 0)",
          "remove the link", "saves message cost",
          "target error unchanged", "connect", False,
          "synaptic pruning"),
    _spec("recruit-coalition", "connectivity",
          "a responsibility temporarily needs more than its owner "
          "(surge, novel case)",
          "temporary assembly: several cells serve it as an ensemble "
          "until expiry", "every member runs on it",
          "coalition beats owner alone during the surge",
          "dissolve at expiry", False,
          "cell assemblies (Hebb 1949); task forces",
          implemented=False,
          why_not="needs the live runtime's time and expiry handling "
          "(doc 71 A0); reweight + delegate cover the static case"),
    # ---------------- population ----------------
    _spec("colony-split", "population",
          "two groups of cells serve disjoint demands with no "
          "cross-group value",
          "split into two organizations with separate budgets",
          "duplicated overheads", "both colonies sustain their outcomes",
          "colony-merge", True, "colony fission (social insects); "
          "spin-out", implemented=False,
          why_not="needs multi-budget runtime (doc 71 A0)"),
    _spec("colony-merge", "population",
          "two organizations duplicate capabilities or depend on each "
          "other heavily",
          "merge into one organization", "integration cost",
          "merged outcome per flop beats the pair",
          "colony-split", False, "colony fusion; merger",
          implemented=False,
          why_not="needs multi-budget runtime (doc 71 A0)"),
    # ---------------- exploration ----------------
    _spec("mutate", "exploration",
          "learning has stalled (plateau) and alternatives are "
          "unknown",
          "perturbed copy of a cell (weights + noise) tried against "
          "the original",
          "creation + trial compute",
          "the variant beats the original by margin; otherwise "
          "discarded",
          "discard the variant", True,
          "mutation + selection; perturbation-based search"),
]}


class Organization:
    def __init__(self, factory, data, n_in, rng_seed=0):
        self.factory = factory
        self.data = data
        self.n_in = n_in
        self.cells = {}
        self.resp = {}          # key -> owner/ensemble/context record
        self.links = {}         # (source, target) -> weight
        self.archive = {}       # id -> {"snapshot", "state", "resp"}
        self.lineage = []
        self.ops = []
        self.quarantined = set()
        self.delegations = {}   # key -> (previous record, expiry)
        self._next = 0
        self.rng = random.Random(rng_seed)
        self.flops = 0
        self._by_cell = {}    # cell id -> set of responsibility keys

    # ---------------- ids, cells, routing ----------------
    def _id(self):
        cid = "c%d" % self._next
        self._next += 1
        return cid

    def add_cell(self, n_hidden, seed, keys=(), cell_id=None):
        cid = cell_id or self._id()
        if cid in self.cells or cid in self.archive:
            raise ValueError("cell identity already exists")
        if cell_id:
            self._next = max(self._next, int(cell_id[1:]) + 1)
        self.cells[cid] = self.factory(cid, self.n_in, n_hidden, seed)
        for k in keys:
            self._set_resp(k, {"cell": cid})
        return cid

    def owners(self, key):
        return self._record_owners(self.resp[key])

    @staticmethod
    def _record_owners(r):
        if "cell" in r:
            return {r["cell"]}
        if "weights" in r:
            return set(r["weights"])
        return set(r["context"].values()) | {r["default"]}

    def _set_resp(self, key, record):
        old = self.resp.get(key)
        if old is not None:
            for c in self.owners(key):
                s = self._by_cell.get(c)
                if s is not None:
                    s.discard(key)
        self.resp[key] = record
        for c in self.owners(key):
            self._by_cell.setdefault(c, set()).add(key)

    def _rebuild_index(self):
        self._by_cell = {}
        for k in self.resp:
            for c in self.owners(k):
                self._by_cell.setdefault(c, set()).add(k)

    def keys_of(self, cid):
        s = self._by_cell.get(cid)
        if s is None:
            # Index predates this process (unpickled state) or cell
            # unknown: fall back to the scan, then index the result.
            found = sorted(k for k in self.resp if cid in self.owners(k))
            if found:
                self._by_cell[cid] = set(found)
            return found
        return sorted(s)

    def predict(self, key, x, context=None):
        r = self.resp[key]
        if "cell" in r:
            return self.cells[r["cell"]].predict(x)
        if "weights" in r:
            tot = sum(r["weights"].values()) or 1.0
            return sum(w * self.cells[c].predict(x)
                       for c, w in r["weights"].items()) / tot
        cid = r["context"].get(context, r["default"])
        return self.cells[cid].predict(x)

    def error(self, key, data, context_of=None):
        se = 0.0
        for i, (x, y) in enumerate(data):
            ctx = context_of(i, x) if context_of else None
            se += (self.predict(key, x, ctx) - y) ** 2
        return se / max(1, len(data))

    def _clone_net(self, cid, new_id):
        src = self.cells[cid]
        c = self.factory(new_id, src.n_in, src.n_hidden, 0)
        c.restore(src.snapshot())
        return c

    def _train(self, cid, data, epochs, lr):
        net = self.cells[cid]
        before = net.flops
        if data:
            net.train(data, epochs, lr)
        self.flops += net.flops - before

    def _distill_set(self, teacher_id, keys, n, tag):
        t = self.cells[teacher_id]
        out = []
        for k in keys:
            out += [(x, t.predict(x)) for x, _ in self.data(k, tag, n)]
        # teacher inference is compute too
        per = (t.n_params() if getattr(t, "dense", None) is not None or getattr(t, "blocks", [])
               else t.n_in * t.n_hidden + 2 * t.n_hidden + 1)
        self.flops += len(out) * per
        return out

    def _record(self, op, **fields):
        rec = dict(op=op, **fields)
        self.ops.append(rec)
        return rec

    def _archive(self, cid, state):
        for key, (previous, _) in list(self.delegations.items()):
            if cid in self._record_owners(previous):
                del self.delegations[key]
                self._record("delegation-invalidated", key=key, cell=cid,
                             reason="return-owner-archived")
        mem = getattr(self, "memory", None)
        if mem is not None:
            # latent trace (doc 91): compressed weights + served keys +
            # why the unit left; logical time = operation count unless
            # the caller sets memory_time (e.g. the loop's window)
            mem.archive_unit(cid, self.cells[cid].snapshot(),
                             self.keys_of(cid),
                             getattr(self, "memory_time", len(self.ops)),
                             reason=state)
        self.archive[cid] = {"snapshot": self.cells[cid].snapshot(),
                             "n_hidden": self.cells[cid].n_hidden,
                             "state": state, "resp": self.keys_of(cid)}
        del self.cells[cid]
        self._by_cell.pop(cid, None)
        for lk in [lk for lk in self.links if cid in lk]:
            del self.links[lk]

    def _move(self, keys, to):
        for k in keys:
            self._set_resp(k, {"cell": to})

    # ---------------- creation ----------------
    def spawn_blank(self, n_hidden, seed, keys=(), parent=None,
                    reason="", train=None):
        cid = self.add_cell(n_hidden, seed)
        self._move(keys, cid)
        if train:
            self._train(cid, *train)
        self.lineage.append({"child": cid, "parent": parent,
                             "op": "spawn-blank", "reason": reason})
        return self._record("spawn-blank", cell=cid, keys=list(keys))

    def clone(self, cid, reason=""):
        new = self._id()
        self.cells[new] = self._clone_net(cid, new)
        self.lineage.append({"child": new, "parent": cid, "op": "clone",
                             "reason": reason})
        return self._record("clone", parent=cid, cell=new)

    def bud(self, cid, keys, reason=""):
        keys = [k for k in keys if k in self.keys_of(cid)]
        if not keys or len(keys) == len(self.keys_of(cid)):
            raise ValueError("bud needs a proper subset of the parent's "
                             "responsibilities")
        new = self._id()
        self.cells[new] = self._clone_net(cid, new)
        self._move(keys, new)
        self.lineage.append({"child": new, "parent": cid, "op": "bud",
                             "reason": reason, "keys": keys})
        return self._record("bud", parent=cid, cell=new, keys=keys)

    def split(self, cid, groups, reason=""):
        mine = set(self.keys_of(cid))
        flat = [k for g in groups for k in g]
        if set(flat) != mine or len(flat) != len(mine) or len(groups) < 2:
            raise ValueError("split groups must partition the parent's "
                             "responsibilities")
        kids = []
        for g in groups:
            new = self._id()
            self.cells[new] = self._clone_net(cid, new)
            self._move(g, new)
            kids.append(new)
            self.lineage.append({"child": new, "parent": cid,
                                 "op": "split", "reason": reason,
                                 "keys": list(g)})
        self._archive(cid, "split")
        return self._record("split", parent=cid, cells=kids,
                            groups=[list(g) for g in groups])

    def regenerate(self, retired_id, keys=None, reason=""):
        a = self.archive.get(retired_id)
        if a is None:
            raise ValueError("no archived cell")
        new = self._id()
        net = self.factory(new, self.n_in, a["n_hidden"], 0)
        net.restore(a["snapshot"])
        self.cells[new] = net
        self._move(keys if keys is not None else a["resp"], new)
        self.lineage.append({"child": new, "parent": retired_id,
                             "op": "regenerate", "reason": reason})
        return self._record("regenerate", source=retired_id, cell=new)

    def recombine(self, a, b, n_hidden, seed, n=120, epochs=10, lr=0.05,
                  reason=""):
        new = self.add_cell(n_hidden, seed)
        data = (self._distill_set(a, self.keys_of(a), n, "distill")
                + self._distill_set(b, self.keys_of(b), n, "distill"))
        self._train(new, data, epochs, lr)
        self.lineage.append({"child": new, "parents": [a, b],
                             "op": "recombine", "reason": reason})
        return self._record("recombine", parents=[a, b], cell=new)

    # ---------------- consolidation ----------------
    def merge(self, a, b, n=120, epochs=10, lr=0.05, reason=""):
        keys = sorted(set(self.keys_of(a)) | set(self.keys_of(b)))
        data = (self._distill_set(a, self.keys_of(a), n, "distill")
                + self._distill_set(b, self.keys_of(b), n, "distill"))
        new = self._id()
        base = a if self.cells[a].n_hidden >= self.cells[b].n_hidden else b
        self.cells[new] = self._clone_net(base, new)
        self._train(new, data, epochs, lr)
        self._move(keys, new)
        self._archive(a, "merged")
        self._archive(b, "merged")
        self.lineage.append({"child": new, "parents": [a, b],
                             "op": "merge", "reason": reason})
        return self._record("merge", parents=[a, b], cell=new, keys=keys)

    def absorb(self, keeper, absorbed, n=120, epochs=10, lr=0.05,
               reason=""):
        keys = self.keys_of(absorbed)
        data = self._distill_set(absorbed, keys, n, "distill")
        data += self._distill_set(keeper, self.keys_of(keeper), n,
                                  "rehearse")   # do not forget own work
        self._train(keeper, data, epochs, lr)
        for (s, t), w in list(self.links.items()):
            if absorbed in (s, t):
                ns, nt = (keeper if s == absorbed else s,
                          keeper if t == absorbed else t)
                if ns != nt:
                    self.links[(ns, nt)] = max(w, self.links.get((ns, nt),
                                                                 0.0))
        self._move(keys, keeper)
        self._archive(absorbed, "absorbed")
        return self._record("absorb", keeper=keeper, absorbed=absorbed,
                            keys=keys)

    # ---------------- capacity ----------------
    def grow(self, cid, units, seed=0):
        self.cells[cid].grow(units, seed)
        return self._record("grow", cell=cid, units=units)

    def branch(self, cid, seed=0):
        self.cells[cid].branch(seed)
        return self._record("branch", cell=cid)

    def bottleneck(self, cid, widths=(32, 16), seed=0, n=60, epochs=3, lr=.05):
        data = self._distill_set(cid, self.keys_of(cid), n, "distill")
        self.cells[cid].reconfigure(widths, seed)
        self._train(cid, data, epochs, lr)
        return self._record("bottleneck", cell=cid, widths=list(widths))

    def deepen(self, cid):
        self.cells[cid].deepen()
        return self._record("deepen", cell=cid)

    def flatten(self, cid):
        self.cells[cid].flatten()
        return self._record("flatten", cell=cid)

    def shrink(self, cid, units):
        self.cells[cid].shrink(units)
        return self._record("shrink", cell=cid, units=units)

    # ---------------- responsibility ----------------
    def reassign(self, key, to):
        prev = self.resp[key]
        self._set_resp(key, {"cell": to})
        return self._record("reassign", key=key, to=to, prev=prev)

    def specialize(self, key, routing, default):
        prev = self.resp[key]
        self._set_resp(key, {"context": dict(routing), "default": default})
        return self._record("specialize", key=key, routing=dict(routing),
                            prev=prev)

    def generalize(self, key, to):
        prev = self.resp[key]
        self._set_resp(key, {"cell": to})
        return self._record("generalize", key=key, to=to, prev=prev)

    def reweight(self, key, weights):
        prev = self.resp[key]
        self._set_resp(key, {"weights": dict(weights)})
        return self._record("reweight", key=key, weights=dict(weights),
                            prev=prev)

    def delegate(self, key, to, until):
        self.delegations[key] = (self.resp[key], until)
        self._set_resp(key, {"cell": to})
        return self._record("delegate", key=key, to=to, until=until)

    def expire_delegations(self, now):
        back = []
        for k, (prev, until) in list(self.delegations.items()):
            if now >= until:
                self._set_resp(k, prev)
                del self.delegations[k]
                back.append(k)
        return back

    # ---------------- transfer ----------------
    def teach(self, teacher, student, keys, n=120, epochs=10, lr=0.05):
        data = self._distill_set(teacher, keys, n, "teach")
        self._train(student, data, epochs, lr)
        return self._record("teach", teacher=teacher, student=student,
                            keys=list(keys))

    def inherit(self, cid, ancestor):
        a = self.archive.get(ancestor) or (
            {"snapshot": self.cells[ancestor].snapshot()}
            if ancestor in self.cells else None)
        if a is None:
            raise ValueError("unknown ancestor")
        net = self.cells[cid]
        flops, exp = net.flops, net.experience
        net.restore(a["snapshot"])
        net.flops, net.experience = flops, exp   # cost history is the cell's
        return self._record("inherit", cell=cid, ancestor=ancestor)

    # ---------------- lifecycle ----------------
    def dormant(self, cid):
        keys = self.keys_of(cid)
        self._archive(cid, "dormant")
        return self._record("dormant", cell=cid, keys=keys)

    def wake(self, cid):
        a = self.archive.get(cid)
        if a is None or a["state"] != "dormant":
            raise ValueError("not dormant")
        net = self.factory(cid, self.n_in, a["n_hidden"], 0)
        net.restore(a["snapshot"])
        self.cells[cid] = net
        self._move(a["resp"], cid)
        del self.archive[cid]
        return self._record("wake", cell=cid)

    def retire(self, cid, heirs):
        """heirs: {key: cell id} for every responsibility it held."""
        keys = self.keys_of(cid)
        missing = [k for k in keys if k not in heirs]
        if missing:
            raise ValueError("retire needs an heir for %s" % missing)
        if cid not in self.cells or any(
                heirs[k] == cid or heirs[k] not in self.cells
                or heirs[k] in self.quarantined for k in keys):
            raise ValueError("retirement requires live, distinct heirs")
        for k in keys:
            self._set_resp(k, {"cell": heirs[k]})
        self._archive(cid, "retired")
        return self._record("retire", cell=cid, heirs=dict(heirs))

    def quarantine(self, cid, heirs):
        keys = self.keys_of(cid)
        for k in keys:
            self._set_resp(k, {"cell": heirs[k]})
        for lk in [lk for lk in self.links if cid in lk]:
            del self.links[lk]
        self.quarantined.add(cid)
        return self._record("quarantine", cell=cid, keys=keys)

    def release(self, cid, keys=()):
        self.quarantined.discard(cid)
        self._move(keys, cid)
        return self._record("release", cell=cid, keys=list(keys))

    def rollback(self, cid, snap):
        net = self.cells[cid]
        net.restore(snap)   # TinyNet.restore keeps spent flops
        return self._record("rollback", cell=cid)

    # ---------------- connectivity ----------------
    def connect(self, source, target, w=0.1):
        self.links[(source, target)] = float(w)
        return self._record("connect", source=source, target=target, w=w)

    def strengthen(self, source, target, factor=1.5):
        self.links[(source, target)] *= factor
        return self._record("strengthen", source=source, target=target)

    def weaken(self, source, target, factor=0.5):
        self.links[(source, target)] *= factor
        return self._record("weaken", source=source, target=target)

    def disconnect(self, source, target):
        self.links.pop((source, target), None)
        return self._record("disconnect", source=source, target=target)

    # ---------------- exploration ----------------
    def mutate(self, cid, scale=0.05, seed=0):
        new = self._id()
        net = self._clone_net(cid, new)
        rng = random.Random(seed)
        for row in net.w1:
            for j in range(len(row)):
                row[j] += rng.gauss(0, scale)
        net.w2 = [w + rng.gauss(0, scale) for w in net.w2]
        net.changed()
        self.cells[new] = net
        self.lineage.append({"child": new, "parent": cid, "op": "mutate"})
        return self._record("mutate", parent=cid, cell=new)

    # ---------------- dispatch ----------------
    def apply(self, op, **kwargs):
        """Run a catalogue operation by name (Rev3 doc 81).

        Unknown names and operations the catalogue marks
        implemented=False raise Refused carrying the reason, never
        AttributeError, so selectors can treat "not buildable yet" as
        a refusal like any other governance outcome."""
        spec = CATALOGUE.get(op)
        if spec is None:
            raise Refused("unknown operation: %s" % op)
        if not spec["implemented"]:
            raise Refused("%s not implemented: %s" % (op, spec["why_not"]))
        return getattr(self, op.replace("-", "_"))(**kwargs)

    # ---------------- transactions ----------------
    def state(self):
        """Deep checkpoint of the organization (weights included)."""
        return {"cells": {c: (n.n_hidden, n.snapshot())
                          for c, n in self.cells.items()},
                "resp": copy.deepcopy(self.resp),
                "links": dict(self.links),
                "archive": copy.deepcopy(self.archive),
                "lineage": list(self.lineage),
                "quarantined": set(self.quarantined),
                "delegations": copy.deepcopy(self.delegations),
                "_next": self._next}

    def restore_state(self, st):
        """Roll back structure and weights. Spent compute (self.flops)
        and the operation log are kept: attempted work is expenditure."""
        cells = {}
        for c, (h, snap) in st["cells"].items():
            net = self.factory(c, self.n_in, h, 0)
            net.restore(snap)
            cells[c] = net
        self.cells = cells
        self.resp = copy.deepcopy(st["resp"])
        self._rebuild_index()
        self.links = dict(st["links"])
        self.archive = copy.deepcopy(st["archive"])
        self.lineage = list(st["lineage"])
        self.quarantined = set(st["quarantined"])
        self.delegations = copy.deepcopy(st["delegations"])
        self._next = max(self._next, st["_next"])   # ids never reused

    def trial(self, apply, evaluate, margin=0.0, train=None,
              accept=None):
        """Apply an operation, optionally train, then keep it only if
        it pays. evaluate(org) -> loss (lower is better).

        With `train`, the comparison is budget-matched (doc 67): the
        UNCHANGED organization is trained the same way first and
        evaluated (the counterfactual continuation); then the change is
        applied to the original state and trained. On rejection the
        organization keeps the trained continuation, so the training
        compute is not thrown away. Both trainings are charged.
        Returns {"accepted", "before", "after", "record"}."""
        st = self.state()
        cont = None
        if train:
            train(self)
            before = evaluate(self)
            cont = self.state()
            self.restore_state(st)
        else:
            before = evaluate(self)
        try:
            rec = apply(self)
            if train:
                train(self)
            after = evaluate(self)
        except Exception:
            self.restore_state(cont or st)
            raise
        # accept(before, after) -> bool overrides the single-trial
        # margin (e.g. sequential evidence across repeated trials).
        ok = (accept(before, after) if accept is not None
              else after < before * (1.0 - margin))
        if not ok:
            self.restore_state(cont or st)
        self.ops.append({"op": "trial", "inner": rec.get("op"),
                         "accepted": ok, "before": before,
                         "after": after})
        return {"accepted": ok, "before": before, "after": after,
                "record": rec}
