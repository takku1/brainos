> Historical design note archived 2026-12-02. Read the [current architecture](../../../current/01-architecture.md) first. Original content retained; local links rebased.

# Experiment Slices

Each slice is a vertical cut with a falsifiable gate. Stop on red.
Forest ecology comes before embodiment: a failure must be
attributable to one mechanism.

> Execution status (2026-12-01): slices 0–1 executed as 1A/1B/1B-R/
> 1B-C plus E3/E4 (docs 04–19); the intent line (docs 20–22) and
> Goal-0 (doc 37, frozen, unimplemented) sit on top of slice 1.
> Slices 2–5 below remain the long-range plan; per-slice verdicts
> live in [00 Index](../../../current/00-index.md), not here.

## 0 — Async substrate (built)

Persistent cells, independent schedules, bounded queues, timestamped
messages, checkpoints, resource accounting.
Gate: N cells at different rates run T ticks with no deadlock, no
unbounded queue, restart reproduces the journal.

## 1 — Forest ecology (next)

8–16 trainable micronets, fixed budget, 4 recurring seasons
(distribution shifts), asynchronous clocks. Identical budgets:

| Arm | Allocation mechanism                                  |
| --- | ----------------------------------------------------- |
| A   | Monolithic continual-learning model                   |
| B   | Static jointly trained MoE                            |
| C   | Independent networks, fixed scheduling                |
| D   | Async networks, uncertainty-aware scheduling          |
| E   | Precision-proportional allocation (expect to lose)    |
| F   | Marginal-productivity allocation                      |
| G   | F plus peer teaching and developmental growth         |

Arm E is a predicted-negative control: it should reproduce the
starvation paradox, which validates the experimental apparatus.
Metrics: adaptation speed, cumulative useful performance,
forgetting, compute efficiency, specialization, transfer benefit,
post-shift recovery. Ablations add teaching, then growth, then
dormancy/retirement separately.
Gate: F beats D (allocation matters beyond uncertainty); G beats F
(development adds value over allocation alone).

## 2 — Interoperability

Two independently trained cells plus a learned edge do a task neither
solves cleanly alone.
Gate: composed pair beats the better solo cell on held-out inputs.

## 3 — Ecological development at scale

Spawn / grow / specialize / dormancy / retire under
contribution-aware allocation with canopy gaps.
Gate: developing population beats static population at matched
budget across full season cycles.

## 4 — Embodied concurrency (later integration target)

Locomotion plus perception plus speech plus reasoning in simulation
under injected latency, baselined against DASH-style async hierarchy.
Gate: concurrent tasks hold while the hierarchical baseline
degrades; precision-collapse lead time measured, not assumed.

## 5 — Regulatory field (optional)

Precision-weighted / oscillatory coordination vs slice-0 scheduling.
Gate: measurable gain over the plain scheduler, or drop it.
