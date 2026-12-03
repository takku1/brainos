# 130 Opt-in developmental valuation and dormancy

Status: engineering protocol declared 2026-12-03 before experiment execution.
Doc 128 item 2.1. No default change or scientific qualification is authorized.

## Protocol and scope

Compare fixed pressure ordering with comparative heuristic/trial-history
ranking at a common cap of one trial per window. Divergence/quarantine is
always prior to economic alternatives. Compare retire-only with opt-in
dormancy on an intermittent recurring-demand workload and a nonrecurring
control. Ten engineering seeds 18101-18110 are fixed here before the run.
These are engineered workload probes, not new held-out research seeds.

Primary measured endpoints: externally evaluated loss and declared total
cost proxy (cell maintenance + dormant holding + tested-operation/evaluation
charges), paired by seed. Report mean differences and paired 95% normal
intervals as descriptive engineering summaries, including negative results.
Demand history is observable; no future schedule enters selection. Positive
dormancy requires at least two observed arrivals and an explicit reuse-value,
horizon and holding-cost model. Unknown recurrence does not become zero risk
or an invented high-confidence estimate.

The value selector estimates relative pressure benefit per compute proxy;
past trial-relative effects and measured trial compute replace its initial
heuristics when available. It is not a calibrated lifetime utility estimator
or full CCED implementation. Candidate generation is bounded by current
pressures and catalogue operations. Same probe data and same trial cap are
used for both selection policies; physical CPU time is not the cost model.

The Organization archive is used for dormant competence and wake. Forest's
per-window mirror does not persist that archive or observed-demand history;
this experiment is not live dormancy integration. No new controller or
changes to Organization/ForestDevelopment are introduced.

Acceptance: defaults remain identical, dangling owners never result from
dormancy, recurrence can wake qualified competence, adverse wake is rejected,
and selection runs within its declared trial cap. A positive workload result
alone cannot enable the option by default. Results and exact cost limitations
will be appended after execution.

## Recorded pilot and protocol correction (before second run)

The first ten-seed run is retained in
`results/dc128/development-valuation.json`. In the lifecycle fixture, exact
zero loss made the legacy retirement inequality `after < before * 1.02`
reject an unchanged zero-loss operation. Consequently its baseline retained
both cells and was not a retire-only lifecycle comparison. This is a fixture
limitation, not evidence that dormancy improves recurrent competence.

The corrected run uses a fixed .01 background residual in the lifecycle
loss function, identically in both arms; this permits the unchanged legacy
non-growth criterion to accept a cost-saving retirement. No selector code or
seed changes are made in response to the result. The corrected artifact is
`development-valuation-v2.json`; both artifacts remain available. The initial
selection and null comparisons are unchanged. The lifecycle workload freezes
new pressure generation after the first window to isolate retention/wake;
that restriction is shared by both arms and is not autonomous discovery.

## Implementation and results

`DevelopmentLoop(select="value", max_trials=1)` ranks feasible pressure
candidates across the current window and orders operations within a pressure
using available trial history. Relative trial improvement is divided by
recorded FLOPs normalized to the running mean trial cost (both floored at
one). Unknown effects/costs use explicitly labeled pressure heuristics and
catalogue tie order. Those heuristic and empirical scores are screening
estimates, not a common calibrated economic utility. No extra training or
probe batches are used to rank candidates. Mandatory divergence remains first.
`select="fixed", dormancy=False, max_trials=None` retains the existing default.

`note_demand(keys, window)` supplies actual arrivals. It keeps at most 32
arrival windows per key, requires monotone timestamps, and never treats
assigned responsibility as demand. For an inactive cell whose keys have each
arrived at least twice, the optional reuse proxy is

\[R=v\min(1,H/\widehat T)-hH.\]

Here the observed mean interarrival interval is \(\widehat T\), and reuse
value \(v\), holding cost \(h\), horizon \(H\) are explicit caller
assumptions. Unknown recurrence is `None`; only positive \(R\) permits a
dormancy trial. This simple proxy is not a learned calibrated recurrence
forecast and does not model nonstationarity or automatic expiry. Dormancy
archives competence then transfers every responsibility to a live heir inside
the existing Organization trial. Observed returning demand triggers a wake
trial; equal or lower finite loss qualifies it, otherwise routing/archive are
rolled back. Wake consumes the same trial allowance. Histories are currently
in-memory; restart/Forest-mirror persistence is not implemented.

Ten paired engineering seeds, corrected artifact:

| Comparison (candidate minus control) | Mean loss delta | Declared cost-proxy delta |
| --- | ---: | ---: |
| Value ranking minus fixed order | -33.360346 | -21,160 |
| Value ranking minus fixed order, null | 0 | 0 |
| Dormancy minus retirement, returning demand | -0.400000 | +6.325224 |
| Dormancy minus retirement, no returning demand | 0 | +0.500000 |

The selection workload deliberately contains an expensive redundant-pair
consolidation and a clearly inferior low-value cell. Its one-trial cap exposes
ordering differences; the absolute loss improvement reflects the deliberately
large biased output. This is not representative cybersecurity data. The
control and candidate use the same generated observations and maximum trial
count, but operation costs differ and full physical compute is not matched.

Dormancy preserves recurring competence at additional cost. Nonrecurrence
produces no competence benefit and pays holding cost: a negative result for
unconditional retention. Whether recurring benefit offsets its additional
cost depends on an externally justified conversion of loss to utility. The
experiment does not establish a net lifetime economic advantage. The JSON
contains paired descriptive normal intervals; deterministic lifecycle loss
contrasts have zero across-seed variance, which is a property of this fixture,
not high-confidence population evidence.

The proxy includes recorded Organization FLOPs, generated sample counts,
evaluation calls, active-cell maintenance and dormant holding units. These
units are added by declaration, not calibrated to equal economic cost.
Python overhead, measurement-net FLOPs not forwarded to Organization,
archive bytes (including retired snapshots), history storage, future
retraining, and interruption/restart costs are omitted. No live policy is
enabled by this result; full CCED, global lifecycle atomicity and persistent
live dormancy remain open.

Focused checks: 8 new tests cover invalid configuration, same trial cap,
comparative pressure/operation ordering, default state/entry parity, observed
recurrence, valid heirs, rejected wake and mandatory safety ordering. Final focused run passed 26/26: new valuation (8), existing development-loop
(8), and Organization (10). The stateful-development check (1) also passed
before the final opt-in operation-order refinement. All 80 corrected result
rows reproduced exactly on final source without rewriting either retained
artifact. Integrated full-suite/parity qualification remains the lead's gate.
