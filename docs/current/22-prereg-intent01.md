# Intent-0.1 preregistration (frozen): developmental attribution

## Status of Intent-0 (preserved, not altered)

Implementation, preregistration (doc 21), and results stand as the
frozen Intent-0 record. First evidence (seed 7): held-out
availabilities A .847 B .810 C .869 D .784 E .835 under equal 8M
caps. Nothing in Intent-0 is re-tuned, and its held-out seeds
(9001, 9002) are never reused for selection here.

## Question

Is E's developmental machinery intent-directed, or development
alongside intent? And does developmental organization buy anything
per flop over the monolith?

## Trigger audit (static, from code inspection — 0.1 quantifies it)

- Edge recruitment/promotion: every cycle in dynamic mode, gated by
  local held-probe verdicts (base/shuffle/stale). Trigger: schedule +
  local prediction error. Intent is not an input.
- Growth: fires on sustained positive local gain per flop
  (`gains.expected > 0`) plus a matched train-only control win.
  Trigger: local probe improvement per cost. Intent is not an input.
- Teaching: fires on the demo's fixed schedule (every regime visit
  after the first) toward the largest probe gap. Trigger: schedule +
  local probe gap. Intent is not an input.
- Training slot selection (`_pick`): rho-ranked local gain per cost.
  Intent is not an input.

Expectation: all four are development-alongside-intent. The
experiment measures how far each is from intent-directed, it does
not add new mechanisms.

## Work items (frozen)

1. Attribution: reconcile per-category spend (action/learn/measure/
   devel) from journaled `spent`/`measured`/`intent-spend` events
   against authoritative budget totals. Unknown labels go to an
   `unattributed` bucket that must be zero, never force-fit.
   Frozen label map: cell-train/edge-infer/edge-revalidate -> learn;
   cell-teach/cell-growth/edge-candidate -> devel; measured/* ->
   measure; intent-spend carries its own category.
2. Causal audit: count developmental ops by trigger class from (a)
   code paths above and (b) journaled gate verdicts and outcomes.
3. Frontiers: arms C, D, E at compute ceilings 0.1M, 0.5M, 1M, 2M,
   4M, 8M. Identical train seeds (7, 11). Record actual spend;
   exhaustion stops spend (blocked ticks), never forced waste.
   Held-out uses fresh sealed seeds 9011/9012 (train_block refuses
   them; the runner asserts disjointness from all prior seals).
4. Ablations at 8M (seeds 7, 11): D baseline; E-edges (dynamic only);
   E-growth (growth only); E-teach (teach only); E-full. Separates
   which machinery, if any, carries the D-vs-E gap.
5. Instrumentation per developmental op: trigger evidence, flop
   cost, local probe delta, verdict, and realized intent delta over
   the following regime block.
6. Diagnosis of B and D underperforming A: abstain rate, per-regime
   prediction error vs naive last-demand, allocator headroom
   adequacy, training volume. No environment redesign.

## Out of this round

New developmental mechanisms, adaptive measurement policies,
journal segmentation, restart-budget remediation, tuning against
any held-out result, environment redesign favoring cells.

## Decision rule

Report marginal value of developmental organization per flop and
per mechanism, with conditions and cost. Negative results
accepted. If nothing shows marginal value, the finding is
"development alongside intent, currently not worth its compute,"
and the V(m|s,g) selector becomes the P2 design target.
