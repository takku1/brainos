# Results Catalog — every artifact in `results/`

Rule: a results file without a citing doc is an orphan. A doc
without its results file is a claim. Both halves are listed here.

## Forest track

| Artifact | Citing doc | What it holds | Verdict it supports |
| --- | --- | --- | --- |
| `results/forest-1a/report.json` | [05](05-evidence-1a.md) | Arms A/C/F0, TRAIN 11–13, QUAL 901/902 | H1–H5 supported; A forgets 1.39× |
| `results/forest-1b/report.json` | [07](07-evidence-1b.md) | Arms C/F0/C-E/F-E/F-R/F-P, MEASURE 501/502 | Consultation ≈ 0; F-P (capacity) wins |
| `results/forest-1br/report.json` | [09](09-evidence-1br.md) | Same arms, repaired harness, inits 21/77 | Edge advantage still unsystematic; deploy 0.20–0.24 band |
| `results/forest-1bc/report.json` | [13](13-evidence-1bc.md) | Controls + asymmetry + paired, 4 reps | Four-gate FAIL in all 5 control envs |
| `results/forest-1bc/controls-F0.json` | [13](13-evidence-1bc.md) | Per-env F0 detail | Solo means hit analytic bounds |
| `results/forest-1bc/controls-FE.json` | [13](13-evidence-1bc.md) | Per-env F-E detail | Gate demotes where nothing helps |
| `results/forest-1bc/asymmetry.json` | [13](13-evidence-1bc.md) | B1–B6 conditions | B3 imposed diversity; B4 erases it |
| `results/forest-1e3/report.json` | [17](17-evidence-e3.md) | product/overlap × F0/F-E/F-C/F-P | Composition: all 4 gates FAIL |
| `results/forest-1f/report.json` | [19](19-evidence-e4.md) | T1/T2 teaching trials per rep | T1 14/20 taught (~0.22); T2 all control |
| `results/forest-dynamic/churn.json` | [15](15-dynamic-churn-note.md) | Overlap churn, reps 21/77/133/7 | 25–30/30 pairs stay active |
| `results/forest-dynamic/churn-product.json` | [15](15-dynamic-churn-note.md) | Product churn | ~80% below-margin retirements |

## Intent track

| Artifact | Citing doc | What it holds | Verdict it supports |
| --- | --- | --- | --- |
| `results/intent01/frontier.jsonl` | [22](22-prereg-intent01.md), STATUS | 12 rows: ceilings 0.1M–8M × seeds 7/11, arms C/D/E | C wins everywhere at ~88k; E needs 4M+ |
| `results/intent01/ablation.jsonl` | [22](22-prereg-intent01.md), STATUS | 8M ablation: D, E-edges, E-growth, E-teach, E-full | Gap carried by growth; edges ≤0; teach = D |
| `results/intent01/diagnose.json` | STATUS, doc 22 | Naive lag-1 MSE per regime; D/E-full probes, abstains=0 | Lag-1 fails at shifts; abstention never fires |
| `results/intent01/frontier/c*/…/*.db` | — (run stores) | Per-run governed stores (C/D/E-full) | Audit/replay only; do not tune from these |
| `results/intent01/ablation/c8000000_s*/…/*.db` | — (run stores) | Ablation stores per seed | Audit/replay only |
| `results/intent01/diagnose/*.db` | — (run stores) | Diagnose stores (D, E-full) | Audit/replay only |

Reading `frontier.jsonl`: each row has `train`, `heldout`
(availability, p95 latency, spend split, blocked ticks),
`attribution`, `growth_ops`, `linked_ops`. Blocked ticks count as
unserved (doc 22 rule). At the 100k ceiling, short runs make
availability noisy (e.g. E-full train availability 1.0 over only
3 unblocked ticks) — compare rows at matched ceilings, and prefer
held-out over train.

## Goal-0 track

| Artifact | Citing doc | What it holds | Verdict it supports |
| --- | --- | --- | --- |
| `results/goal0/report.json` (gitignored, generated) | [48](48-evidence-goal0.md) | 80 paired eps/arm, seeds 31–110; summary + paired diffs | G2 > random, G2 ≈ G1; formation NOT passed |
| `results/goal0/calibration.json` (generated) | [46](46-goal-zero-amendment-v1.1.md) Table B | Per-cause likelihoods from C0 seed family 21 | Runner refuses test run if hash mismatches manifest |

Regenerate both: `py -3 -m brainos.exp_goal0`. Test seeds
31–110 are spent for G2 design; held-out 9021/9022 untouched.

## Application & developmental fixtures (gitignored, regenerable)

