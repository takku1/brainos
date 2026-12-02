# 116 M0 baseline preservation and M1 contract repairs

Date: 2026-12-02. Baseline: `9fa3bcd990611ff698c1b9feac17ab3d16005b0a`.
The user accepted docs 107-114 as the working architectural direction
and authorized M0/M1. Live migration, ground-up replacement and M8
remain excluded. M2/M3 retain their evidence-backed prerequisites.

## M0 preservation

`tools/preserve_baseline.py` saved a committed source archive, raw
working-file identities, Python/package versions and 599 readable
report/log artifacts. All 409 tracked baseline files are identified.
Source and evidence archives passed CRC checks. The source archive was
restored and its original staged-execution harness completed 18 cases.

Local preservation set: `results/brainos3-m0-m1/baseline-9fa3bcd/`.

| Artifact | Identity or result |
| --- | --- |
| `source.zip` | SHA-256 `3564f041e0c94e4cd5c68a83f7c7883275ebbf5e0f3f2ed6bceb90dd0b260407` |
| `evidence.zip` | SHA-256 `b43491a9f04bc2bb134b0e8929c012f96dcd2bc04fd89f7997e7a3126d9cc38d` |
| `live-backup.db` | SQLite online backup, `quick_check=ok`; digest and journal head in manifest |
| `checkpoint.json` | Independently captured checkpoint, cycle 14850; digest in manifest |
| `capture-tool.py` | Exact source of the capture tool used, matching its manifest hash |

The live database was read through SQLite's backup API, without stopping
or migrating the organism. Database and checkpoint are separate captures,
**not a certified common cut**. A01 remains open. The evidence archive
covers readable JSON/JSONL/log/text report artifacts; older database and
model payloads remain in place rather than being silently described as
duplicated. No spent or sealed scientific seeds were opened for tuning.

## A03 failure settlement

Callable failure pricing now receives the original operation exception.
Its declared consumption is charged once, clamped per reserved unit,
and the remainder is released in `finally` before the original exception
propagates. A failing or invalid failure-pricing callback conservatively
charges the reserved cap and adds a diagnostic note to the original
exception. Existing literal and absent failure-cost behavior is retained.

The regression suite exercises multi-unit costs, a zero-cost callback,
over-cap/unknown-unit reports, pricing failure, invalid pricing and
interrupted work. Real Runtime/Store budget audits and journal checks
verify settlement and absence of stranded holds.

## A04 feasible joint decisions

The regulator submits every eligible known-positive alternative to the
existing reference selector. Optional conflict groups enforce at most
one alternative per conflict inside the search. It no longer selects
one per-conflict winner before checking the common budget. Opaque item
indices avoid delimiter collisions in caller names.

The selector keeps fractional scalar costs without rounding them into
free work, rejects invalid budgets/costs/values, and favors lower cost
on equal net value. The ungrouped reference remains available to old
callers. This is still an exponential small-n reference, not a scalable
organism-wide optimizer or the full M3 resource-vector contract.

Regressions cover the original budget-5 example, global cheaper-alternative
tradeoffs, one-per-conflict exclusion, fractional costs, identity
collisions, unknown values and malformed numeric inputs. A 120-example
generated test compares selected value with independently enumerated
feasible subsets and checks budget feasibility and input ownership.

## Verification scope

The 32 existing focused governance/regulation/Rev3 contract tests passed
on the baseline. The new 15-test suite failed before repair, including
the original failure-settlement and affordable-alternative reproductions.
Its generated selector counterexample shrank to alternatives
`[(cost=0, net=1), (cost=1, net=2)]` at budget zero. All 47 focused checks
passed after repair. An initial post-repair run exposed a missing math
import, corrected before the passing run.

The original 18 staged-execution summaries match after repair exactly,
including semantic hashes, spending and observer-count controls.
No claim about new scientific superiority follows from that parity.

Another workstream changed cyber, Forest and training-wave code during
the full check. Its edits were preserved. M1 verification therefore uses
an isolated restored baseline plus only the three repaired source modules
and the new regressions. The exact overlay is recorded in
`results/brainos3-m0-m1/m1-verification-inputs.json`; execution logs and
parity results are alongside it. Combined-worktree integration was checked separately in a fixed snapshot.

The pinned isolated run passed **654 tests in 204.245 seconds**, exit 0.
Its repaired source and regression hashes match the current M1 files.
The 18 staged-control summaries also match when executed in that same
isolated tree. Forty-five frozen runner/protocol files remain
byte-identical to the preservation manifest. New tests and the
preservation tool are lint-clean; eight remaining configured lint
findings predate this repair.

The first isolated attempt was rejected by the existing provenance
guard: the editable installation imported the shared checkout instead
of the snapshot (608 tests attempted, 77 errors with that provenance
cause). The rerun pinned `PYTHONPATH` to the isolated `src` and `demo`,
verified module origins, and left the guard intact. Earlier shared-tree
and intermediate isolated checks were interrupted when their inputs
were changing; they are not reported as passes.

The current preservation tool also passed a separate real Git/SQLite
fixture: committed source and report capture, copied-database integrity,
independent checkpoint capture, unsafe-output rejection, existing-output
rejection and dirty-baseline refusal. The actual M0 capture tool's exact
bytes are separately preserved, so later tooling improvements do not
rewrite its execution identity.

## Combined integration follow-up

The fixed combined snapshot passed **666 tests in 192.949 seconds**
(`full-combined-final.log`: unittest `OK`). Its first run exposed an
outdated hardcoded context in the health test; the concurrently updated
version uses the current environment context and also passed alone.
The final snapshot includes that update. PowerShell reported process
status 1 while wrapping socket ResourceWarnings as NativeCommandError;
this is recorded separately from unittest's passing summary. The earlier
combined run failed one test and is retained as failure evidence.

## Next bounded work

M2 needs a common durable checkpoint cut and recoverable cross-owner
lifecycle transitions; component snapshots alone are insufficient.
M3 needs compatible horizons, units, identities, applicability versions
and typed artifact dependencies around the existing contracts. Neither
M1 repair closes those gates. M4 remains the target: one persistent
learner's inquiry and discovered distinctions must improve actual
competence/actions under an independently scored continuation comparison.
Latent alignment and Spiral remain optional research mechanisms.
