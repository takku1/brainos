# 154 Post-reboot developmental audit and opportunity framing

Date: 2026-12-05. Scope: verification of the current procedural run, a bounded
routing repair, and proposed vocabulary. DRCF remains deferred. No live control,
threshold, population limit, reserve funding or run reset was changed.

## Evidence and loaded-process limits

The post-reboot snapshot at cycle 13,721 preserves run
`a6e588abccfe427cb62aef09b48427b3`, reports running without fault and a balanced
training ledger. The revised `owner opportunities` health label is visible.
This establishes activation of that readout, not execution of every repaired
objective path or an attested whole-process Git revision. The process does not
report such a revision. The inspected checkout baseline is `17ce586`.

Read-only captures:

- `results/post-reboot-review.json`: cycle 13,721.
- `results/developmental-stagnation-review.json`: cycle 13,879; SHA-256
  `2fa4b1d2af209a07c3c84a4c4abfed2f8c5ec8eca5f78b3e94a0ad570e318e2d`.
- `results/stagnation-audit-20261205/manifest.json`: existing bounded HTTP
  audit tool, cycles 13,926-13,927, six successful endpoint captures with hashes.
- `results/stagnation-budget-audit.json`: read-only SQLite snapshot of budget
  records at journal sequence 1,094,328. Adjacent captures are not an atomic cut.

## What is verified

| Concern | Evidence and interpretation |
| --- | --- |
| Capacity expansion | At 13,879: n8 761 parameters, n30 689, n41 797, n92 809, n154/n155 305, n162 149, n163 233. Historical 2,700-cycle parameter values were not independently recovered here. Current size is verified; the earlier growth ratios remain supplied comparisons. |
| Eight cells | Adaptive cap 8, ceiling 32. Last review fails no-starvation, reserves and child-survival gates. Keeping eight is explained by admission policy, not proof that eight is optimal. |
| Development funding | Latest 12 reported windows all refuse with `development reserve exhausted`, retaining no changes. ForestDevelopment caps a window at min(1.5M, 5% of currently available training reserves), admits work before execution and charges attempted work. This is a per-window constraint, not exhaustion of every resource pool. |
| Remaining resources | At 13,879 the training reserve is 354,014 FLOPs (4.4% of the 8M reserve cap), with recurring authorized income 350K/cycle. The later budget capture separately retains a large measurement pool, runtime ticks and research units. These are distinct resource classes; none is automatically transferable training capacity. |
| Training opportunities | Routing explicitly supplies trainees and therefore bypasses Forest `_pick`'s four-cycle floor. The live adapter call omits the optional cycle/last-trained inputs used by the unowned-cell rescue helper. All eight captured cells already own campaigns; enabling that helper alone would not guarantee their service. At 13,879 n41/n92/n163 have idle counts 131/128/149. Campaign arrival, eligibility and actual funding must distinguish intended inactivity from missed opportunities. |
| Peer communication | All 56 retained live-population Forest edges are retired: 27 no-beat-baseline, 24 below-margin, 3 no-beat-shuffle, 1 no-beat-stale, 1 generic retirement verdict. Forest excludes retired identities from rediscovery. No automatic version/context-sensitive retry of these same identities exists. This is current policy, not proof that communication could never help after learning or drift. |
| Objectives | Domain learning is disabled; the run is procedural numerical learning. The store summary has one activity intention and no objective graph records. Autonomous objective formation is not established by this run. |
| Widening | The router's `grow` request follows repeated stuck-error checks, then the engine governs and prices a direct `net.grow(2)`. That path does not run the comparative ForestDevelopment trial or show marginal lifetime value versus alternatives. Repeated checks need not be independent new observations. This is an unqualified heuristic, not demonstrated economic benefit. |
| Runtime counter continuity | Runtime ForestCells are recreated with fresh counters by `_make_cell`; Forest weights, experience and slot history restore separately. The 172 per-cell ticks at 13,879 are mirror-session counts, not lifetime neural experience. This discrepancy alone does not demonstrate lost learning. |
| Entity history | GET `/api/history/n8` returned events before and after restoration, including promoted/held and budget skips. The implementation scans the journal and matches exact `net`/`edge` IDs. A missing-history symptom is not reproduced universally; a specific failing entity/request is still needed. A reconstructed `cell-added` event at cycle 0 is not original birth evidence. |
| Zero developmental pressure | Health computes this scalar as recent cell additions plus removals. It is a churn count, not a measurement of unmet need, interference, coordination failure or valuable opportunities. Empty development `pressures` after a reserve-refused window likewise does not establish absence of need. |

These observations support a gap between local capacity expansion and integrated
cognitive organization. They do not establish that every expansion was useless,
that a small network is inherently better, or that changing resource/communication
thresholds would improve cumulative purpose outcome.

## Confirmed routing defect

