# ADR 0021: One execution contract, several strategies (R2/R3/R7 foundation)

Status: **proposed**, 2026-12-03, at `c286cfa`. Implementation is authorized
only after the parallel S6 session commits and the Activities interface is
coordinated ([ARCHITECTURE](../ARCHITECTURE.md), R2/R3/R7).

## Context

Inspection of the five execution paths in the contract's drift table found
one admission mechanism per path, not one contract:

| Path | Admission and settlement | Version check | Crash behaviour |
| --- | --- | --- | --- |
| Staged jobs (`Activities._execute_staged`) | `governed_job`: permit, durable attempt, settlement | `digest(cell.params)` of the Scheduler companion Cell | `reconcile_job` fences unknown attempts |
| Concurrent staged jobs (`Scheduler._concurrent_jobs`) | Same, plus per-cell leases and commit-time `scope()` | Same | Same |
| Periodic ticks (`Scheduler._step`, via `runtime_bridge.tick_runtime`) | Hand-written hold, charge in `finally`, release | None | Hold stays live |
| Neural training (`Forest` training sites, `training_wave`) | `kernel.development.spending` with `fail_cost` | Forest-internal | Hold stays live |
| Immediate effects (structure, intent, devops) | `governed` | n/a | Hold stays live |

Three facts drive the design:

1. **Competence is checked against the shadow.** Activities versions
   competence as `digest(cell.params)` where `cell` is the companion Cell
   that `runtime_bridge.sync_runtime` fills with Forest descriptors. A
   staged job's stale-competence refusal therefore guards descriptors, not
   the TinyNet weights Forest actually trains.
2. **The tick path duplicates a kernel contract.** `Scheduler._step`
   re-implements `spending(..., fail_cost=cost)` by hand (charge even on
   failure, release in `finally`), plus a cell restore on refused charge.
3. **Recovery differs by owner (verified).** A process killed between
   `budgets.hold` and settlement leaves the hold live: probe at `c286cfa`
   gave `holding_counts == {live: 1}` and `available 7 / spent 0` of 10
   ticks after `Runtime(resume_budget_id=...)`, permanently. Kernel
   undo-to-cut recovery (`kernel/recovery.py:_settle_holdings`) does settle
   such holds as spent, but only on the Observatory's recovery path. Plain
   Runtime resume, used by the S6 slice, never does.

## Decision

Unify the **contract**, keep the **strategies**. Every unit of execution,
whatever its strategy, must satisfy the same seven obligations through
existing owners:

| Obligation | Owner | Rule |
| --- | --- | --- |
| Admission | Authority + Budgets | Permit and reservation before work; refused admission costs nothing |
| Capacity | Activities leases / Scheduler slots | Per-cell, never a global barrier |
| Version | The authoritative competence owner (Forest for neural competence) | Checked at dispatch and again at promotion |
| Dependencies | Activities | Every wait ends: resolved, cancelled, failed or unknown |
| Settlement | Kernel (`governed`, `governed_job`, `spending`) | Attempted work is paid, including failed and rejected work |
| Terminal outcome | Kernel receipts | Blocked-before-admission, failed-after-attempt and crash-unknown stay distinct |
| Recovery | Kernel | One rule for every owner: a reservation whose attempt cannot be reconciled is settled as spent, once |

Strategies that legitimately differ and stay distinct (doc 129):
`governed` for immediate effects, `governed_job` for durable staged
attempts, `spending` for in-memory neural computation inside an owner,
private-copy waves for parallel training. No new scheduler, controller,
state registry or ledger.

## Slices

Each slice replaces a path, carries its R7 crash tests in the same change,
and updates the convergence metrics and drift checks.

**S1 (R2+R7): tick admission and the common hold reconciler.**
Replaces the hand-written hold/charge/release in `Scheduler._step` with
`spending(..., fail_cost=cost)` plus the existing cell restore. Moves
"settle an unreconcilable live hold as spent, once" from the Observatory-only
undo path into one kernel reconciler that Runtime resume and undo-to-cut
both call (holds owned by an admitted `governed_job` attempt stay with
`reconcile_job`). Authoritative: Budgets and kernel recovery. Acceptance:
the probe above fails before and passes after; settlement is idempotent
across repeated resumes; normal-path tick charges and the 120-cycle parity
digest are unchanged; frozen runners untouched.

**S2 (R2+R3): competence version from Forest.** Forest exposes a per-net
competence version that changes exactly when weights are committed;
Activities checks that version at dispatch and promotion instead of
`digest(cell.params)`. Retires descriptor versioning as a competence claim
(`runtime_bridge` keeps descriptors for display only). Acceptance: training
between compute and commit refuses promotion; a read-only job never moves
the version; restart restores the version with the weights.

**S3 (R2): the Observatory on the Activities contract.**
`FrameworkServices` opens Activities with the declared profile and the
Observatory's staged work dispatches through `step_jobs`; serialized
`execute` remains the reference control. Acceptance: parity digest
unchanged under the serialized control; measured overhead, useful
concurrency and throughput against the current path; 24/24 recovery drills.

**Later (after S1-S3): neural training as staged work.** Training jobs
admitted and settled through the same contract while keeping private-copy
waves as their strategy. Designed after S2 fixes the version domain.

## Consequences

- S1 touches `Scheduler`, `kernel/recovery.py` and Runtime resume; S2 and
  S3 touch `Activities`, which the S6 slice uses. All three wait for the
  S6 checkpoint.
- Convergence metrics after S1-S3: admission mechanisms 4 to 3 (all
  kernel-owned), duplicate competence representations 1 to 0, recovery rules
  2 to 1.
- Not decided here: the checkpoint manifest (M2, A01/A02) and training as
  staged jobs. Both build on S1-S2.
