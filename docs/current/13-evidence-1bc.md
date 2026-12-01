# Slice 1B-C Evidence: Conditions for Complementarity (developmental)

Executes `11-prereg-1bc.md`. QUAL 903/904 NOT executed. MEASURE pools
only (501/502). Four init replicates (21/77/133/7). N=6, 12 cycles.

## Track A — control environments (F0 vs F-E, identical histories)

| env | F0 deploy | F-E deploy | Δ (paired mean) | compidx (F-E) | corr | act | cost ratio |
| --- | --------- | ---------- | --------------- | ------------- | ---- | --- | ---------- |
| redundant | 0.048–0.058 | 0.046–0.054 | -0.0019 | ≤0 | 0.89–0.93 | 9–12 | 4.49 |
| product | 0.113–0.126 | 0.113–0.127 | -0.0001 | ≤0 | 0.83–0.92 | 0–3 | 3.38 |
| overlap | 0.085–0.093 | 0.073–0.085 | -0.0085 | 0 | 0.74–0.88 | 11–12 | 4.66 |
| nonlinear | 0.442–0.484 | 0.442–0.484 | -0.0000 | <0 | 0.94–0.97 | 0–1 | 3.43 |
| irrelevant | 0.977–1.001 | 0.977–1.001 | +0.0000 | <0 | 0.97–0.99 | 0 | 3.39 |

Solo means land on the analytic bounds (product ≈ 1/9 + noise,
irrelevant ≈ 1.0). The gate demotes correctly where nothing helps
(product 0–3 actives, nonlinear/irrelevant 0). Overlap retains 11–12
edges with positive removals (min 0.004) and a small deploy gain.

Four-gate verdict per environment: (1) compidx ≥ 0.10 on ≥2
replicates — FAIL everywhere (best: all-zero). (2) Deploy margin
≥ 0.01 — FAIL (best −0.0085). (3) Cost ratio ≤ 1.5 — FAIL
(3.38–4.66). (4) Retained edges positive — PASS where retained.
Overall: FAIL. No environment justifies learned communication.

## Track B — asymmetry on base Seasons (F0)

| cond | deploy | corr | reading |
| ---- | ------ | ---- | ------- |
| B1 identical | 0.198–0.210 | 0.91–0.97 | baseline, no complementarity |
| B2 histories | 0.197–0.226 | 0.90–0.96 | history noise changes nothing |
| B3 masked | 0.198–0.465 | 0.68–0.79 | imposed views create directional diversity |
| B4 rotated | 0.198–0.246 | 0.89–0.92 | equalized exposure erases B3 → imposed, not discovered |
| B5 temporal | 0.189–0.207 | 0.88–0.95 | order noise changes nothing |
| B6 capacity | 0.193–0.211 | 0.88–0.91 | size spread changes nothing |

Nothing was discovered. Every directional-diversity signal (B3)
traces to imposed information differences and washes out under
equalization (B4). Stochastic histories, temporal patterns, and
capacity spreads produce no complementarity on shared full views.

## What this means

The product control behaved exactly as specified: routing reads ~0
while the combined information solves the task. That validates the
apparatus and the three-way distinction — and it condemns routing as
the composition mechanism for complementary information. Overlap is
the only environment where consultation earns anything, and it earns
little (0.0085 MSE at 4.66× cost).

The population learns redundantly under every symmetric condition
tried. Differentiation appears only when imposed, and disappears when
equalized. The next step is compositional machinery (E3) tested
against the product/overlap controls — registered separately, with
its own preregistration — not more routing variants.

## Stop point

Per the prereg stop rule: FAIL reported, QUAL stays sealed. Original
1B/1B-R reports preserved. No thresholds altered retrospectively.

## Protocol deviations (recorded, not corrected retrospectively)

- B2 logs per-net data seeds but the analysis does not test the
  required history-distance vs specialization relationship.
- B4 equalizes all groups to full inputs mid-run instead of rotating
  mask assignments between groups.
- B5 lacks an explicit common final training block across groups.
- Output omits contextual deployment and stale-edge deltas.
- Conditions execute different numbers of custom cycles (B2/B3/B5
  run 2–3 blocks per cycle vs 1 in B1/B6); matched learning
  opportunity is therefore approximate, not exact.
- The F-E oracle was recomputed mid-analysis to include active
  consult (matching 1B-R); F0 arms are unaffected.

Verdict: completed developmental evidence with deviations, not
exact preregistration compliance. Negative findings stand; effect
sizes carry the above caveats.
