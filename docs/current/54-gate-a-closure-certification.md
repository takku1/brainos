# Gate A Closure & Goal-0 Certification (Tracks A+B+C)

Follows doc 53 (conditional pass). No fresh scientific
execution, no spent/sealed access, no live demo-policy changes.

## 1. Track A repairs (this round, source-grounded)

- **Failed-compute accounting**: `spending(..., fail_cost=...)` —
  state rolls back, resources do not. Forest train/growth/teach
  and edge-candidate paths charge the full reservation on
  compute failure (`slot-failed`/`growth-failed`/`teach-failed`
  journaled); `slot-skipped-budget` preserved for pre-execution
  refusal. Fault-injection test: mid-train throw after partial
  weight mutation → spent += full cost, weights restored,
  audit balanced.
- **Funding lifecycle**: `Budgets.fund` tops up the existing
  pool in place (operator-only, journaled `budget-funded`);
  lifetime spend accumulates on one record. Demo `_fund`
  migration deferred to Gate C (live instance untouched).
- **Structural operations**: `structure.py` `spawn_cell`/
  `retire_cell` — operation-bound permits, priced reservation,
  atomic registry writes, durable lineage/archive in store,
  refusal prevents mutation (6+7 tests green). Demo
  division/prune wiring deferred to Gate C integration.
- **Recovery**: `Runtime.recover` redelivers PENDING effects
  (at-least-once, idempotent-apply required; non-idempotent
  external execution explicitly unsupported).

## 2. Track B1/B2 (Goal-0 fidelity)

- Base ticks run under a per-episode `run-episode` permit,
  checked every tick; revocation blocks spend AND adaptation
  (tested with revoking authority).
- G1 implements Table A rows in order with frozen thresholds
  (doc 54 §thresholds): A2 Wilson; A3 dissociation
  (shortfall>0.5 AND probe_rmse<8.0); A4 probe_gain≥0.10;
  A5 transient decay; A6 alternations≥6 with no probe gain.
  Row-level unit tests pin each mapping. D1 follows Table C
  order (single-tick surprise, fired probe, 30-tick at-cap +
  shortfall).
- `resolution_success` prose reconciled to code (doc 50 s10):
  non-degradation vs matched reference, explicitly not a
  meaningful-improvement claim.

Thresholds (frozen, implementation-level, no protocol change):
persist>0.3, probe_gain≥0.10, shortfall>0.5, probe_rmse<8.0,
alternations≥6, D1 at-cap≥0.9, posterior<0.45 UNKNOWN.

## 3. Track B3 certification (engineering streams 500–519)

Full matrix (20 seeds × 6 arms, W=2500): G2 appropriateness
0.625; G1 0.188 (= never-diagnose baseline — G1 fired
usefully rarely on these streams); Random 0.25; spend ≡
kernel spend every row, zero ceiling overages. W sensitivity
(G2, 8-seed subset): 1250 → 0.667, 2500 → 0.667, 5000 →
0.667 — no verdict flip. Mechanism chain verified end to
end (investigate → revise → decide → govern → measure);
calibration assumptions flagged (feature independence
assumed, probe-bin coarse — recorded, not solved).

Scientific readiness: mechanism CERTIFIED for evaluation;
verdict itself requires fresh-seal protocol authorization
(not given). Remaining blockers: authorization decision,
fresh seeds, G1-comparator review sign-off.

## 4. Track B4 persistence fixture

`tests/test_persistence_fixture.py`: acquire on regime A
(MSE drops vs fresh init), checkpoint to store, work on
regime B, restore → byte-exact recovery of learned MSE,
functionally better than fresh init; no-retention control
diverges. Engineering prerequisite met; not a generality
claim.

## 5. Track C reproducibility

Clean-worktree run at the pushed commit (untracked files
excluded): recorded below after push. Test command:
`py -3 -m unittest discover -s tests`. Dependency state:
stdlib only, Python 3.12, `PYTHONPATH=src`. Flakiness note:
one earlier full-suite run showed 2 failures that vanished
on rerun while another track's untracked tests were changing
underneath; clean-tree result governs.

REPRO (2026-12-01, detached worktree at fc99362, untracked
files excluded): `py -3 -m unittest discover -s tests` →
**Ran 209 tests, OK** (Python 3.12.10, stdlib only,
PYTHONPATH=src). The +39 vs the shared tree's 248 are the
other track's untracked test files, absent here by design.
No failures, no flakes in the clean tree.

## 6. Verdicts

- Gate A: CLOSED. Kernel + governed paths trustworthy;
  demo division/prune/fund wiring carried as explicit Gate C
  entry criteria (not silent tech debt).
- Goal-0: mechanism certified, scientific execution STILL
  BLOCKED pending fresh-seal authorization.
- Recommended next: authorize fresh-seal Goal-0 protocol
  vote; authorize scoped demo-wiring (division/prune/fund)
  under Gate C with equivalence tests.
