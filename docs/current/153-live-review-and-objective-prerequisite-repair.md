# 153 Live review and objective prerequisite repair

Date: 2026-12-05. Scope: read-only live observations and isolated engineering
checks. No restart, live state migration or scientific qualification.

## Live evidence

GET `/api/snapshot` on the existing localhost:8077 Observatory returned cycles
13,313 and 13,643 in the same run, with `running=true` and no reported fault.
Snapshots are retained locally in `results/live-review-20261205.json` and
`results/live-review-20261205-followup.json` (ignored evidence artifacts).
The first snapshot SHA-256 is
`c2693a76d89c09bc2d2b9cf0c25bb887806c5f8d2f05cacc77af22b5efb543a2`.

At the first observation:

- Eight cells; seven reported at least 12 idle cycles. The 120-record health
  window reports 97 learning cell-cycles out of 960 (10.1%). The separately
  accumulated campaign-owner opportunity rate is 92.5%. These denominators
  and measurement intervals differ; neither alone proves a scheduler defect.
- Training accounts for 97.4% of measured window spend. The training budget
  audit reports balanced, reserves are 571,616 of 8,000,000. This does not
  establish physical-compute accounting or overall developmental health.
- No communication edges are measured in the current science block. This
  does not imply zero historical communication or demonstrate DRCF behavior.
- `framework.domain_learning.enabled=false`. The profile labels research as
  bounded exploratory validation with unknown benefit and explicitly disclaims
  independent knowledge verification. The 7,213 completed observations must
  not be reported as acquired, independently verified capabilities.

The existing run therefore remains evidence about its current procedural
profile, not acceptance of the opt-in O1 domain-learning path. Training fairness,
retention losses and campaign plateaus merit controlled follow-up. No training
allocation policy was changed from these observations alone.

## Confirmed defects and repairs

`ObjectiveRecords.objective_ready` previously filtered dependencies to the
current source revision. Revising parent wording or priority silently dropped
all prior prerequisites from admission. Cycle detection likewise ignored stale
endpoint relations, allowing a reverse dependency to close a cycle.

Two regression tests failed before the repair. Historical `requires` relations
now remain obligations: pursuit needs a resolved prerequisite and an explicit
relation binding both current endpoint revisions. Cycle detection includes stale
prerequisite relations. There is no implicit withdrawal on revision; a distinct
successor objective is required to change dependency structure until an explicit
withdrawal lifecycle is designed. Existing relations and revisions are preserved.

The `objectives` helper is classified active-core, reflecting its direct
Activities import and existing ownership under ADR 0028. This repairs the
architecture classification failure; it does not qualify autonomous goal policy.

The live health panel labeled the owner-opportunity rate as cell-cycle learning.
It also treated zero as a missing value when deciding health and reported
missing measurements as healthy. Regressions reproduced all three cases before
the readout repair. The panel now identifies the denominator, warns on measured
zero learning, and reports absent measurements as `not_measured` unless other
evidence warrants warning/critical status. Ranked findings use the same explicit
denominator. Routing, counters and training policy are unchanged.

## Verification and limits

Focused checks: objective graph 10, Activities 25, live domain learning 10,
architecture 9, health 9, Observatory spec 7, stagnation regressions 5: **75
tests passed**. The live-domain entry check starts and terminates its own server
on a dynamically allocated port and isolated temporary state; it does not use
the running operator instance. Sandbox denial of temporary SQLite access was
resolved by rerunning tests with approved access.

The edits have not been loaded into the existing process. No full-suite
regression, matched performance benchmark, O1-O4 qualification or DRCF
experiment was performed. These are correctness and diagnostic repairs, not
an optimization claim.