Recent logs repeatedly handed context-406 between two owners, immediately
invalidating pending verification. `rebalance` excluded busy trigger campaigns,
but dedication moves a different campaign: its selected outgoing campaign was
not checked against pending trials. Another stuck owner could move it back
before the required actual campaign visits occurred.

A new regression failed on that ownership reversal. Dedication now excludes
outgoing campaigns with pending verification and continues without fabricating
a dedicated-owner growth request when no eligible outgoing campaign remains.
The test verifies preservation over intervening rebalances, JSON checkpoint
restore and eventual confirmation after two actual campaign observations.
This does not serialize unrelated work or guarantee any scientific benefit.
This new routing patch has not been activated in the existing process.

## Replace generic pressure with developmental need and opportunity

Use three explicit records, through existing owners:

1. **Need evidence:** a purpose-relevant shortfall, uncertainty or changing
   responsibility. Record scope, time window, observations, provenance and a
   denominator: eligible opportunities, actual arrivals or independent cases.
   Raw idle age, model size and population churn do not establish a deficit.
2. **Causal hypothesis:** competing explanations such as insufficient training,
   missing information, interference, capacity limits, failed translation or
   coordination costs. Preserve contradictions and unknowns. A high error alone
   does not identify capacity as the cause.
3. **Developmental opportunity:** a proposed action and comparison, with evidence,
   prerequisites, estimated benefit/uncertainty, costs, authority, horizon,
   verification and rollback/retention conditions. Use existing valuation
   candidates, DevelopmentLoop, Activities and typed competence owners.

A useful diagnostic vector can contain unmet-outcome rate, denied eligible
training opportunities, forgetting on repeated comparable tasks, unresolved
knowledge, intervention-measured coordination loss and resource infeasibility.
Components have explicit units, windows and sample counts. Unmeasured components
remain unknown. There is no accepted weighted sum or global drive variable.

For candidate operation d and declared control b, the proposed comparison is:

```text
V_H(d | evidence, b) = E[J_H(d) - J_H(b) | evidence]
J_H = purpose utility over H - total costs over H
```

Include acquisition, communication, maintenance, verification, transitions,
failures and retained liabilities; do not subtract costs twice if already in J.
Budgets and authority are feasibility constraints. Common utility units require
explicit conversion assumptions; incompatible estimates remain incomparable.
Unknown value remains unknown and may justify a bounded information-gathering
trial rather than an invented positive score. Existing `candidate_net` and
versioned proposal envelopes supply parts of this contract; doc 130 explicitly
limits the current heuristic selector. This equation is a target comparison,
not a newly implemented calibrated estimator or proof of causality.

Include keep/generalist, further training, investigation, delegation,
cooperation, capacity change, division, consolidation and retirement where
applicable. Select affordable informative tests, then independently measure
outcomes. Mandatory authority/safety constraints do not need an economic win.
No-growth and no-communication remain legitimate results.

For compatibility, the existing `developmental_pressure` field is currently a
legacy churn metric. Future instrumentation should expose its basis and separate
need evidence, candidate opportunities, admission/refusal and verified outcomes.
Do not relabel churn as calibrated developmental demand or replace it with an
unqualified scalar while preserving the same misleading interpretation.

## Ordered next work

1. Complete full regression and record its exact scope; retain the run as
   evidence. Activation of the new routing patch needs a later controlled
   restart and observation, without resetting state.
2. Measure campaign arrivals, eligible owner opportunities, funding denials and
   pending-trial age before changing fairness or resource allocation. Audit the
   widening path against matched alternatives; preserve unsuccessful outcomes.
3. Complete O1 through existing Activities/ResearchService/KnowledgeBase owners:
   the opt-in bridge exists, but the current profile is off and the agenda uses
   a declared heuristic with unknown expected gain. Complete independent
   objective/reconsideration and matched random/no-research controls before
   claiming autonomous purpose improvement.
4. Continue O2 neural acquisition, O3 comparative organization and O4 cumulative
   qualification from docs 149-151. Defer DRCF work until these prerequisites.

## Engineering verification

Focused routing checks: 21 developmental-memory and seven temporal-integrity
tests pass. The temporal checks required approved access to temporary SQLite
files after sandbox file denials. Ruff passes on both changed Python files;
`git diff --check` passes.

`py -m unittest discover -s tests -q` ran 1,110 test entries in 696.808 seconds
(exit 1): 1,104 passed, one skipped and five test modules failed to import
because the system Python lacks the declared `rfc8785` test dependency.
The five modules were then checked with the existing project environment:
`.venv/Scripts/python.exe -m unittest discover -s tests -p 'test_semantic_contract*.py' -q`
ran all 81 semantic-contract tests in 8.858 seconds (exit 0).

Combined coverage is **1,185 passing tests and one skipped**, across two runs
and interpreters. This is not a claim that the original single command passed.
The broad log is `results/post-reboot-full-suite.log`; socket/file cleanup
ResourceWarnings remain recorded and were not repaired in this scope. No
matched-performance or O1-O4 scientific qualification was performed.
