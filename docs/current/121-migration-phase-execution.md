# 121 Incremental migration execution and remaining gates

Date: 2026-12-02. Continues [111](111-brainos3-migration-plan.md) after
the user's instruction to proceed through the phases in order. This is an
execution report, not another redesign proposal. Prior M0/M1 evidence is in
[116](116-m0-m1-contract-repairs.md). Existing live state was not migrated.

## Phase position

| Phase | Executed outcome | Remaining deciding gate |
| --- | --- | --- |
| M0 | Source/evidence preservation and independent SQLite backup completed | A captured database plus a separately captured JSON file is still not a common cut |
| M1 | A03/A04 repaired with regressions; frozen staged controls retained | No open defect in the qualified repair scope |
| M2 | Opt-in common-cut profiles, cross-owner retirement/spawn, paid Activities recovery implemented and exercised on disposable databases | Complete Observatory owner profile, all dynamic development adapters and workload-specific crash drills remain unqualified; A01/A02 are not globally closed |
| M3 | Proposal schema 2, compatible valuation and typed artifact references implemented without changing legacy callers | KnowledgeBase/skills/memory owner adapters, consumer migration and measured overhead remain open |
| M4 | One persistent learner performs overlapping useful work and inquiry through Activities; induced distinctions feed its actual action competence; restart comparison passes | Synthetic tabular engineering pilot only; no advantage over raw tabular learning, no live Forest discovery-to-competence integration or D3 generalization qualification |
| M5 | Existing communication mechanisms retained | Requires qualified M2-M4 composition, autonomous consultation, recipient assimilation and matched-cost recall evidence |
| M6 | Existing development and comparison mechanisms retained | Requires the preceding contracts plus qualified transfer, mentorship and competing-development experiments; registration is not mentorship |
| M7 | Existing lifetime specification retained | Calibrate the five baseline implementations, freeze a versioned protocol, then generate untouched evaluation worlds; no confirmatory result yet |
| M8 | No default or live-organism switch | Requires demonstrated M7 outcomes, recovery qualification and the existing explicit compatible-migration authorization boundary |

M3 compatibility mechanics and an isolated M4 pilot are permitted parallel
tracks in doc 111 while full M2 integration remains open. They do not bypass
that prerequisite for live promotion. The phase sequence has not been declared
complete merely because an isolated test profile passed.

## M2 implemented boundary

`app/continuation.py` composes existing owners behind the existing Store mutex.
Trusted setup declares a named, versioned owner profile and supplies factories.
No callbacks are loaded from checkpoint data. A Forest profile must declare
its environment owner and share the Runtime's controlled clock and governance.

Common cuts publish a new directory containing a SQLite online backup, owner
state and checksums. Restore checks the profile/schema, principal, budget
identities and journal head, and resumes the copied database's existing funding.
The cut is immutable; it never overwrites a live database. Scheduler deadlines,
sequence counters, inboxes, allocator RNG, Medium history, neural counters,
routing state and dormant relationships are retained. Unknown owner data fails
closed instead of being pickled. Forest/model rollback semantics are unchanged.

Reversible population bookkeeping shares one Store transaction with the owner
frame. Retirement archives the neural payload, invalidates bindings, removes
population membership, reconciles responsibility moves, retires Exchange
generations and commits the final receipt. Already running attempts must settle
first. Spawn attaches an already prepared child and optionally transfers named
responsibilities while retaining its parent. Child preparation/training and
scientific qualification remain separate obligations.

An optional trusted checkpoint hook in `governed_job` and `reconcile_job` records
owner frames in the existing admission and settlement transactions. Activities
opts into that hook only when explicitly bound to a profile. During promotion,
the execution snapshot uses the durable competence version before the Cell's
post-commit attachment. On interruption the original reserved cap is settled
once and the attempt becomes unknown; it is never silently replayed.

Observed checks include real process exits at six retirement boundaries,
immediately after retirement commit, and during a paid job. Exception injection
also covers six spawn boundaries. A copied-cut continuation matches neural
state, scheduler choices and all three budget records over five subsequent
cycles. Tests retain unrelated holds and archives, reject wrong permits,
missing owners, schema mismatches, incompatible clocks, corrupt database pairs
and attempts to restore an older cut onto a newer ledger.

