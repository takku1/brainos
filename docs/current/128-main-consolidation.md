# 128 — Main consolidation and correctness

Recovered Claude session `72e8ee6e-d7d1-40e0-9cd3-3d5d357e3cc4` using the
supplied fault-test search key. Baseline HEAD/local origin/main:
`ed62f6d6b89d678d4c0ccd9db9528a5cddf16b6f`. Repairs are working-tree changes
on main, not a committed release. No branch, live Observatory store, or
previously committed results artifact was changed.

## Correctness repairs

| Item | Result | Boundary |
| --- | --- | --- |
| 0.1 Bounded development | Implemented | Native training, gradient and distillation prices admitted before work; partial execution retains admitted debit. Declared compute accounting, not hardware instruction metering. |
| 0.2 Paid before promotion | Implemented | Settlement errors abort promotion; partial/committed charge detection avoids duplicate payment. Persistent ledger failure records unresolved expenditure. |
| 0.3 Population promotion | Forest-owned boundary repaired | Complete structural reservation; one Store transaction covers membership, weights and durable records. Failure restores live weights and registries, retaining attempted cost. Global Scheduler/Exchange/artifact atomicity remains open. |
| 0.4 Governance settlement | Implemented | Broken/invalid success pricing charges reservation and propagates; overruns explicitly recorded and refused. Legacy fail_cost=None still declares no consumption. Caller owns rollback of external effects. |
| 0.5 Recovery | Rechecked | 24/24 isolated interruption drills passed, zero skipped, across put/event/commit/cut/postcut/double modes and live/legacy/intent configurations. |

Fourteen Forest tests and nine structural tests cover admission, unpaid
promotion refusal, mirror failure, registration/removal failure, surviving
weight rollback, partial training, distillation failure and settlement errors.
Eleven dedicated governance tests cover pricing, invalid units, overruns and
cleanup. Independent review reproduced before-charge, after-charge and
persistent-charge errors. A permanently unavailable ledger cannot be forced
to record payment; unresolved expenditure blocks promotion.

## Reconciliation and experimental extensions

| Item | Result |
| --- | --- |
| 1.1 Branch/status truth | Engine foundation and recovery ancestry verified merged; outdated branch-only statements corrected. |
| 1.2 Traceability | [129](129-traceability-matrix.md) maps requirements, owners, integration, evidence and remaining work. |
| 1.3 Duplication | 129 records keep/consolidate decisions and gates; no second evolutionary controller. |
| 2.1 Comparative selection/dormancy | [130](130-development-valuation.md): optional selector, explicit arrivals and qualified wake; defaults unchanged. Ten engineering seeds with pilot/corrected protocols retained. Dormancy increased cost despite recurrence benefit. No calibrated economic or live persistence qualification. |
| 2.2 Conjunctive fallback | [131](131-competence-fallback.md): optional paid raw-key fallback improved known conjunctive cases but worsened unseen cases across three reused engineering seeds. Disabled and not live. |
| 2.3 AEOD S0/S1 | [132](132-finite-inquiry.md): finite pure-observation IG/EVSI, explicit unknown propagation and Proposal v2 valuation. 33 focused tests, including 100 generated problems against exhaustive policy enumeration. No live dispatch or S2+ claim. |

## Integrated acceptance

