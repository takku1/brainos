# M1 preregistration CANDIDATE (for review — not frozen)

## Status

Candidate for review. Freezes nothing yet. Covers M0/M1 and the
heuristic controls only; M2+ mechanisms are explicitly out of
scope (see §8 for the staged boundary).

## 1. Question

Can the simplest adaptive system discover when updating its own
knowledge is economically justified — including discovering that
unconditional updating is cheaper than deciding?

## 2. Arms (same environment, allocator, caps; differ only in update policy)

| Arm | Update rule | Decision cost charged |
| --- | --- | --- |
| M0 | EWMA every tick (α=0.2); frozen Intent-0 reference | none (no decision) |
| M1-freq-k | EWMA update every k-th tick (k in {5, 10, 20}) | counter check, 1 flop |
| M1-surprise-τ | update iff \|demand − est\| > τ (τ grid) | surprise + compare, 4 flops |
| M1-bandit | τ selected per regime-context by Thompson sampling over (update, skip) | context + sample + update of two Beta posteriors, counted exactly |

All arms: allocator 1.15× headroom clamped to capacity, baseline
abstention at probe-equivalent confidence floor (EWMA has no
probe; abstention is defined as est older than H ticks — H=50 —
falling back to baseline allocation), identical action/measure
accounting.

The decision machinery's own flops are charged to the arm's
budget at measured op counts ( §4). If deciding costs more than
it saves, the gated arms lose on availability and spend
automatically — the experiment cannot hide metacognitive
overhead.

## 3. Environment and reference

Unchanged Intent-0 service environment (doc 21): same regimes,
schedules, allocator shape, per-arm compute caps. M0 is the
frozen Intent-0 C configuration, rerun — not redefined.

## 4. Measurement model (nominal-charge audit resolved)

Audit of existing charges (intent0.py, intent01.py,
observatory_server.py):

- measured (engine counters, n_params-based): cell-train,
  cell-teach, cell-growth, edge-infer/candidate/revalidate,
  probe inference (len × n_params);
- nominal (fixed constants): actuation 100/tick, cell-predict
  200/tick, EWMA update 10/tick.

Rulings for this protocol:

- EWMA update and gating logic move from nominal to measured by
  op counting (update ≈ 6 flops: 2 mul + 2 add + 2 bookkeeping;
  surprise gate ≈ 4 flops; Beta-Thompson step counted exactly
  in code and journaled). The M1 question is circular under
  nominal update costs, so nominal update costs are banned here.
- Actuation stays nominal at 100/tick, applied identically to
  every arm (matched by construction), with a required
  sensitivity run at 0 and 1000: the primary verdict must be
  invariant, or the verdict is "unresolved under actuation-cost
  uncertainty".
- Cell-predict nominal is out of scope (no cells in M0/M1).

## 5. Context features (minimal, with acquisition costs)

| Feature | Cost | Use |
| --- | --- | --- |
| surprise \|d − est\| | 2 flops, from observed demand | M1-surprise gate |
| ticks since update | counter, free | M1-freq, staleness abstention |
| error EWMA (3-flop update) | 3 flops on observed ticks | M1-bandit context |
| regime label (observable context, precedented) | free | M1-bandit context |

No other features are permitted in M1. Additions require a new
protocol version with their acquisition costs declared.

## 6. Metrics and falsification

Primary: held-out availability_full (blocked ticks count as
unserved), at matched actual spend. Secondary: spend split
(update vs decide vs act), blocked-tick count, staleness
abstention rate.
Falsification: M1 arms must beat M0 on held-out availability at
matched spend across ≥2 seeds with fresh seals. If unconditional
updating wins, the finding is "metacognition not economical for
this capability" — a complete result, and the V(m|s,g) selector
loses its first test case rather than gaining an excuse.

## 7. Failure-reporting semantics (conservative)

- resource-limited: budget exhausted with updates unmade
  ("cannot currently satisfy this intent within the authorized
  resources");
- evidence-insufficient: gate never fires (τ too high / k too
  large) — reported as gate behavior, not capability failure;
- capability-limited: updates flow every tick yet availability
  misses target (EWMA family ceiling);
- infeasibility: never claimed from these runs.

## 8. Staged freeze boundaries

- M1 freeze (this document, when approved): M0/M1 arms,
  environment, measurement model, seals, metrics. Later findings
  cannot silently change it; amendments are append-only and
  versioned.
- M2 requires: E0 allowance policy arms, TinyNet single-cell
  harness, nominal-charge sensitivity method. Separate freeze.
- M3 requires: spawn/collapse design contract. Separate freeze.
- M4 requires: investigation op, retirement wiring, remaining
  controls. Separate freeze.

## 9. Capability contract (defined now, enforced from M2)

Every learner family implements, in whatever language:

- observe(input) → observation (what the world returned);
- predict(input) → prediction plus a confidence state the
  abstention rule can read;
- update(evidence, budget) → measured cost and whether the
  update executed;
- estimate_cost(operation) → pre-commit price (holds are priced
  before spending — existing Budgets pattern);
- checkpoint()/restore(state) → persistence across restarts;
- available_modifications() → the trial families this
  capability admits (EWMA admits {retune-α, none}; TinyNet
  admits {train, grow}).

The developmental economy reads only this contract — never a
learner's internal mathematics. New families satisfy the
contract or stay out of the menu.

## 10. Open items before M1 freeze

1. Confirm the op-count measurement model for EWMA/gating in
   code review (a miscount here biases the central question).
2. τ grid and k set (proposed above; confirm no tuning against
   held-out).
3. Fresh seal request (two unused seeds; 9011/9012 are spent).
4. H (staleness horizon) value and its sensitivity.
5. Confirm M0 reruns bit-identical against Intent-0 evidence.
