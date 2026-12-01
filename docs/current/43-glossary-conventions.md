# Glossary & Conventions

One vocabulary for code, docs, and the observatory. When a term
here conflicts with a frozen doc, the frozen doc wins in its own
scope and this file gets a note.

## Primitives, mechanisms, emergence (research principle)

Every claim in this project belongs to exactly one category.
Mislabeling upward is the error this section exists to prevent.

| Category | Definition | BrainOS examples | Evidence required |
| --- | --- | --- | --- |
| Implemented primitives | Built, deterministic building blocks | Activation functions, message passing, budget holds, journal records | Unit tests |
| Adaptive mechanisms | Primitives whose parameters/state change with experience under a stated rule | Synaptic plasticity, gating, exploration policies, relationship valuation, scheduler regulation | Mechanism tests + priced cost |
| Emergent phenomena | System-level organization not directly implemented, arising from mechanisms interacting | Specialization, cooperation, organizational hierarchy, reusable capability composition | Matched-control experiment at matched spend |

Rules: implementing dynamic edges is implemented communication,
not emergent cooperation. Writing goal records is an implemented
artifact, not an emergent motivational hierarchy. A phenomenon
may be claimed only when a preregistered comparison shows it
arising without being directly coded, against a control that
lacks the producing mechanism. Candidate enabling families
(activation, plasticity, exploration, valuation, regulation)
are recorded in [01 Architecture](01-architecture.md); none is
prescribed, and none is implemented without experimental
justification.

## Core nouns

| Term | Meaning |
| --- | --- |
| Cell | The single execution primitive: persistent state, trainable params, native period `dt_i`. Never blocks on a global pass. |
| Edge (EdgeAdapter) | Directional learned mapping `m = a·z_i + b`, consumed as `y_j = f(x) + w·m`. Consultation, never imitation. |
| Forest | A population of cells + edges under one governed budget. |
| Sunlight | Compute allocated from a capped budget; earned by marginal productivity, never by confidence alone. |
| Regime / season | A recurring distribution context (`Seasons`; Intent-0: steady/surge/retarget/volatile/flash-crowd). |
| Purpose | Why the organism exists; set by the environment or operator (doc 72). |
| Objective | The outcome a cell is working toward: its training loss on the stream it is fed (doc 72). |
| Intent (operator) | A declared outcome with targets, constraints, budget, horizon — never a procedure (doc 21). A purpose for the organism. |
| Intent (cell) | A *self-selected* objective; null while the scheduler chooses a cell's actions (docs 58, 72). |
| Action | The operation a cell executes now, with who selected it (cell / scheduler / operator). |
| Contribution | Measured marginal value to the purpose: measured / not yet measured / not measured — states of the instrument, never of the cell (doc 72). |
| Developmental operation | Any mutation that changes capability: edge formation, growth, teaching, dormancy, retirement. All priced, all journaled. |

## Measurement terms

| Term | Meaning |
| --- | --- |
| Deploy (deployable) | Label-blind single choice a real system could ship. The honest headline metric. |
| Oracle | Answer-visible per-sample best; a bound, never performance. |
| Complementarity index | Fraction of the oracle gap captured without labels (`complement.py`). Routing, compositional, and developmental variants are different quantities — never substitute one for another. |
| Developmental index | (baseline→taught) against (baseline→oracle) gap for one trial (doc 18). |
| Compidx / capture | Short forms used in evidence tables; same definitions as above. |
| Gate | Evidence rule an edge/mechanism must pass (true > shuffled + margin, removal delta > 0). Passing is revocable via revalidation. |
| Verdict states | `KNOWN` / `DERIVED-CONDITIONAL` / `OPEN` (research docs 28–38); `supported` / `contradicted` / `qualified` (matrix doc 12). A number without a state is unfinished. |

## Seed discipline (non-negotiable)

| Pool | Seeds | May be used for |
| --- | --- | --- |
| TRAIN | 11–13, 21–23, … per protocol | Training, tuning |
| MEASURE | 501, 502 | Analysis, trajectories; never selection against QUAL |
| QUAL (forest) | 901, 902 spent; 903, 904 **sealed** | One qualification run, when a protocol says so |
| Held-out (intent) | 9001/9002 spent; 9011/9012 spent | Intent-0 / 0.1 held-out phases |
| Held-out (Goal-0) | 9021, 9022 **sealed** (doc 37) | Goal-0 evaluation only; disjointness asserted by the runner |

Rules: streams are sha256-derived per (regime, seed) so they are
stable across interpreters; recurrences serve fresh observations
(salted), never replays; a spent seal is never reused for selection.

## The three costs (never conflated)

| Cost | Unit | Notes |
| --- | --- | --- |
| Cognitive | FLOPs | The scientific budget. Batching/optimization must not change it. |
| Governance | Permits, holds, journal records | Authorization + accounting + persistence overhead. |
| Physical | Wall time, memory, energy | Measured and reported; never silently converted into FLOPs. |

Integer ops, comparisons, and memory traffic are counted in their
own columns (doc 30 audit), not booked as FLOPs.

## Accounting invariants

- Reserve-before-compute; refused funding rolls back model state
  but **keeps expenditure**.
- Permits bind (kind, target, operation) and an epoch; revocation
  or epoch-cut stops action immediately.
- Blocked ticks (permit/budget refusal) count as **unserved**;
  abstention is an action (baseline allocation) and counts normally.
- Every developmental trigger is labeled with its cause. In
  Intent-0.1 all observed triggers were schedule/local-gain driven;
  "intent-directed development" is a claim that requires the
  counterfactual selector of doc 34 §P2, not a narrative.

## Doc conventions

- File names: `NN-kebab-slug.md`, NN = chronological order of
  writing. Frozen docs keep their numbers forever.
- Every doc opens with a status line: PREREGISTERED (frozen),
  Evidence, Proposal, Design (not frozen), Research, or Living.
- Evidence docs state their seed pools in the first paragraph.
  "No QUAL numbers exist in this file" is said out loud when true.
- Negative results are preserved in place. Nothing is tuned
  post-qualification; a correction is a new doc.