Complete regression: **817 tests passed in 229.577 seconds**, zero failures.
The final optional-selector file also passed all eight focused tests after
its last source edit. The suite emitted socket ResourceWarnings; these were
not test failures and socket cleanup remains a test-harness limitation.
Default parity:
120 cycles, population 3, digest `d563c22e8301725a`, unchanged from baseline.
Artifacts: `results/main-consolidation/{parity,recovery,acceptance}.json`.
The acceptance record includes baseline HEAD and source/test/tool SHA-256
hashes identifying the checked working tree. New results
are gitignored and require explicit inclusion when committing.

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -q
.venv\Scripts\python.exe tools\dc128_parity.py Z:\brainos 120 results\main-consolidation\parity.json
.venv\Scripts\python.exe tools\recovery_drill.py run --trials 24 --seed 128 --json results\main-consolidation\recovery.json
```

## Remaining gates

Later Gate 1 checkpoint: [142](142-concurrent-staged-activities.md) implements
opt-in concurrent Activities/Scheduler dispatch and nested semantic receipt
recovery. Full discovery passed 1,034 tests in 317.485s, exit 0; recovery 24/24,
zero skipped; 120-cycle parity unchanged. The 72-test focused bundle includes
four physical process-death scenarios. Source capture and the concurrent
session caveat are explicit in 142. This does not complete S6 or qualify global
cross-owner lifecycle atomicity.

Global cross-owner lifecycle atomicity and callback continuation remain open.
The subsequent opt-in S2 implementation is documented in
[133](133-finite-trajectory-admission.md); S3 onward stays gated by doc 127.
Causal discovery, adaptive instrumentation,
semantic inquiry and cumulative organizational intelligence are not established
by this repair. Doc 122 contains proposed mathematics and scoped tested
identities, not proof that the whole architecture is operational.
No database rebuild is required for these code repairs. Existing live data
has not been reset, migrated, or qualified by this work.

## Continuation checkpoint: S2

[133](133-finite-trajectory-admission.md) completes the next finite engineering
slice: full path survival, common history-based witness admission, explicit
model-mixture diagnostics and bounded search. Latest integrated regression:
831 passing tests in 308.585 seconds; default parity remains
`d563c22e8301725a`. Fourteen new tests include 100 generated models checked
against a full-path oracle; four intentionally faulty implementations were
detected by deterministic tests. Source and test identities are recorded in
`results/main-consolidation/s2-acceptance.json`.

Next gate is S3: retain models only when a complete latent-state history can
explain observations under declared process/measurement bounds, then pass that
set to S2. Define finite state/bound semantics explicitly before implementation;
an independent residual check at each sample is insufficient. S4 purpose and
evidence-time contracts are still required before live dispatch. Neither S2
nor the full regression certifies autonomous discovery or the complete audit.

## Continuation checkpoint: S3 and owner-requested Semantic Contracts prerequisite

S3 is implemented and focused-tested in [134](134-bounded-error-model-sets.md).
The owner then requested examination of `BrainOS_Semantic_Contracts_Rev9.html`
and explicitly ordered standalone tests, repairs, documentation, then
implementation. S4 changes have not started; [135](135-semantic-contract-conformance.md)
tracks the prerequisite. Twenty standalone verification tests pass;
durable lifecycle/recovery, alias and full qualification gates remain open.
Combined current S3/S2/Semantic Contracts bundle: 45 tests passed in 2.870 seconds.
Do not mistake this checkpoint for completion of the active S3–S9 goal.

Integration run: 859 passing tests in 263.814 seconds, with existing socket
ResourceWarnings. Three later adversarial test methods passed in the current
45-test focused bundle. The next concrete action is a temporary-Store Semantic Contracts
lifecycle prototype under tests/: expiry-before-dedup, same-key payload
conflicts, reservations/attempted charges, atomic internal commit, and
external-effect reconciliation drills. Only after those and the other gates
in doc 135 pass should the qualified seams enter S4/source integration.

## Semantic Contracts lifecycle/alias checkpoint

The feature is now named Semantic Contracts in maintained files. Source proposal
and accepted ADR filenames remain historical provenance. Current standalone
bundle: 81 tests passed in 16.153 seconds, including six real abrupt process-
death cases. The temporary-Store lifecycle, scoped CAS, reconciliation receipts,
revocation generations and bounded aliases are documented in doc 135.
The machine-readable record is `results/main-consolidation/semantic-contract-verifier.json`.

Next requirements: complete ordered-chain qualification and independent critical-
field/oracle checks; then map the qualified protocol to existing production
artifact, authority, Activities and receipt owners. Do not transplant the test
registry as a new production authority store. Keep optional codec/evaluation
gates distinct; no learned codec was added. Resume S4's local purpose/evidence
contracts in sequence using those ownership decisions. The goal remains active.

Integrated acceptance for this checkpoint: 898 tests passed in 264.200 seconds,
including the renamed modules and six abrupt process-death cases; no skips or
failures. Socket ResourceWarnings remain. Full current source hashes are in
`results/main-consolidation/semantic-contract-integration.json`. The next
discriminating test must reject forged per-case results carrying a known oracle
name/public manifest digest; add independently resolved score receipts and
critical-field round-trip checks before chain qualification and source integration.

## S4 and implementation-audit checkpoint

Independent per-case oracle and complete ordered-chain tests now pass (135).
S4's local purpose/evidence owner, opt-in proposal resolution and paid guarded
jobs are implemented in source and documented in [136](136-authorized-purpose-and-evidence.md).
The focused bundle has 117 passing tests; default 120-cycle parity remains
`d563c22e8301725a`. The full regression result is recorded below.

The owner's static audit was treated as hypotheses and reproduced: irrelevant
authenticated evidence passed, concurrent recovery duplicated receipts, a late
timeout regressed a terminal state, endpoint authorization could change before
dispatch, and terminal history exhausted active capacity. Counterexamples now
pass after the repairs documented in doc 135. The supplied HTML is unchanged.
The next AEOD step is S5; complete Semantic Contracts production owner and
experimental qualification remain open rather than being inferred from tests.

### S4/audit acceptance and next ordered step

Full unittest discovery reports **934 tests passed in 332.800s**, including
the six Semantic Contracts abrupt-death cases. Existing socket ResourceWarnings
remain. PowerShell wrapper returned 1 on redirected stderr; a zero-exit stderr
control reproduces that behavior. Preserve this distinction and the fact that
the native exit was not separately captured. The log, 287 captured source
hashes and frozen HTML digest are in
`results/main-consolidation/purpose-evidence-integration.json`; no captured
source changed during the run and no tracked results changed. Default parity
remains `d563c22e8301725a` over 120 cycles.

Next ordered step: implement S5 per ADR 0016, using captured configuration
versions/activation epochs and existing governed jobs/Continuation. The
[experiment draft](138-adaptive-instrumentation.md) is intentionally unfrozen:
resolve fixed-arm reinvestment of switching savings and consistent selector
pricing before evaluation. S6?S9 and full Semantic Contracts production owner,
Activities, authentication and learned-codec qualification remain unfinished.
Do not mark the overall goal complete or promote the test registry. Separate
shared-representation experiments being written by another worker were
preserved and are not evidence for this acceptance. No live process/store
was restarted, migrated or reset; no commit, push or deployment was performed.

## S5 instrumentation and S6 priority checkpoint

S5 source and experiment are documented in [138](138-adaptive-instrumentation.md).
The completed 100-world engineering result is +0.14425 correctness fraction
[0.12900,0.15950] at exactly 442 units per arm/world. Null worlds lose 0.05750
[-0.08000,-0.03375]. Both are retained. No default promotion is authorized.
Original and owner-fix replay artifacts are immutable and agree exactly.

Two implementation counterexamples were reproduced and repaired: new funding
or principal identities could fork the same target's configuration owner; and
caller mutation after admission could change the arguments actually observed.
The final focused S5/purpose/inquiry bundle has 33 passing tests. Eighteen are
S5 source/fixture tests, including two subprocess abrupt-death cases. The
preceding 951-test full pass belongs to the earlier snapshot; a new complete
suite and deterministic replay are running for the admitted-input repair.
Do not describe the earlier snapshot as final acceptance.

The owner prioritizes S6 over harmonic work. Its requirement/control audit is
[139](139-unfamiliar-capability-development.md). Isolated harmonic files are
preserved, not imported as evidence for S5 or S6. A semantic runtime choice is
pending through the async question; do not assume paid-provider authority.
Meanwhile, prepare the authorized actual-data environment and strong controls.
The active objective remains all ordered steps, not just S5.

### Final S5 acceptance

Final full discovery: **952 tests passed in 283.162s**, exit status 0, with
existing socket ResourceWarnings. Captured source/protocol identities stayed
unchanged throughout. Final-source replay exactly matches every pilot,
evaluation and null result, trace and cost. Default 120-cycle parity remains
`d563c22e8301725a`. Artifact:
`results/main-consolidation/instrumentation-qualified-integration.json`.
This supersedes the earlier in-flight acceptance note, not its immutable
artifacts. S5's bounded mechanism and experiment gate are complete; it remains
opt-in and its null-case loss is retained. Proceed to S6, not further harmonic
research. S6 semantic runtime question remains pending before arm freeze;
environment/control preparation can proceed independently.

## S6 provider/substrate checkpoint: Q1 resolved

The owner selected local language-model-assisted S6 alongside structural-only,
direct semantic, ordinary cache, no-retention and developmental controls.
Adaptive consultation is secondary unless separable from the primary study.
The verified model pin and bounded engineering pilot are in 140; actual SQLite
observations/probes/internal writes are in 139. No external API spending is
allowed. No mandatory model dependency or new cognitive controller was added.

Twenty-eight focused provider/substrate tests pass. The three-call actual model
pilot passes its schema/resource checks; a candidate's non-null requirement
contradicts an observed accepted null. Do not label that candidate learned or
verified. Exact prompts, replies, token/time measurements and machine-wide GPU
samples are in `results/semantic-provider/engineering-pilot.json`; deterministic
record replay is not fresh inference. Model/runtime pin is in
`experiments/semantic_provider_pin.json` and ADR 0017.

Full regression is currently live under exec session 7285, log
`results/main-consolidation/semantic-provider-full-suite.log`; do not restart it
on an observation timeout. The source snapshot is
`semantic-provider-integration.json`. Default parity already passed 120 cycles,
population 3, digest `d563c22e8301725a`. Resolve the live result before final
acceptance. The previous 952-test result remains S5 evidence, not this tree's
completed regression.

Next after provider qualification: reproduce the Activities Store-mutex
serialization boundary, preserve default behavior and implement qualified
concurrent dispatch in the existing owner before binding long model calls.
Then implement typed relational hypothesis/competence learning, actual evidence
challenge, retained artifacts and recipient qualification with the same strong
controls. Do not execute natural-language/Python/SQL rules from model replies.
Freeze the S6 protocol before comparative data; the provider pilot is not that
experiment. S6?S9 and whole Semantic Contracts production qualification remain
open. The local server is loopback-only, cloud-disabled and intentionally left
available as requested; no running Observatory data was touched.

### Provider/substrate acceptance and next source action

The live suite above finished: **980 tests passed in 303.257s**, exit 0.
Core/test source hashes did not change. The other worker's isolated temporal
coordination fixture changed and is explicitly excluded, with no references
found in tests/src/tools. The matching source archive and exact scope are in
`results/main-consolidation/semantic-provider-integration.json`. Default parity
remains 120 cycles/population 3/digest `d563c22e8301725a`. No tracked historical
result changed; no commit, push, deployment or live Observatory reset occurred.

Activities serialization is now a reproduced finding, not just static review:
a paused handler owns the Store mutex and blocks a separate cell/activity.
Both jobs ultimately complete, spend two units and conserve resources.
Artifacts: `activity-serialization-baseline.json` (joint activity) and
`activity-independent-serialization-baseline.json` (separate activities).
The reproduction helper is `tools/activity_concurrency_probe.py`.

Resume with a design note/ADR and adversarial tests before editing this critical
owner. Preserve legacy execution/default parity. An opt-in concurrent profile
must release the Store mutex during work, limit cell execution capacity, keep
multi-cell activity state coherent, deduplicate competing dispatch, preserve
paid failed attempts, and recover without reissuing unknown model calls. Keep
one existing Activities/Scheduler execution/funding path. Do not add a separate
LLM worker/orchestrator. The current helper's --concurrent option targets that
future API; only its existing legacy baseline has run.

After that: implement and freeze S6 typed relational hypothesis/competence
learning and the strong matched controls under the pinned local model, using
actual SQLite evidence and independently verified retained/recipient skills.
The pilot's false non-null hypothesis is a concrete verification counterexample;
well-formed model text must not become authority or executable code. The full
ordered S6?S9 and Semantic Contracts integration objective remains active.
