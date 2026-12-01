# Glossary & Conventions

One vocabulary for code, docs, and the observatory. When a term
here conflicts with a frozen doc, the frozen doc wins in its own
scope and this file gets a note.

## Core nouns

| Term | Meaning |
| --- | --- |
| Cell | The single execution primitive: persistent state, trainable params, native period `dt_i`. Never blocks on a global pass. |
| Edge (EdgeAdapter) | Directional learned mapping `m = a·z_i + b`, consumed as `y_j = f(x) + w·m`. Consultation, never imitation. |
| Forest | A population of cells + edges under one governed budget. |
| Sunlight | Compute allocated from a capped budget; earned by marginal productivity, never by confidence alone. |
| Regime / season | A recurring distribution context (`Seasons`; Intent-0: steady/surge/retarget/volatile/flash-crowd). |
| Intent | A declared outcome with targets, constraints, budget, horizon — never a procedure (doc 21). |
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