| File | Doc | Contents | Headline |
| --- | --- | --- | --- |
| `results/cyber-economics/` | [51](51-cyber-economics-investigation.md) | Economics probe on the cyber demo | Populations ~3.9× FLOPs for worse outcomes |
| `results/differentiation-fixture/report.json` | [65](65-differentiation-fixture-results.md) | Pop-4 arms A–D, seeds 500–503 | Bounded negative on cyber campaigns |
| `results/separability-fixture/report.json` | [66](66-separability-fixture-results.md) | 4 families × 2 resources × arms A/S/B/D/E | Specialization can pay; "only separable+scarce" refuted |
| `results/autonomous-fixture/` | [58](58-operational-intent-autonomous-niches.md) | Autonomous niche selection arms | See doc 58 |
| `results/coordinated-fixture/report.json` | [60](60-coordinated-development-results.md) | Arms A–G + I/R/S, 8 seeds, intent traces | Coordination supported; herding 22/24 → 0 |
| `results/fission-fixture/report.json` | [67](67-endogenous-fission-results.md) | Endogenous fission trials | Fission only where it pays; 10/10 false alarms rejected |
| `results/cumulative-fixture/report.json` | [69](69-evidence-cumulative-development.md) | 3 envs × arms R/W/T/V/Rnd × 4 gens, seeds 720–727 | Ratchet on cost (W/R 0.20, 24/24); Rogers' paradox refuted; critical probe mispriced |
| `results/reliability-fixture/report.json` | [79](79-evidence-collective-hallucination.md) | 5 scenarios × arms S/M/W/WI, seeds 740–747 | Majority wrong on shared-error context (0.19); weighted 0.76; contamination tips 6/8 to chance |
| `results/critical-inheritance-fixture/report.json` | [85](85-evidence-critical-inheritance.md) | 3 envs × arms R/W/C/F/CF × 4 gens, seeds 760–767 | Frozen inheritance worse after shift 8/8; critical reset 8/8; capped frozen copies pass the check |

## Plato's Key engineering artifacts (gitignored)

| Artifact | Citing doc | Contents | Supported conclusion |
| --- | --- | --- | --- |
| `results/platos-key/engineering.json` | [105](105-platos-key-application.md), [106](106-platos-key-final-report.md) | Eight engineering seeds 800-807, controls and per-pair results | Rotation median 0.75, random 0.28, ridge 0.84; research gates open |
| `results/platos-key/refactor/reproduction-before-refactor.json` and `reproduction-after-refactor.json` | [106](106-platos-key-final-report.md) | Full fixture repeats around the SVD refactor | All original detailed results and summary exactly reproduced |
| `results/platos-key/refactor/comparison.json` | [105](105-platos-key-application.md), [106](106-platos-key-final-report.md) | Four alternating process pairs; output hashes and timings | Local small-fixture time reduced 12.8%, identical observed outputs |
| `results/platos-key/refactor/suite-*.log` | [106](106-platos-key-final-report.md) | Baseline and final suite logs; interrupted sandbox attempt retained | Unrestricted baseline 638 tests and final 639 tests passed |

## Demo live data (not evidence)

| Artifact | What it is | Handling |
| --- | --- | --- |
| `demo/.observatory/live.db` (~544 MB) | Live observatory store; checkpoint at cycle 5571, 7 nets, learned edges, `measure_flops` ≈ 920M | Operator data. Never commit growth; reclaim only via the explicit operator op (STATUS, 2026-12-01) |
| `demo/.observatory/checkpoints/latest.json` | Latest forest checkpoint (regime probes, gains, rho) | Regenerated by the server; untracked since 2026-12-01 (gitignored) |
| `demo/.observatory-backup-20261130-221720/` | Pre-reclaim backup | Removed 2026-12-01 (doc 61 data cleanup) |

Notable live-checkpoint fact: net `n2` probe MSE is 2.4–9.0 across
regimes while peers sit at 0.02–0.6 — a persistently failing cell
that the floor keeps alive. That is the canopy-floor trade-off made
visible, and a concrete input to the Goal-0 diagnosis vocabulary
(doc 37: `wrong-model`, `stale-capability`).

## Reuse rules

- QUAL/held-out seeds in these files are **spent for selection**:
  901/902, 903/904 (sealed, unused), 9001/9002, 9011/9012. Never
  tune against them. Fresh protocols mint fresh seals (doc 37
  mints 9021/9022 and asserts disjointness).
- MEASURE pools (501/502) may be re-analyzed; say so when you do.
- `.db` run stores are audit artifacts. Deleting them destroys
  replay ability; archiving them is fine, silently pruning is not.
- New runs write a new directory named after their slice
  (`forest-<slice>/`, `intent<nn>/`, `goal0/`) plus one catalog row
  here in the same change.
