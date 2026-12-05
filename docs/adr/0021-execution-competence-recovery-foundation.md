# ADR 0021: One execution contract, several strategies (R2/R3/R7 foundation)

Status: **accepted; S1, S2 and S3 implemented**, S2 and S3 2026-12-05
(proposed at `c286cfa`, design frozen at `bd785e4`, S6 checkpoint `a2d9d12`).
Neural training as staged work remains a later slice
([ARCHITECTURE](../ARCHITECTURE.md), R2/R3/R7).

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
`spending(..., fail_cost=cost)` plus the existing cell restore, and replaces
the Observatory-only hold settlement (`kernel/recovery.py:_settle_holdings`)
with one kernel reconciler that Runtime open and undo-to-cut both call.
Authoritative: Budgets and kernel recovery.

A holding record today is `{budget, remaining, state: HELD}`: no owner and
no phase, so recovery cannot tell why a hold is live. S1 first makes the
evidence durable. Each holding records the opening Store session and an
attempt phase, `reserved` then `started` (written in the same transaction
that begins work), plus the `governed_job` key when one owns it. The
reconciler then decides from evidence alone, never from age or restart:

| Evidence at reconciliation | Action |
| --- | --- |
| Owned by the current live session | Preserve |
| Dead session, phase `reserved` (work provably never began) | Release in full |
| Dead session, phase `started`, no terminal receipt | Settle the remainder as spent (conservative liability) |
| Owned by a `governed_job` attempt | `reconcile_job` decides: exact cost from a durable terminal receipt, else the job's unknown-outcome rule |
| Legacy record without phase or session | Settle as spent: no evidence, no refund |

Settlement is idempotent: a reconciled hold is terminal and a second pass
changes nothing. Acceptance tests interrupt the process before execution,
during execution, during settlement and after terminal receipt
publication; run reconciliation twice; and reopen through plain Runtime,
not only Observatory recovery. Normal-path tick charges and the 120-cycle
parity digest stay unchanged; frozen runners stay untouched.

Every hold carries the evidence: `Budgets.hold` writes session and phase
`reserved`; `spending`, `governed` and `governed_job` mark `started` in the
transaction that begins work. Only records written before S1 are legacy.

Correction to `c1ca6f6`: `tests/test_hold_recovery.py` first asserted
`spent == 3` for a hold abandoned before any work began. That encoded a
blanket "abandoned means spent" rule. Under this table the case is
`reserved` in a dead session, so the correct outcome is a full release; the
test now asserts that. The conservative outcome stays required where work
started, and the four-case tests add it explicitly.

**S2 (R2+R3): competence version from Forest.** Forest exposes a per-net
competence identity and version that changes exactly when weights change:
training, growth, inheritance, distillation, structural modification and
restoration to a different model state. Activities checks that version at
dispatch and promotion instead of `digest(cell.params)`. No second version
registry: the version lives with the weights. Retires descriptor versioning
as a competence claim (`runtime_bridge` keeps descriptors for display
only). The same version feeds Directory attribution (doc 141), lifecycle
invalidation and retained-artifact compatibility. Acceptance: training
between compute and commit refuses promotion; every mutation path above
moves the version; a read-only job never moves it; restart restores the
version with the weights.

S2 as implemented. The version lives on `TinyNet`:
`lineage.generation.revision.digest`.

- **Lineage.** An owner-held token, kept out of `snapshot()` so model-state
  digests and parity evidence are unchanged.
- **Generation.** Moves on `Forest.add_net` and `remove_net`.
- **Revision.** Monotonic. Moves on training (before the first update, so a
  partial failure moves it too), growth, shrinking, a `restore` to a
  different state, and `changed()` for writes made outside the class
  (`Organization.mutate`, division).
- **Rollback.** `population_state.restore` keeps the revision and generation
  high-water marks, and A→B→A is a new version.
- **Restart.** Restoring the weights alone (`restore`) is an import and moves
  the version. Only continuation (`resume` in Observatory persistence,
  `vars` adoption in `app/continuation`) brings the saved version back with
  its weights.
- **Activities.** `competence_version(worker)` checks the version at
  binding, dispatch, scope and commit:
  - A worker with an owner reports the owner's version. Otherwise the params
    digest stands.
  - An owner-held worker cannot be relabelled through result params.
  - `attach` refuses weights that differ from the committed version instead
    of overwriting them.
  - `runtime_bridge.ForestCell` gives every Observatory runtime cell its
    net's version, so descriptor params are display only.

Evidence: `tests/test_competence_version.py` (15 tests). It covers each
mutation path, read-only use, ABA, partial failure, rollback, availability,
resume against import, training between compute and commit refusing
promotion, descriptor relabelling, and attach after replaced weights.
233 focused Forest, Activities, recovery, continuation, Observatory and
development tests pass.

**S3 (R2): the Observatory on the Activities contract.**
`FrameworkServices` opens Activities with the declared profile and the
Observatory's staged work dispatches through `step_jobs`; serialized
`execute` remains the reference control. Acceptance: parity digest
unchanged under the serialized control; measured overhead, useful
concurrency and throughput against the current path; 24/24 recovery drills.

S3 as implemented.

- **Profile.** `Engine(activity_profile=...)` (CLI `--activity-profile`)
  declares the execution profile, and `FrameworkServices` opens Activities
  with it. Activities keeps the profile durable and refuses a mismatched
  owner when it is constructed.
- **Reference control.** `serial` is the reference and its path is
  unchanged.
- **Concurrent profile.** `concurrent` (4 workers, per-cell capacity 1,
  analysis declared read-only) admits each cycle's analysis jobs. It binds
  them round-robin over the runtime cells and dispatches them in one
  `step_jobs` wave through the Scheduler's bounded dispatcher.
