# Every Way Cells Change: Generalized Developmental Operations (doc 80)

Status: IMPLEMENTED (core) + demonstration run. Code:
`src/brainos/ecology/organization.py` (Organization + CATALOGUE +
transactional trial), `src/brainos/cognition/development.py`
(measured pressures → operations → trials), `nets.TinyNet.shrink`.
Tests: `tests/test_organization.py`, `tests/test_development_loop.py`.
Demo: `demo/development_fixture.py` (Cyber-1a, engineering seeds).

## The idea in one paragraph

A cell never changes because a rule fires on a schedule. It changes
because something **measured** says the current organization is
paying for something it does not need or failing at something it
could fix: responsibilities that interfere, cells that duplicate
each other, cells whose removal costs nothing, capacity that is
saturated or unused, disagreement that persists. Each pressure maps
to the cheapest operations that could relieve it. Every operation is
a **trial**: the unchanged organization is trained the same amount
(the counterfactual), the change is applied and trained, both are
judged on the affected responsibilities, and the change is kept only
past its margin. Otherwise the organization keeps the trained
continuation. Compute spent is never refunded. Growth additionally
needs the pressure to persist and a population cap to allow it.
Disagreement (doc 77) is one pressure among several, never by itself
a reason to grow.

## Pressures → operations (cheapest first)

| Measured pressure | How it is measured | Operations tried |
|---|---|---|
| Interference | lookahead transfer between a cell's responsibilities < 0 (doc 67) | bud, then split |
| Redundancy | two cells' outputs on each other's work differ by < 5% of target variance | absorb, then merge |
| Low value | retiring the cell (best heir takes over) worsens its responsibilities by ≤ 2% | dormant (needs a reuse model), retire |
| Saturation | single-responsibility cell improves < 1% per window while error > 0.05 | grow, then mutate |
| Divergence | non-finite or exploding error | quarantine (immediate, a safety action) |
| Disagreement | doc 77 diagnosis on ensembles | reweight, specialize, spawn-blank |

