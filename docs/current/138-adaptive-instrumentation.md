# 138 Adaptive instrumentation (S5)

Status: opt-in implementation with bounded engineering evidence and a
preregistered matched-cost fixture result. No live Observatory wiring.
[ADR 0016](../adr/0016-versioned-observation-instruments.md) assigns ownership;
[136](136-authorized-purpose-and-evidence.md) supplies purpose/evidence contracts.

## Implemented contract

`capabilities/instruments.py:Instruments` uses existing Runtime, Store,
governed-job and Continuation owners. Trusted setup supplies immutable
configuration definitions, explicit resource vectors and a cycle provider.
The adapter configures local observation definitions; it does not change an
external host. Its trusted callbacks are not loaded from messages or receipts.

Configuration commits compare activation epochs. Observations capture
definition version, activation epoch and cycle at admission, and callbacks
receive those copies. Delayed receipts retain their starting configuration.
Caller data cannot replace envelope tags. Event/collection timestamps remain
explicit or unknown; a logical cycle is never relabeled as UTC.

Maintenance is charged once per cycle and activation, before observation.
Each observation has its own paid job. Cycle rollback refuses through a durable
watermark. Completed retries return historical results; failed or unknown
attempts cannot reexecute. Restart reuses its existing budget identity.
A target has one owner per Store: changing principal or budget cannot create
a parallel configuration state. A red-before counterexample exposed the original
budget-scoped identity; target identity now pins principal and budget in its
immutable definition. Another red-before test mutated caller arguments after
admission; callbacks now use the admitted input snapshot, not a later copy of
the caller object. Owner restoration verifies the captured Store rather than rewinding an advanced
configuration or minting fresh funds. Purpose guards run before admission and
commit. This remains a trusted local API, not a hostile Python sandbox.

## Standalone evidence

Eighteen source/fixture tests pass. They cover denied/unfunded admission,
failed-attempt expenditure, delayed receipts, replay conflicts, a concurrent
configuration race, purpose revision/refusal, backward cycles and continuation.
Two subprocess drills call `os._exit(91)` during observation and after commit:
recovery preserves expenditure and receipts, settles unknown attempts and never
reinvokes callbacks. No graceful cleanup substitutes for process death.

Independent analytical checks compare one/three observations against the
closed-form majority accuracy. One hundred generated context sequences each
exercise three plans with independent operation-cost tallies. Development tests
use seeds 0-99; the experiment uses a separate engineering namespace.

## Frozen experimental design

The initial draft's equal-allowance comparison was insufficient. A fixed
configuration can reinvest switching savings in additional observations. Before
any pilot/evaluation run, that draft was replaced by the executable protocol
in [instrumentation_preregistration.json](../../experiments/instrumentation_preregistration.json).
Its exact pre-run hash is retained with the experiment result.

Each world has 40 independent binary decisions. Both planners see the entire
context sequence and the same known likelihood definitions; neither sees hidden
states/noise. Two logging configurations have complementary 0.9/0.55 accuracy.
An initial/final configuration requirement closes switching paths. Selection
costs one declared unit per exact finite EVSI evaluation (single/triple per
configuration); MAP decisions, switching, every query and maintenance are also
separately charged by existing governed operations.

Every arm spends exactly **442 declared units**, with balanced ledgers and no
filler charges. Savings buy pairs of additional independent observations;
all selected pairs have strictly positive expected decision benefit. The fixed
control can typically afford three observations per decision. This is stronger
than comparing both arms with a one-query control. Pilot worlds select the best
fixed configuration; evaluation cannot change it.

Pilot seeds 517000-517019, evaluation 518000-518099. The primary endpoint is
world-level paired correct-decision fraction, choosing minus pilot-selected
fixed. A 10,000-resample percentile paired-world bootstrap uses seed 519000.
The engineering benefit rule requires a strictly positive lower 95% endpoint,
no dropped worlds and exact expenditure. Null seeds 518100-518119 use identical
0.75 likelihoods to expose selection overhead; their result is reported even
if negative. These are engineering fixture seeds, not scientific qualification.

## Experimental results and inspected behavior

The 20-world pilot selected `audit-a`. In 100 evaluation worlds, choosing
scored **0.91800** versus **0.77375** for the fixed control: a paired mean gain
of **0.14425** (95% world-bootstrap interval **[0.12900, 0.15950]**). Each arm
spent exactly **44,200** units. Choosing used **5,946** observations while the
fixed control used **12,000**. The primary engineering benefit rule passes.

In 20 null worlds with equal configuration likelihoods, choosing scored
**0.77375** versus **0.83125**: difference **-0.05750**, interval
**[-0.08000, -0.03375]**. Each arm spent **8,840** units. Choosing used 1,600
observations versus 2,400. Extra selection work consumes resources that the
control can spend on useful observations. This is a consequential negative
result: adaptive configuration is not universally preferable.

The first evaluation world's 40 paired traces were inspected. The planner
selected the appropriate higher-accuracy channel on each context, and the fixed
control reinvested its savings in three-query majority decisions. The choosing
arm also made errors that the fixed control corrected through extra samples.
Signal-level MAP decisions, trace scores, all world expenditures and balanced
ledgers were independently recomputed from the report.

Original artifact: `results/main-consolidation/instrumentation-experiment.json`.
After the separately reproduced single-owner repair, the complete engineering
experiment was replayed without tuning, using the same protocol and seeds.
`instrumentation-owner-replay.json` has identical pilot/evaluation/null results,
all decision traces and costs. This is a deterministic regression, not new
scientific evidence. Protocol SHA-256:
`738f30ffd39cd8e04e9048685bbc0ae71e039b8c68b1dca75f7d3d39eb4638d4`.
The replay pins the corrected owner source. Default 120-cycle parity remains
`d563c22e8301725a`; final integration passed **952 tests in 283.162s**, exit status 0. Existing
socket ResourceWarnings remain. The final admitted-input snapshot repair also
received a complete deterministic replay: `instrumentation-qualified-replay.json`
is identical in all pilot/evaluation/null results, traces and costs. Exact
source hashes, protocol identity and checks are recorded in
`results/main-consolidation/instrumentation-qualified-integration.json`.
No captured source changed during that final run.

## Limits and next gate

This is a known-model, finite synthetic choice problem. It cannot demonstrate
model learning, autonomous research, real-log usefulness or causal discovery.
Declared work prices are not hardware FLOP measurements. Instrumentation stays
off by default even if the fixture passes. S6 must connect encounters, evidence,
model sets, admission and retained competence rather than treating this result
as an integrated discovery demonstration.

```powershell
.venv\Scripts\python.exe -m unittest tests.test_instruments tests.test_instrumentation_fixture -q
.venv\Scripts\python.exe -m demo.instrumentation_fixture --out results\main-consolidation\instrumentation-experiment.json
```