- **Competence version.** Both profiles check the Forest-owned competence
  version (S2).

Evidence is in `experiments/s3/`.

- **Parity.** The 120-cycle digest is `a57be0cf56d2bdb9` under both profiles.
  It equals pre-S3 HEAD. That digest changed from `d563c22e8301725a` at
  `9844e2c` (fixture isolation): treasury reserves differ, while every net,
  edge, probe and metric is identical to `768a84f` across all 120 cycles.
  S2 did not move it.
- **Overhead, concurrency and throughput** (`tools/s3_dispatch_measure.py`,
  120 cycles, two runs per profile):
  - The same 41 jobs completed with the same results under both profiles,
    with budgets balanced.
  - The largest wave was 1. Research capacity is 1, so the current workload
    never has two analysis jobs ready together, and useful concurrency is 0.
  - Dispatch costs 0.12–0.18 s per 120 cycles under serial and 0.14–0.15 s
    under concurrent, within noise. Total cycle time is unchanged.
  - The concurrent profile is qualified as correct and available. It earns
    nothing until the workload offers parallel staged work, so serial stays
    the default.
- **Recovery drills.** The new `concurrent` drill configuration ran 24
  trials: 21 checked, 3 skipped by the drill's own applicability rules,
  0 failed. The default configurations also ran 24 trials (21 checked,
  0 failed). This matches the S1 record.
- **Tests.** `tests/test_s3_observatory_activities.py` checks profile
  equivalence, refusal of an unknown profile, the durable profile against a
  switch, and the Forest version on runtime cells.

**Later (after S1-S3): neural training as staged work.** Training jobs
admitted and settled through the same contract while keeping private-copy
waves as their strategy. Designed after S2 fixes the version domain.

## Acceptance conditions (added at `b67ffaa` review)

1. **Session identity and fencing.** The session is a random ID minted when
   the Store opens and persisted with every hold, never an OS process ID.
   Fencing is the existing exclusive Store lock (`kernel/store.py`, released
   when the process dies): while this Store is open, a hold from any other
   session has no live owner. The `reserved` to `started` transition is
   committed **before** the work runs, so a crash can never refund consumed
   resources. Recovery charges are journaled as `settled-abandoned`,
   separate from measured consumption, and never counted as physical work.
2. **No competence ABA.** Forest keeps four distinct identities under one
   owner: cell identity, availability generation, a competence revision that
   only increases, and a model content digest. Promotion checks the revision,
   never the content digest, so restoring older weights into a continuing
   organism creates a new revision and pending activities cannot regain stale
   promotion rights. An exact whole-organism checkpoint continuation restores
   the revision counter with the weights. Directory and retained artifacts
   may match on content digest for recognition only.
3. **One settler per liability.** Each outstanding hold has exactly one
   owner of its settlement: the `governed_job` attempt (`reconcile_job`) if
   one owns it; else the kernel reconciler. Runtime open and Observatory
   undo-to-cut call the same reconciler instead of separate passes. A
   settled hold is terminal, so repeated or overlapping recovery is a no-op,
   and a test runs every recovery entry point over the same liabilities.

## S1 implementation record

- `Store.session`: random per open, fenced by the exclusive lock. Holdings
  record `session`, `phase` and optional `attempt`; `Budgets.start` commits
  `started` before work; `Budgets.reconcile_abandoned` is the one settler
  and journals `settled-abandoned` with its evidence.
- `spending` starts the hold before its block; `governed` and `governed_job`
  hold with `started=True` (the job's hold names its attempt).
  `Scheduler._step` now uses `spending(..., fail_cost=cost)`.
- Two counterexamples found in implementation, both resolved inside the
  frozen design rather than by changing it:
  1. Raw `hold()` callers outside the three kernel contracts (Forest
     development, training waves, structure, intent spend, goal0 control)
     began work without recording `started`, so a crash would have refunded
     consumed work. Each now holds with `started=True`.
  2. Runtime open would have settled holds that a committed undo-to-cut or
     continuation profile owns, moving the ledger head those owners verify.
     Runtime open now defers when such an owner exists (one settler per
     liability); undo-to-cut settles through the same reconciler.
- Tests that encoded the blanket rule were corrected to the four-case
  table: `test_recovery` money tests and drill invariant I2 now allow
  never-started reservations to return. `tests/test_hold_recovery.py`
  covers all interruption points, idempotent reopen, the governed-job
  owner, legacy records and the shared settler.
- Evidence on `a2d9d12` + S1: full suite 1,082 OK (no expected failures),
  parity `d563c22e8301725a` unchanged (4.4 s, baseline 5.0 s), recovery
  drill 24 trials, 21 checked, 0 failed.

## S6 interruption sweep (after S1)

The S6 driver sweep (doc 143) found one kernel gap in S1's single-settler
rule: standalone `governed_job` attempts had an owner (`reconcile_job`) that
nothing invoked. Runtime resume now invokes it for orphaned attempts on the
resumed budget, deferring to undo-to-cut and continuation owners as before.
Instruments maintenance and S6 orchestration repairs stay with their owners.
Sweep: 335/335 and 88/88 interruption points recovered, 0 duplicate effects.

## Consequences

- S1 touches `Scheduler`, `kernel/recovery.py` and Runtime resume; S2 and
  S3 touch `Activities`, which the S6 slice uses. All three wait for the
  S6 checkpoint.
- Convergence metrics after S1-S3: admission mechanisms 4 to 3 (all
  kernel-owned), duplicate competence representations 1 to 0, recovery rules
  2 to 1.
- Not decided here: the checkpoint manifest (M2, A01/A02) and training as
  staged jobs. Both build on S1-S2.
