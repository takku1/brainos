# Intent-0: goal-to-action loop (proposal)

## Question

Can BrainOS independently improve its ability to accomplish a declared
objective, using its own developmental mechanisms?

## Non-goals

- No LLM agent bolt-on. The operator supplies a typed objective and the
  permissible actions; BrainOS decides what to learn, what to test, how
  to allocate resources, and when an action is justified.
- No new async runtime. Intent-0 runs against the existing synchronous
  harness and the `Runtime.open_forest` governance path first; E7 stays
  a separate proof obligation.
- Deterministic simulated environment only (observation, prediction,
  bounded action). Example: managing a simulated service under changing
  demand, balancing performance, latency, and compute cost.

## GoalContract (sketch, to be typed in code)

- `goal_id`, `principal`: who declared the objective.
- `success_metrics`: named measurable outcomes with thresholds
  (e.g. p95 latency < X, cost per request < Y).
- `constraints`: actions never permitted, invariant bounds.
- `budget_id`: carved from the parent pool via `Budgets.carve`
  (units must match; ticks never fund flops). Exhaustion stops action.
- `permit`: `Authority` scope of kind `effect`, bound to
  (principal, operation, target) and the current epoch. Revocation or
  epoch cut stops action.
- `expiry`: wall-clock / tick bound; expired contracts accept no new
  proposals.
- `baselines`: pinned no-action and simple-controller policies, run
  under equal budgets for comparison.

## Loop

1. Operator declares a `GoalContract` with metrics, constraints,
   budget, expiry, and the action set.
2. Environment observations feed persistent cells.
3. Cells propose candidate actions with predictions and evidence.
4. Proposals compete against no-action and simple-controller baselines
   under matched total compute.
5. Approved, bounded actions execute through the existing authority
   mechanism (permit check + budget hold/charge/release).
6. Outcomes are observed, contribution estimates updated
   (`valuation.py` helpers), and only demonstrated improvements are
   retained. Restarts reload from checkpoint; journal prevents
   duplicate effects.

## Success gates (all five required)

1. Better task performance than the fixed baseline at matched total
   compute.
2. Improvements persist across unseen environment changes.
3. Cell or connection removal measurably degrades useful performance
   (the capability is actually in the ecology, not the harness).
4. Resource exhaustion and permit revocation stop actions correctly.
5. Restart from checkpoint preserves coherent state and avoids
   duplicate effects.

## Relation to science tracks

Masked-view representation exchange (E3 follow-up) runs in parallel
as a falsifiable track. A good Intent-0 demo does not erase the E3
full-view failure; both are recorded.
