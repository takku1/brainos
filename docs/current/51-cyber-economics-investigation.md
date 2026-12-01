# Cyber Economics Investigation (doc 51)

## Directive adopted (external review, this date)

Preserve the live run; fix instrumentation only; investigate
developmental economics before rebalancing anything; do not run
Goal-0 against the preserved instance. Superficial fixes are
explicitly rejected: no longer division cooldown, no fewer edges
by fiat, no manual task prioritisation, no assigned specialists.

## Phase 1 — Preserve (done)

Live run on :8077 preserved untouched at cycle 108:
checkpoint `preserved-live-8077` (in the running server's
checkpoints) + `demo/preserved/live-run-8077/` (snapshot.json,
telemetry.jsonl, telemetry-history.json, telemetry.csv).
No resource settings, thresholds, or policies were changed on it.

Task-denominator reconciliation: the apparent 46/65 vs 46/62
conflict was a sampling-time artefact (attempts summed at cycle
62; journal counted at cycle 65, +3 executions). Task telemetry
now reports denominators explicitly — executions_started,
completed_outcomes, successes, blocked_before_outcome, pending,
success_rate_completed — so bases are never mixed again. Formula:
V(a) = E[ΔU_security | a] − C(a) − R(a).

## Reverted (superficial, per review)

Division cooldown 3→6 + child-must-earn gate: reverted.
Task anti-streak penalty: reverted. Default edge mode back to
`dynamic` (learned default would have hidden discovery churn).
Kept only: same-regime MSE diagnostic (Phase 2 instrumentation),
lineage candidate edges (they still must pass framework gating).

## Phase 2 — Instrumentation corrected in telemetry/snapshot/tasks

- `mse_regressing` now compares only same-regime samples (needs
  ≥3); previously it fired 19× across regime rotations while MSE
  improved 0.34 → 0.05.
- `net_status_basis` now labels poll snapshots outright:
  statuses are provisional, only `idle_cycles` is factual there.
- Alternatives: actual charged (ledger, ≤ issued) reported
  separately from metered counters (`spend_truth`: charged,
  capacity, metered train work, metered measurement). Metered may
  exceed charged — reserve estimates — and now says so on the same
  line in TELEMETRY.
- Task reporting now enumerates executions vs outcomes vs blocked
  (blocked recorded before outcome), success rates completed-only.
- Relationships: existence / generation / delivery / consumption /
  recipient-benefit remain distinct — the dashboard's "12 active
  links, 0 deliveries" remains informative, not hidden.

## Phase 3 — Equal-funded economics (temp stores, 8 seeds, 40 cycles)

| Arm | Deploy MSE | Insider MSE | Charged | Metered | Nets |
|---|---|---|---|---|---|
| solo (1, no division) | 0.148 | 0.335 | 3.25M | 2.0M | 1 |
| expand (1 + width growth) | 0.149 | 0.327 | 4.0M | 3.7M | 1 |
| fixed (8 founders) | 0.170 | 0.593 | 8.0M | 5.3M | 8 |
| develop (1 → division) | 0.173 | 0.520 | 8.0M | 7.7M | 8 |

The solo learner wins outright under equal capacity — and it does
so while under-spending the cap. Expanding width doesn't beat it.
Both populations cost ~3.9× more FLOPs for worse outcomes and the
worst insider detection. This strongly suggests that under the
current schedule/funding, population growth does NOT earn its cost;
developmental overhead dominates before specialization benefits
can accrue. Equal-funded, not population-vs-nothing.

Developmental accounting (live run):
- Lifetime compute 64.7M: training 17.5%, relationships 45.0%,
  measurement 37.6% (82.5% coordination+evaluation).
- Routed improvement live: 0.146 → 0.098 (−32.9%).
- Division cadence: exactly cycles 3,6,9,12,15,18,21 (cooldown rate).
- Edge discovery: 56 directed pairs proposed; 43 retired, 12
  active, 1 dormant; 0 deliveries in sampled cycles.
- Tasks: 65 executions, 46 successes (70.8% of the 65 sampled
  executions; not of starts, which included 0 recorded blocked).

## Phase 4 — Mechanism proposal (NOT implemented)

All four deficiencies point at one shared mechanism: resource-
bounded, purpose-driven valuation, generalising `valuation.py`
(marginal_gain, lifecycle_costs, ThompsonSunlight) with the task
formula V(a) = E[ΔU_purpose|a] − C − R from the external review.

Division: creation is an investment, never a capacity reward —
a threshold-triggered candidate is evaluated on expected future
utility under the population retention rule (retain/reject/
suspend/revise), against trained/expanded/consulted alternatives
with explicit opportunity cost, before any threshold arithmetic.

Relationships: a message must earn its cost via recipient-benefit
measured (lift-after-delivery) per charged flop, not traffic.
Measurement needs a value-of-information estimate before spend.

Task: keep competence, value, urgency, uncertainty, risk distinct
and governed; task purposes come from demonstrated deficiencies
(e.g., insider threat), not from categorical priority — Goal-0
sequential diagnosis is the mechanism for investigating those
deficiencies, but stays scientifically disabled here pending the
doc-49 protocol decision. None of this is implemented in src/;
the demo is instrumentation, not a covert re-architecture.
