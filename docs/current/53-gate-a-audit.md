# Gate A: Trusted Foundation Audit (authorized, bounded)

Scope: kernel + spending + runtime composition + live execution
paths. No demo-policy changes, no spent/sealed access, no new
mechanisms. Verdict: **CONDITIONAL PASS** (kernel sound; live
demo paths carry documented governance gaps that must be closed
before Gate C integration).

## 1. Trusted-boundary specification

A. **Kernel invariants** (`contracts`, `store`, `authority`,
`resources`): operator-only minting; permit bound to
(kind,target,principal,operation,epoch,ttl); reserve→charge/
release atomic per transaction; terminal holdings deletable
only at zero remainder; journal hash-chained, events never
deleted; audit monitor-only.
B. **Governed runtime** (`development.spending`, `Forest`,
`goal0_seq`, demo Engine ops): every mutation runs permit →
hold → execute → charge → journal, or refusal paths with no
effect and no charge.
C. **Experimental policies** (behind flags/demo): joint edges,
dynamic discovery, E5 growth, division, task UCB, cyber SOC
mapping, intent diagnosis.
D. **Application semantics** (cyber/intent envs): purpose,
observations, actions, outcomes — never organization.
E. **Observatory**: reports state; the monolithic reference
and N3-style analyses are computed, never executed.

## 2. Operation→governance coverage

| Operation | Contract | Evidence |
| --- | --- | --- |
| Forest phase1/train/revalidate/teach/growth | Full (permit+reserve+spending+matched controls) | forest.py:259-680, tests pass |
| Goal-0 sequential loop | Full (per-episode carve, spend read from kernel) | goal0_seq.py, 10b8287 verified |
| Demo task execution / child training | Full (permit+hold/charge, refusal journaled) | observatory_server.py:379-465 |
| Demo intent allocation | Full (permit+hold/charge+journal/ack) | observatory_server.py:750-759 |
| Demo division (spawn+register) | **NONE** (direct registry mutation, no permit/budget) | division.py:register_child |
| Demo prune | **NONE** (no permit; archive in-memory only) | observatory_server.py:357-377 |
| Demo `_fund` (sunlight income) | Partial (operator mint, legal; abandons old budget records) | observatory_server.py:559-569 |
| Scheduler/Lifecycle/Runtime | Correct but **not wired live** | telemetry COVERAGE |
| `reconcile_effects` | Implemented, **no callers** (dead path) | store.py:168-180 |

## 3. Findings by severity

- **High**: division/prune bypass kernel (structural mutations
  without permits, budgets, or durable journal). Demo-side
  only; must be routed through permits/budget/journal before
  Gate C integration. Live policies untouched this round per
  scope.
- **Medium**: `_fund` abandons old budget records each income
  cycle (store growth; lifetime-spend reads only current
  budget). Legal operator funding; needs carve-or-close
  semantics or explicit documentation.
- **Medium**: base-tick spend in `goal0_seq` uses hold/charge
  without an operation-bound permit (loop overhead outside the
  permit boundary). Bind or document before science.
- **Low**: `reconcile_effects` dead code; `Store.event`
  journal-spam risk none observed; Scheduler `finally`-charge
  on cell exception is correct (work ran) but loses messages —
  acceptable, journaled via tick path.
- **None in kernel**: atomicity (multikey charge rolls back),
  carve conservation, permit scope/owner/epoch enforcement,
  chain-tamper detection all verified by test.

## 4. Required vs optional

Required before Gate C: permit+budget+journal for
division/prune (or disable them on the canonical path);
`_fund` record discipline; base-tick permit boundary;
`_g1` A3/A4 dissociation + sign checks vs explicit amendment;
`resolution_success` prose/code reconciliation (doc 50 s10).
Optional: scheduler message-loss journaling; reconcile path
wiring or removal; storage redesign (not a blocker).

## 5. Failure semantics

| Failure | Behavior (tested) |
| --- | --- |
| Hold refused | Nothing ran, no state change |
| Compute fails | Hold released, error propagates, nothing charged |
| Charge fails | Residual released, `goal0-charge-failed` journaled, raised |
| Permit mismatch/expired/revoked/epoch | Refused; operation never executes |
| Journal tamper | `verify()` raises on open |
| Base-tick unfunded | Tick unserved, adaptation skipped, blocked counted |

## 6. Regression tests

`tests/test_kernel_audit.py` (6 tests, green): carve
conservation, multikey atomicity, spending release-on-failure,
permit scope/owner refusal, reconcile-once, tamper detection.

## 7. Runtime convergence proposal

Canonical path: `Runtime.open_forest` + stepped Scheduler +
Lifecycle dorm/wake/retire + `teach`, demo translated to
callers of core ops. Batch runners stay as evidence mains.
No mechanism removed before replacement established.

## 8. Roadmap revision (doc 52 corrections)

(a) Cognitive research and runtime engineering proceed on
parallel tracks with dependency gates, not one linear
A→E sequence: Goal-0 certification does not wait for
population/scheduler/valuation integration.
(b) Experimental constants stay local: W=2500, τ/bound/decay,
caps, thresholds generalize as contracts, never as numbers.
(c) Gate E criteria restored: G2>random AND G2>G1; D1
descriptive only (amendment v1.2). No new pass conditions via
consolidation.
(d) G1 A3/A4 omissions need explicit assessment before
science (comparator behavior, not minor gap).
(e) Minimal persistence fixture (retain→survive→restore)
moves ahead of broad integration.

## 9. Verdict

**CONDITIONAL PASS**: kernel and governed paths trustworthy;
listed demo-side gaps are real but bounded, documented, and
gated. No infrastructure rewrite authorized.

## 10. Next decision

Review: accept Gate A, then authorize Goal-0 independent
certification track and minimal persistence fixture in
parallel with runtime convergence work (no semantic changes).
