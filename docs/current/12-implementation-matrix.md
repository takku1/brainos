# Implementation Matrix (living)

## Authorization record

- 1B-R and earlier: experimental permission gates implementation.
- 1B-C (`11-prereg-1bc.md`): frozen. Its thresholds and stop rule
  are unchanged by anything below.
- Structural plasticity proposal (`10-...`): its "begins only after
  1B-C" gate applied to the **research track only**. Engineering
  tracks proceed in parallel under this matrix. This amendment
  resolves the conflict without touching frozen protocols.
- Standing rule: implemented ≠ certified. Uncertified mechanisms
  live behind experimental configuration and never contaminate
  frozen comparisons. QUAL 903/904 stays sealed.

## Complementarity, three kinds

- Routing (measured): `complementarity_index` in `complement.py` —
  captured oracle-routing advantage. Frozen in 1B-C.
- Compositional (to register): value from combining information
  (the product control). Separate future experiment; 1B-C
  thresholds unchanged.
- Developmental (to register): value from one cell improving
  another. Separate future experiment.

## Tracks

Engineering makes the organism exist; research discovers what helps;
observatory shows what it does; governance keeps it bounded.

## Milestones (dependency-reviewed order)

| ID | Deliverable | Depends on | Status |
| -- | ----------- | ---------- | ------ |
| E0 | Unified cell/edge/resource/lifecycle state + contracts | — | gateway helpers in gating.py/topology.py with re-exports; Runtime.open_forest integrated path; parent-pool carve + audit (shared finite pool); unified spending() op interface for all developmental mutations |
| E1 | Transactional birth, dormancy, wake, retirement | E0 | dormancy/wake/retire integrated + tested; birth specified |
| E2 | Dynamic discovery, formation, redirect, prune, reactivate | E1 | integrated + tested (dynamic edge_mode: capped proposals, streak retirement, reactivation; FIXED_GRAPH retained as baseline) |
| E3 | General learned composition / representation exchange | E2, 1B-C | implemented + experimentally tested: bilinear interfaces unit-verified but no deployable advantage under full views, all four gates FAIL (doc 17); masked-view exchange is the open follow-up |
| E4 | Peer teaching, knowledge transfer | E3 | implemented + tested: transfer under asymmetric histories (14/20 taught, mean idx ~0.22), correctly absent under symmetric (doc 19); who-teaches-whom policies still open |
| E5 | Internal rewiring, growth/contraction (value-gated) | E0 | growth-on-value implemented behind flag + tested; rewiring specified |
| E6 | Learned functional geometry + neighborhoods | E2 | proposal only |
| E7 | Integrated async runtime, adaptive scheduling | E1 | partial |
| E8 | Long-running autonomous ecology | E7 | specified |
| E9 | Embodied/robotics integration | E8 | specified |

E5 needs no topology; E6 needs E2's discovery machinery; E3 needs
1B-C's compositional controls, not its success.

## Status key

specified · implemented · integrated · supported · contradicted ·
qualified. A row moves right only on evidence; implementation alone
never implies support.

## Evolutionary extensions (DeepMind synthesis, doc 14)

| ID | Deliverable | Depends on | Status |
| -- | ----------- | ---------- | ------ |
| X1 | Evaluation cascades (stage-0 dedupe + funnel accounting) | E2 | integrated + tested |
| X2 | Lineage archives (journal query accessor, growth parentage) | E0 | integrated + tested |
| X3 | Contextual inheritance without homogenization | E4 | specified, guardrail defined |
| X4 | Adaptive curriculum from competence gaps | E8 | specified |
| X5 | Policy search (restricted representation, offline only) | meta | specified, excluded from runtime |
| X7 | Compositional consult (bilinear J, unit-verified) | E3 | implemented + experimentally tested: no deployable advantage under full-view controls (doc 17); masked-view exchange is the open follow-up |
| X6 | Developmental lifecycle (incubating→candidate→established→dormant→archived) | E1/E2 | specified; measurement substrate journaled (verdict+age+spend per candidate, doc 15); states not yet implemented |

See `14-evolutionary-development-synthesis.md` for the
source-grounded mapping. Unrestricted code self-modification is
excluded from the runtime by decision, not deferred by schedule.

## Goal track (docs 35–37, added 2026-12-01)

| ID | Deliverable | Depends on | Status |
| -- | ----------- | ---------- | ------ |
| G0 | Goal-0 v1 frozen protocol, as amended v1.1+v1.2 (80 paired episodes, G0/G1/G2/D1/random arms, calibration artifact, seals 9021/9022) | docs 35, 36 | **implemented + run** (docs 37+46+47, evidence 48): formation NOT passed (beats random, not G1); developmental success NOT passed |
| G1 | Masked-view representation exchange (E3 follow-up) | E3 | specified; consult-view harness semantics open |
| G2 | `V(m\|s,g)` intent-value selector vs local triggers | G0 outcome | design target only (docs 22, 34, 45) |

Relational learning (doc 38, formerly the duplicate doc 30) and
the ranked follow-up list live in `45-research-frontier.md`.

## Research findings (1B-C, 4 replicates, MEASURE only)

- Routing complementarity: contradicted as a general property of
  this population (all five control envs FAIL the four-gate rule;
  base-regime index ≈ 0). Survives only as a bounded phenomenon
  (overlap: −0.0085 MSE at 4.66× cost).
- Compositional complementarity: apparatus specified
  (`compositional_index`), product control predicts routing ≈ 0
  with joint ≈ 1. E3 has since run: full-view composition shows no
  deployable advantage, all four gates FAIL (doc 17); masked-view
  exchange is the open follow-up.
- Developmental complementarity: apparatus specified
  (`developmental_index`) at 1B-C time. E4 has since run: transfer
  under asymmetric histories (14/20 taught), correctly absent under
  symmetric training (doc 19).
- Differentiation: imposed views create directional diversity
  (B3 corr 0.68–0.79); equalized exposure erases it (B4 corr
  ≈ 0.9). Nothing discovered under symmetric conditions.
- Churn (doc 15): dynamic discovery retains 25–30/30 pairs on
  overlap but retires nearly all on product; dormant verdicts are
  ~80% below-margin, ~20% no-beat-baseline. The gate is not
  uniformly harsh — verdict counts alone cannot separate immaturity
  from a low ceiling; the compositional test (E3) is the decider.
