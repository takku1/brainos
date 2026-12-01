# Evidence: Development-1, the General Developmental Loop (doc 86; drafted as 84, renumbered: 84 was taken by the critical-inheritance prereg)

Prereg: doc 83 (frozen, commit c2407ec, before seeds 860–867 ran).
Raw: `results/development1-fixture/report.json`. Reproduce:
`py -3 demo/development1_fixture.py`.

## Result

| Arm | Error (mean) | Mflops | Cells | AMI vs latent |
|---|---|---|---|---|
| MONO | 0.407 | 8.8 | 1.00 | 0.00 |
| RANDOM-OP | 0.369 | 34.1 | 1.25 | 0.02 |
| FISSION | 0.303 | 49.6 | 3.25 | 0.33 |
| LOOP | 0.303 | 50.1 | 3.25 | 0.33 |
| LATENT (oracle) | 0.231 | 8.8 | 5.00 | 1.00 |

## Verdicts

- **P1 positive control: SUPPORTED** (LATENT < MONO, 8/8).
- **P2 the loop organizes usefully: SUPPORTED** (LOOP < MONO, 8/8;
  −26% error).
- **P3 pressure matters: SUPPORTED at threshold** (LOOP < RANDOM-OP,
  6/8). Random proposals through the same trial gate were kept only
  twice in 96 windows; the gate is not enough on its own, the
  measured pressure is what finds changes worth trying.
- **P4 discovery: SUPPORTED at threshold** (LOOP AMI-latent >
  RANDOM-OP, 6/8; mean 0.33 vs 0.02).

## Exploratory findings (important)

- **The full catalogue added nothing beyond fission here.** LOOP and
  FISSION kept identical operations on all 8 seeds (only split and
  bud), so the redundancy, low-value, saturation and divergence
  pressures never produced a kept change in this world. Cyber-1a,
  starting from one cell, only rewards division; consolidation
  pressures need a world (or a starting organization) with
  redundant or useless cells to be tested. Not evidence that they
  fail.
- **Division stalls on a quarter of seeds.** On 862 and 867 the
  loop never divided (one cell, error 0.36), the same pattern as
  engineering seed 790 (doc 80): interference is measured but no
  split beats the trained continuation by 5% on its keys within 4
  cycles. This is the main limitation to address.
- **Gap to the oracle remains**: 0.303 vs 0.231. Doc 75's
  special-purpose fixture reached 0.219 under its own protocol
  (different data streams and schedule; not directly comparable).
- **Compute**: LOOP spends 5.7× MONO (measurement + trials). No
  per-flop claim is made.

## Next

1. Diagnose the stalled seeds: log each rejected split's
   before/after; test whether a longer trial or a partition chosen
   from more than the weakest pair changes the outcome (new prereg,
   fresh seeds).
2. A world that exercises consolidation: start from an
   over-provisioned organization (e.g. ten cells, one per
   technique, plus duplicates) and test whether redundancy and
   low-value pressures shrink it without losing accuracy.
3. Calibrate operation benefit from realized trial outcomes so the
   loop stops retrying splits that keep failing.

## Addendum (doc 89)

P2 here compared arms with unequal training (loop arms keep the
trained continuation of rejected trials). Repeated compute-matched in
doc 89: the conclusion holds (8/8), with a smaller effect (0.229 vs
0.355 instead of vs 0.393).
