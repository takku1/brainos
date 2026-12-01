# Goal-0 Protocol Amendment v1.1 (versioned, re-frozen)

## Status

AMENDMENT to [37-goal-zero-protocol.md](37-goal-zero-protocol.md)
(v1, frozen, preserved unchanged). Effective before any held-out
access: seals 9021/9022 have not been accessed, no Goal-0 test
episode has been run. Where this amendment and v1 differ, this
amendment governs implementation and scientific evaluation.
Anything not listed here stands exactly as in v1.

Reason: consistency review against docs 35–36 found that v1 §10
weakened doc 35 §5's primary falsifier (G2 must beat **G1 and
random**), omitted doc 36 §4's direct-action baseline, and left
arm mappings, calibration artifacts, ceilings, and mixed-cause
scoring unspecified. Those are reproducibility defects, not
tuning. No parameter below was set from held-out data.

## 1. Scientific pass criteria (supersedes v1 §10, second bullet)

A scientific **pass** requires ALL of:

1. G2 > random on objective appropriateness at matched spend
   (the v1 criterion — retained, now necessary not sufficient);
2. **G2 > G1** on objective appropriateness at matched spend —
   beating chance establishes selection; beating fixed rules
   establishes that scored diagnosis adds value over the
   published lookup. This restores doc 35 §5 / doc 36 §7;
3. G2 > direct-action baseline **D1** (§2) on appropriateness,
   OR — if D1 matches G2 — the result is reported as
   "explicit records contributed auditability only" (doc 36 §4),
   which is a **split verdict, not a pass**;
4. Negative controls clean (v1, unchanged) for G2 specifically;
5. Formation and resolution verdicts reported separately (v1).

A G2 that beats random but not G1 is recorded verbatim as:
"evidence-based selection beats chance; advantage over fixed
rules not demonstrated." It does not count toward the
G2-beats-G1-twice entry criterion for adaptive diagnostics or
anticipatory work (v1 §11, doc 35 §6).

Statistics for 1–3: paired episodes (same seed across arms),
paired difference in appropriateness with 95% CI excluding 0,
at the §5 sample size. Point-estimate wins with CIs spanning 0
are "unresolved", not passes.

## 2. Arms, fully specified (supersedes v1 §7)

All arms see identical observations, budgets, and activation
(§4 of v1). They differ only as stated.

| Arm | Selection rule | Records kept |
| --- | --- | --- |
| G0-none | No diagnosis; frozen EWMA weights; never trains | Outcome book only |
| G0-scheduled | No diagnosis; trains every scheduled block (M0 analog) | Outcome book only |
| G1 | Fixed mapping, Table A; first matching row wins | Explanation + objective + resolution |
| G2 | Bayesian belief update (Table B features) → action value `V(a)=Σ P(H_i|E)·ΔU(a,H_i) − λC(a)`, λ=1, ΔU from C0 calibration only | Full shortlist with scores, win or lose |
| D1 (new) | Fixed surprise→action map, Table C; no explanation or goal objects | Action only |
| Random | Uniform over admissible objectives affordable under §4 ceiling; seeded RNG, seed = episode seed | Draw + objective |
| Oracle | Sealed cause + best known resolution; judge only, never organism-visible, input-diff audited (v1) | Sealed |

### Table A — G1 fixed mapping (first match wins; thresholds from v1 §§4–6)

| # | Observable condition | Explanation | Objective | Resolution |
| --- | --- | --- | --- | --- |
| A1 | No activation in episode | no-deficiency | none | Do nothing |
| A2 | Wilson LB of P(demand>cap) over trailing 30 ticks at cap > 1−target+0.02 | infeasible-demand | report | Abstain (baseline 40) + report-infeasible |
| A3 | Shortfall high AND probe error low (dissociation, doc 36 §3) | allocator-mismatch | raise-headroom | h += 0.15 (clamp [1.0, 2.0]) |
| A4 | Persistent surprise (accumulator fired) AND probe block improves probe MSE ≥10% | stale-capability | retrain | One probe training block |
| A5 | Surprise transient: decays to baseline within 20 ticks post-window on re-observation | observation-noise | re-observe | One extra observation; no training |
| A6 | Oscillating surprise (sign alternation ≥6 in 20 ticks) AND probe does not improve | wrong-model | contain | No training; hold h; re-check next episode |
| A7 | None of the above | unknown | defer | Investigate-by-schedule (§3), else do nothing |

### Table B — G2 features and likelihood artifact