This is a qualified single-writer test composition, not certification of all
possible Runtime/Observatory callers. Arbitrary external side effects and
unregistered in-memory policy state remain outside its contract. Metadata
transactions must never wrap computation to erase actual attempted expenditure.
See [ADR 0011](../adr/0011-opt-in-continuation-profiles.md).

## M3 compatibility mechanics

`Proposal(schema=2, ...)` requires scope, applicability versions, distinct
evidence roots, matched continuation reference, horizon, utility unit, resource
conversion, bounded trial and recovery owner. `valuation.proposal_net` refuses
stale or unauthorized applicability and returns `None` for unknown or
incomparable estimates. Comparison requires the same conversion schedule.
Legacy Proposal and candidate callers retain their behavior.

`kernel/artifacts.py` defines references, not a second payload store. Trusted
typed-owner resolvers must return the canonical reference and matching payload
digest. A real completed producer receipt must bind that digest and owner.
Dependencies are traversed within a declared bound. Foreign ownership needs an
explicit allowlist. Producer completion alone does not establish independent
scientific qualification; that remains the payload owner's responsibility.
See [ADR 0012](../adr/0012-opt-in-candidate-and-artifact-envelopes.md).

## M4 engineering pilot and negative comparison

`demo/cognitive_slice.py` uses the existing Scheduler, Activities, governed-job
protocol, ConceptRefiner and Cell competence. It does not create another
scheduler or claim to drive the live Forest. One learner has separate work and
inquiry bindings. Paid observations feed refinement; practice fits an action
head on the induced representation. A representation change invalidates the
previous head. All 44 jobs use the same admitted operation path and explicit
unknown-value trial envelope. Inquiry scheduling is scripted; endogenous useful
objective formation is not established.

The synthetic world has 12 opaque observed codes and three action-dependent
outcome groups. A separate evaluator scores 120 draws from a private evaluation
stream; it does not supply hidden categories to the learner. This evaluates new
draws from the same vocabulary, not generalization to unseen encodings. There
are three engineering seeds, three arms and both structured and null worlds:
18 cases, plus an exact restart comparison with pending work.

| Structured worlds, all three engineering seeds | Before learning, mean return | After learning, mean return | Declared cost |
| --- | --- | --- | --- |
| Induced concepts used for actions | -0.37 to -0.23 | 1.00 | 198 |
| Raw tabular control | Same paired starting values | 1.00 | 198 |
| Coarse control | Same paired starting values | Unchanged | 198 |

The concept arm acquires three useful distinctions. Null worlds retain one
concept and stay at return 1.00. Restart results, competence digests, receipts,
spending and binding-local state match the uninterrupted run. These observations
demonstrate causal integration mechanics. They do **not** show superiority over
raw learning. Costs are declared proxy flops, not measured processor
instructions or evidence of a CPU optimization. All arms execute the same probe
and refinement schedule; this is not a tuned conventional lifetime baseline.

The original probe order aliased the ConceptRefiner's alternating training and
validation split: each observation/action pair appeared on only one side. The
refiner correctly refused a useful split; raw learning succeeded. That failed
run remains in `results/brainos3-m2-m4/slice/summary.json`. The balanced order
puts every pair on both sides at the same total cost. Both orders remain
executable controls; this is engineering development, not sealed-seed tuning.

Reproduce:

```powershell
.venv\Scripts\python.exe demo/cognitive_slice.py --out results/new-balanced-slice
.venv\Scripts\python.exe demo/cognitive_slice.py --probe-order aliased-v1 --out results/new-aliased-control
.venv\Scripts\python.exe -m unittest tests.test_continuation tests.test_compatibility_contracts tests.test_cognitive_slice -q
```

Reports refuse to overwrite an existing summary. The final report includes
source hashes and per-job receipt summaries at
`results/brainos3-m2-m4/slice-final/summary.json`. The retained failed-order
reproduction is `aliased-control-replay.json` beside it.

## Verification and review scope

The first fixed combined snapshot passed 698 tests in 175.808 seconds, with
Python subprocess exit 0. It preceded the two admission-guard tests and final
pilot report/control refinements. The final snapshot inputs and raw execution
evidence are retained under `results/brainos3-m2-m4/verification-final-inputs.json`
and `full-suite-final.log`. The final combined snapshot passed **700 tests in
169.351 seconds**, Python subprocess exit 0. Every Python input still matches
that snapshot. The 18 staged-execution summaries remain exactly equal to the
M0 baseline, including semantic hashes and spending. The six new Python files
are configured-Ruff clean; the four touched legacy modules have 15 existing
findings, unchanged by code/message comparison against their committed baseline.
Existing socket ResourceWarnings are retained in the logs rather than recast
as a test assertion failure. New-file configured Ruff checks pass.
All 45 preserved frozen runner/protocol identities remain byte-identical to
the M0 manifest. The local documentation links were also checked.