Consolidation trials accept a small loss (≤ 2%) because they save
upkeep; growth trials need a 5% gain (doc 67's frozen margin).

## The full catalogue (generated from the code)

### Creation

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **spawn-blank** | unmet responsibility, or persistent unresolved disagreement that no existing cell can fix (doc 77) | new uncommitted cell; optionally takes named responsibilities | after its trial window it beats the previous owner on held-out data by margin, or covers an uncovered responsibility | retire the child; responsibilities return to previous owners | stem-cell differentiation; neurogenesis; progressive networks (Rusu et al. 2016) | built (growth) |
| **clone** | load on one cell exceeds its capacity for identical work; redundancy needed for critical responsibility | exact copy of a cell (weights, gains), new id, no responsibilities moved | duplicate earns its keep (throughput or redundancy value > upkeep), else it is retired | retire the clone | mitosis without differentiation; replication for fault tolerance | built (growth) |
| **bud** | a cell's responsibilities interfere (negative transfer) and one subset can leave while the parent keeps the rest | asymmetric division: child copies parent and takes a subset; parent keeps the remainder and its id | joint held-out error of parent+child beats parent alone after the trial window | merge child back (absorb) or retire child and return subset | asymmetric stem-cell division; yeast budding; corporate spin-off | built (growth) |
| **split** | sustained interference across a cell's responsibilities (lookahead transfer < 0, doc 67) | symmetric fission: parent replaced by two children partitioning its responsibilities; parent archived | children beat continued parent by margin (budget-matched trial, doc 67) | restore the archived parent with its responsibilities | binary fission; task grouping (Standley et al. 2020; Fifty et al. 2021) | built (growth) |
| **regenerate** | a retired cell's responsibilities are still deficient after redistribution | new cell initialized from the retired cell's archived weights (or blank) takes them back | deficiency closes within the trial window | retire the regenerated cell | tissue regeneration; replacing a departed specialist | built (growth) |
| **recombine** | two cells each solve part of a problem that neither solves alone (complementary errors) | new child distilled from BOTH parents on the union of their responsibilities; parents keep theirs during the trial | child beats both parents on the union by margin | retire the child | sexual recombination / crossover; ensemble distillation (Hinton et al. 2015) | built (growth) |

### Consolidation

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **merge** | two cells are functionally equivalent or their responsibilities cooperate strongly (positive transfer); upkeep of two is not justified | one new cell distilled from both on the union; both parents archived | merged cell is no worse than the parents on every responsibility (within tolerance) at lower upkeep | restore both parents from the archive | cell fusion; model merging via distillation; corporate merger | built |
| **absorb** | a cell's responsibilities can be served by another with spare capacity at lower total cost | keeper distills the absorbed cell's responsibilities from it; absorbed cell retires; keeper inherits its links | keeper's error on the absorbed responsibilities within tolerance of the absorbed cell's | regenerate the absorbed cell from the archive | phagocytosis of function; acquisition | built |
| **factorize** | several cells repeatedly learn the same sub-computation | extract the shared computation into one reusable component used by all | dependents keep accuracy at lower total cost; the component transfers to new tasks | re-inline the component | shared trunks in multi-task nets; neural reuse (Anderson 2010) | not built: needs a compositional representation; TinyNet has no separable sub-computations (doc 71 Track D) |

### Capacity

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **grow** | a cell is saturated: training error plateaus above target and gain per flop is positive (capacity, not data, binds) | add hidden units that start near-silent (function preserved at birth) | gain per flop after growth beats before | shrink back by the added units | Net2Net function-preserving growth (Chen et al. 2016); dendritic growth | built (growth) |
| **shrink** | low-salience units: capacity is paid for but unused | remove the least salient hidden units | held-out error within tolerance at lower upkeep | restore the snapshot (rollback) | synaptic pruning; magnitude pruning (Han et al. 2015) | built |

### Responsibility

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **reassign** | another cell is reliably more accurate on a responsibility (doc 77 'reweight' with a clear winner) | move a responsibility to another cell (migration) | new owner's error lower by margin | move it back | task migration; job rotation | built |
| **specialize** | each cell is right under different conditions (doc 77 'specialize') | route a responsibility by context to different cells | context routing beats the best single owner | collapse to the best single owner | contextual gating; mixture of experts (Jacobs et al. 1991) | built |
| **generalize** | a context-specialized split no longer pays (contexts merged or one specialist dominates everywhere) | collapse context routing to one owner (dedifferentiation) | single owner no worse than the routing | restore the routing | dedifferentiation; generalist reversion | built |
| **reweight** | several cells are partially right; none dominates | ensemble the responsibility with reliability weights | weighted ensemble beats the best member | restore previous weights | weighted majority (Littlestone & Warmuth 1994); population coding | built |
| **delegate** | an owner is temporarily overloaded or unavailable | responsibility handed to another cell until an expiry | service maintained during the window | automatic return at expiry | delegation; temporary task transfer | built |

### Transfer

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **teach** | a student is worse than a peer on a responsibility it owns and the peer can transfer (doc 19) | student trains on the teacher's outputs for that responsibility (distillation; labels not needed) | student's own error improves by margin (measured alone) | restore the student's snapshot | distillation (Hinton et al. 2015); apprenticeship | built |
| **inherit** | a new or regenerated cell faces a responsibility an ancestor already mastered | initialize from the ancestor's archived weights | time to competence beats blank start (doc 69: 0.20x cost) | reinitialize blank | cultural inheritance; transfer initialization | built |

### Lifecycle

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **dormant** | a cell's value is low NOW but likely to be needed again (seasonal / recurrent demand) | snapshot to archive, stop compute and upkeep; keeps id and responsibilities pointer for reactivation | upkeep saved > expected rebuild cost x reuse probability (valuation.lifecycle_costs) | wake | quiescence (G0 phase); hibernation | built |
| **wake** | demand returns for a dormant cell's responsibilities | restore from archive; responsibilities reattached | restored cell is competent without retraining from scratch | dormant again | reactivation from quiescence | built |
| **retire** | no demonstrated marginal value over a window, and no expected reuse | archive permanently; responsibilities go to named heirs; id never reused | organization error within tolerance after removal | regenerate from archive | apoptosis (programmed cell death) | built |
| **quarantine** | a cell diverges (non-finite or exploding error) or its outputs are contradicted by outcomes | cell keeps its weights but loses responsibilities and links until diagnosed | after diagnosis: rollback, retrain, or retire | release from quarantine | immune isolation; circuit breaker | built |
| **rollback** | a change made a cell worse (failed trial, divergence) | restore a cell's previous snapshot; spent compute is kept | error returns to the pre-change level | re-apply the change | error correction; transaction rollback | built |

### Connectivity

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **connect** | a cell's errors are predictable from another cell's outputs (consultation would help, doc 09 gate) | form a link source -> target with a weight | removal delta > 0 and value per flop beats training (doc 76) | disconnect | synaptogenesis; forming a working relationship | built |
| **strengthen** | a link's measured value per flop is high | increase its weight | value rises | weaken | long-term potentiation (Hebbian strengthening) | built |
| **weaken** | a link's value per flop is low | decrease its weight | no loss of value | strengthen | long-term depression | built |
| **disconnect** | a link has no measured value (removal delta <= 0) | remove the link | target error unchanged | connect | synaptic pruning | built |
| **recruit-coalition** | a responsibility temporarily needs more than its owner (surge, novel case) | temporary assembly: several cells serve it as an ensemble until expiry | coalition beats owner alone during the surge | dissolve at expiry | cell assemblies (Hebb 1949); task forces | not built: needs the live runtime's time and expiry handling (doc 71 A0); reweight + delegate cover the static case |

### Population

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **colony-split** | two groups of cells serve disjoint demands with no cross-group value | split into two organizations with separate budgets | both colonies sustain their outcomes | colony-merge | colony fission (social insects); spin-out | not built: needs multi-budget runtime (doc 71 A0) |
| **colony-merge** | two organizations duplicate capabilities or depend on each other heavily | merge into one organization | merged outcome per flop beats the pair | colony-split | colony fusion; merger | not built: needs multi-budget runtime (doc 71 A0) |

### Exploration

| Operation | Why (measured pressure) | What happens | Kept only if | Reversed by | Analogs | Status |
|---|---|---|---|---|---|---|
| **mutate** | learning has stalled (plateau) and alternatives are unknown | perturbed copy of a cell (weights + noise) tried against the original | the variant beats the original by margin; otherwise discarded | discard the variant | mutation + selection; perturbation-based search | built (growth) |
## Lifecycle of a cell

```
spawn-blank / clone / bud / split / regenerate / recombine / mutate
        │
        ▼
   active ──grow/shrink──▶ active   (capacity)
     │  ▲ ──reassign/specialize/generalize/reweight/delegate── (responsibility)
     │  │ ──teach/inherit── (transfer)    ──connect/strengthen/weaken/disconnect── (links)
     │  └── wake ◀── dormant
     ├──▶ quarantine ──▶ release | rollback | retire
     ├──▶ absorbed / merged (archived; responsibilities move)
     └──▶ retire (archived; heirs named; id never reused) ──▶ regenerate
```

Invariants: ids only move forward (a pruned or archived id is never
reallocated, even after rollback); every retirement names an heir
for every responsibility; archived weights stay retrievable
(regenerate, inherit); rollbacks restore structure and weights but
never refund compute.

## Demonstration on Cyber-1a (engineering seeds, not evidence)

One cell owning ten techniques; 12 windows; the loop chooses freely
from the catalogue.

| Seed | Kept operations | Final cells | Error | AMI vs latent |
|---|---|---|---|---|
| 791 | split, bud, split | 4 | 0.211 | 0.67 |
| 790 | none (every split/bud trial rejected) | 1 | 0.381 | 0.00 |

On seed 791 the general loop, choosing among all operations,
reproduced what the special-purpose fixture found (doc 75: DEV
0.219, AMI 0.67): data staging, credential abuse and malware
groupings, lateral movement on its own. On seed 790 interference was
measured every window, but no division beat the trained continuation
by 5% on its responsibilities. Two seeds settle nothing; the
variance is itself the finding to test.

Two engineering corrections were made during the smoke and are part
of the design, not tuning: trials compare against a counterfactual
trained for the same cycles (doc 67), and are judged on the affected
responsibilities rather than the organization-wide mean (a 15% gain
on three of ten keys must not be diluted below its margin).

## Not built, and why

- **factorize**: needs a representation with separable shared
  sub-computations (doc 71 Track D); TinyNet has none.
- **recruit-coalition**, **colony-split**, **colony-merge**: need the
  live runtime's time, expiry and multi-budget handling (doc 71 A0).
- **dormant** in the loop: the operation exists; choosing it over
  retire needs a reuse-probability model (`valuation.lifecycle_costs`
  is ready for it).

## Next

1. Prereg Development-1: the general loop against MONO, the doc 75
   recursive-fission DEV, fixed-priority devops and random operation
   choice, on fresh seeds, outcome per flop.
2. Wire the loop into the live observatory behind a flag, replacing
   fixed-priority devops (doc 76's churn finding).
3. Estimate operation benefit from realized trial outcomes per
   pressure (calibration, as the research service does) so cheap
   operations are tried first by expected value, not only by cost.