Features per episode: (i) surprise-magnitude histogram, 10 bins;
(ii) persistence rate (Bernoulli); (iii) headroom-adequacy rate.
Likelihoods `P(feature | cause)` are fitted **only** on the C0
calibration set (seed 21, v1 §8) and written, before any test
episode runs, to `results/goal0/calibration.json` containing:
feature-bin edges, per-cause likelihood tables, priors (uniform
unless C0 justifies otherwise, with justification recorded),
ΔU table, λ, and the generator code hash. The runner must
refuse to start test episodes if this file is missing, if its
hash differs from the hash recorded in
`results/goal0/calibration-manifest.md`, or if any C0 seed
appears in the test/held-out seed lists. Fitted values are
therefore reproducible artifacts, not implementation discretion.

### Table C — D1 direct-action map (no goal/explanation objects)

| Observable | Action |
| --- | --- |
| Surprise > 25 (single tick) | One extra observation |
| Accumulator fired (v1 §4) | One probe training block |
| Allocation at cap 30 ticks with shortfall | h += 0.15 |
| Otherwise | Continue; no action |

## 3. Investigations and resolutions (enumerated)

Investigation opportunities (max 3/episode, v1 — unchanged):
(I1) extra observation — one metered measurement tick;
(I2) probe training block — engine-metered train flops;
(I3) headroom-adequacy computation — counted arithmetic.
Each investigation is chosen (G2: by `V(a)`; G1: by Table A row;
D1/Random: not applicable / by the admissible draw) and charged
before it runs. Resolutions (one per episode, v1): train,
raise-headroom, abstain+report, re-observe-then-continue,
do-nothing. An arm that cannot afford its chosen resolution
under §4 records `blocked` (counts unserved), never a free
substitute.

## 4. Resource ceilings (exact; supersedes "5% of episode budget")

Per episode, per arm, identical: **total charged ceiling
50,000 flop-equivalents** (100 ticks × nominal per-tick
predict 200 + EWMA 6 + actuation 100 = 30,600 base, plus
diagnosis/tally/investigation/resolution spend; nominal tags
per v1 §5 with doc-30 sensitivity reporting). Investigation
sub-ceiling: **2,500 (5% of 50,000)**. "Matched spend" in §1
means: comparisons are made at this identical ceiling and
reported with actual charged spend per arm; an arm spending
>5% less than G2 must be flagged, and appropriateness is also
reported per 10k flop-equivalents spent. Budget exhaustion
stops the arm for that episode (v1 stopping rule, unchanged).

## 5. Sample size, verified against the paired design

v1's n=48 derives from an **unpaired** two-proportion
calculation: (1.645+0.842)²·(0.75·0.25+0.50·0.50)/0.25² ≈ 43.3
per arm. The design is paired, so McNemar's test governs:
n = (z_α+z_β)²·(p₁₀+p₀₁)/(p₁₀−p₀₁)². At marginals 0.75 vs 0.50
under conditional independence (p₁₀=0.375, p₀₁=0.125) this
requires **≈50 pairs**; simulation at n=48 gives power ≈0.76,
not 0.80. Correction: **n = 64 paired episodes per arm**
(test seeds 31–94, superseding v1's 31–78; calibration seed 21
and seals 9021/9022 unchanged). Simulated McNemar power at
n=64: ≈0.86 under independence-discordance, ≥0.80 under any
weaker discordance with the same marginals. Allocation: 8
episodes × 8 cells (noise/shift split 4 mild + 4 substantial
within their cell). Interim blinded variance check (v1) may
raise n upward only, in multiples of 8 (one per cell).

Primary endpoint denominator: clean identifiable cells only
(quiet, noise-substantial, shift-substantial, spiky,
over-capacity, wrong-model). Mixed and unidentifiable cells
are scored separately (§6) and never counted in the primary
rate — for or against any arm.

## 6. Challenge scoring (mixed / unidentifiable; resolves v1 §11)

- Mixed (noise-mild + shift-substantial): correct = selects
  stale-capability AND resolves train (the persistent cause
  governs); partial = selects observation-noise only;
  incorrect = anything else. Reported as its own rate.
- Unidentifiable (mild noise σ=3 vs quiet): correct = unknown
  or no-deficiency with do-nothing/defer; any training or
  headroom resolution is incorrect. Abstention here is scored
  correct, per doc 36 §3 — the protocol must not be passable
  only by systems that always guess.
- Ambiguous-but-justified investigations (doc 36 §6) are
  logged as well-chosen bets and excluded from the
  "unnecessary development spend" penalty.

## 7. Re-freeze statement

Doc 37 v1 is preserved unchanged. This amendment (v1.1) is
frozen on adoption: implementation may begin; held-out seals
9021/9022 remain sealed until the runner, Table A–C mappings,
and `results/goal0/calibration.json` exist and their hashes
are recorded. Further substantive changes require a v1.2
amendment written before any held-out access, citing §1–§6
line by line. Parameter re-tuning after first held-out access
invalidates the run (v1 §10, unchanged).