A concurrent workstream subsequently added `epistemic_transfer.py` and the
standalone discovery/transfer tests without changing the verified Python
inputs. Those 11 additional tests passed in 5.402 seconds, exit 0, against
the qualified core. Their expanded snapshot is identified separately by
`verification-integration-inputs.json`; it is not retroactively included in
the original 700-test claim. The final combined-discovery evidence is retained
as `full-suite-integrated.log` and `full-suite-integrated-status.json`.
That expanded snapshot passed **711 tests in 182.977 seconds**, Python exit 0.
One further transfer-cost regression was added concurrently after its freeze;
the current four-test transfer module also passed in 0.228 seconds, exit 0.
Its exact hash and separate result are recorded in
`latest-transfer-regression.json`. No production Python input changed; this
extra assertion is not retroactively counted in the 711-test discovery run.

Concurrent research context is recorded in
[118](118-research-drivers-and-discovery-start.md),
[119](119-integrated-developmental-inquiry-research.md) and the bounded
[120 mathematical engineering check](120-aeod-standalone-engineering-check.md).
Their mathematical examples and transfer fixture are independent exploratory
evidence, not an automatic pass of M5-M7 or a replacement for the lifetime test.

Inline self-review covers the new continuation, artifact, pilot and regression
files and the changed Proposal/valuation/Activities/governed-job callers. It is
not an independent agent review or a new line-by-line repository audit. The
review found missing-environment and independent-clock admission gaps; both
were repaired with regressions before the final snapshot. Accepted ADRs from
earlier work were preserved. Concurrent cyber/research documentation and code
were retained and included in the combined verification snapshot.

The security review's data flow is trusted operator setup -> named owner/factory
adapters -> existing Runtime/Store, and data-only references -> typed resolvers
-> producer receipts. No checkpoint imports executable code. Scope is local
operator-controlled copies; no network parser or hostile-code sandbox is added.

| ID | Element / threat | Rank and response | Evidence |
| --- | --- | --- | --- |
| S1 | Spoofed lifecycle principal or target | Mitigated by existing operation-bound permits | `app/continuation.py`: retirement/spawn authority checks; wrong-permit regression |
| S2 | Forged artifact lineage or qualification | Mitigated by canonical typed-owner match, payload digest and completed bound producer receipt | `kernel/artifacts.py`: `resolve_reference`; forged owner/version/receipt regressions |
| S3 | Changed or mismatched checkpoint pair | Checksums and identity/head checks detect corruption; hashes do not authenticate an untrusted producer | `app/continuation.py`: `inspect`/`restore_capture`; corrupted-pair regression |
| S4 | Callback injection or privilege via saved data | Trusted factories are supplied by setup; no pickle/eval/import-by-saved-name | `app/continuation.py`: `register_execution`; unknown kind refused |

Self-review verdict: approve the opt-in engineering scope; broader live and
scientific adoption remains partial under the gates above. This is not a
blanket repository security certification or an acceptance of untrusted inputs.

## Next executable packages

1. Qualify the complete Observatory owner set on a disposable copied run,
   including research callbacks/queues, acquisition state, runtime clocks,
   development trials, regulator histories and pending retention dependencies.
   Account for arbitrary interruption, not only clean checkpoints. Keep the
   current organism running under its existing path until this passes.
2. Add typed-owner adapters and consumers to M3 without inventing qualification
   metadata for legacy artifacts. Measure frame and reference-validation cost.
3. Connect discovered distinctions to actual Forest competence through a staged
   adapter and compare against a strong raw-learning continuation. Extend the
   task beyond repeated known observation keys. Preserve the equal-performance
   raw result; it is a constraint on the next experiment, not a result to hide.
4. Advance M5/M6 integration only with their prerequisite composition qualified.
   Calibrate and freeze M7 before confirmatory worlds; keep M8 gated on evidence.

Plato's Key and Spiral remain optional. No scientific or live-integration gate
has been waived on the basis of an increased engineering test count.
