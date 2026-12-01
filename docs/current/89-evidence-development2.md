# Evidence: Development-2 (doc 89)

Prereg: doc 87 (frozen, commit fc81d3d, before seeds 880–887 ran).
Raw: `results/development2-fixture/report.json`. Reproduce:
`py -3 demo/development2_fixture.py`.

## Result

| Arm | Error | Mflops | Cells | AMI vs latent |
|---|---|---|---|---|
| MONO | 0.393 | 8.8 | 1.00 | 0 |
| MONO-M (compute-matched to LOOP-SEQ) | 0.355 | 59.2 | 1.00 | 0 |
| LOOP1 (doc 83 rule) | **0.208** | 70.1 | 4.38 | 0.68 |
| LOOP-SEQ (sequential acceptance) | 0.229 | 59.1 | 6.00 | 0.46 |
| LATENT (oracle) | 0.229 | 8.8 | 5.00 | 1.00 |
| LATENT-M (oracle, matched) | **0.170** | 59.2 | 5.00 | 1.00 |
| H-MONO / H-MONO-M / H-LOOP-SEQ | 0.268 / 0.200 / 0.205 | 8.8 / 29.7 / 29.7 | 1 / 1 / 1 | – |
| OVER-STATIC / OVER-STATIC-M / OVER-LOOP | 0.219 / 0.162 / 0.178 | 8.8 / 54.2 / 54.1 | 10 / 10 / 7.25 | – |

## Verdicts

- **P1 control (matched): SUPPORTED** (8/8). At equal compute, the
  oracle organization halves the monolith's error (0.170 vs 0.355).
- **P2 stall fixed: SUPPORTED but uninformative** (8/8), because
  LOOP1 also divided on 8/8 fresh seeds; the doc 86 stall did not
  recur, so these seeds cannot show the sequential rule was needed.
- **P3 organization pays at equal compute: SUPPORTED** (LOOP-SEQ <
  MONO-M, 8/8; 0.229 vs 0.355). The doc 86 result survives the
  confound correction.
- **P4 no harm where division cannot help: SUPPORTED** (7/8). In the
  homogeneous world the loop never split (1 cell on 8/8).
- **P5 consolidation: NOT SUPPORTED** (2/8). From ten single-
  technique cells the loop retired 2–3 cells on every seed, but
  ended ≥ 5% worse than the compute-matched static ten cells on 6/8
  (0.178 vs 0.162).

## What this changes

- **Sequential acceptance is not adopted.** It made organization
  worse (error 0.229 vs 0.208; AMI 0.46 vs 0.68): it keeps weaker
  partitions early. It stays in core, off by default. The doc 86
  stall is real but rarer than 2/8 suggested and needs a different
  remedy (e.g. better partitions, not a lower bar).
- **The doc 86 confound is real and now measured.** Unmatched, the
  loop's advantage over the monolith looked like 0.229 vs 0.393;
  matched, it is 0.229 vs 0.355. Organization still pays, by less.
- **The loop is far from the oracle at equal compute**: 0.208 (LOOP1)
  vs 0.170 (LATENT-M). Finding the right partition, not deciding
  whether to divide, is now the main gap.
- **Retirement over-prunes.** The low-value check (≤ 2% worse on the
  retired cell's own keys) accepts removals whose cost shows up
  later as lost specialization. Next: judge retirement over a
  longer horizon or on matched continuation, as division is.

## Doc 86 addendum

Doc 86's P2 ("loop beats the monolith") compared arms with unequal
training: loop arms keep the trained continuation of every rejected
trial. Doc 89 repeats the comparison compute-matched and the
conclusion holds (8/8), with a smaller effect.
