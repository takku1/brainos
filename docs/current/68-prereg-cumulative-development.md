# Prereg: Cumulative Development (doc 68)

Frozen before the 720–727 run. Fixture `demo/cumulative_fixture.py`,
tests `tests/test_cumulative_fixture.py`, raw output
`results/cumulative-fixture/report.json`. Seed pool 720–727 (8 paired
seeds, never used before). QUAL seals untouched. Engineering seeds
1–2 were used only to calibrate LR (0.2) and budget (60 epochs) and
to remove even-function components that a blank zero-bias tanh net
cannot learn from init (symmetry artifact, not missing knowledge).

## Principle under test

> No cell should rediscover what the organism already understands,
> unless rediscovery itself provides valuable evidence.

Rediscovery is an avoidable expense when inherited knowledge is
still valid, and inheritance is a liability when it is not. The claim
worth testing is not "copying helps" but that a cell which *checks*
inherited knowledge against its own trial gets the benefit of the
first case without paying for the second.

## Literature this maps onto

| Concept | Source | What it predicts here |
| --- | --- | --- |
| Cultural ratchet | Tomasello 1999; Tennie, Call & Tomasello 2009 (Phil Trans B) | Inherited competence accumulates; later generations start further ahead |
| Rogers' paradox | Rogers 1988 (American Anthropologist) | Pure copying does not raise mean fitness in a changing world: copiers inherit stale knowledge |
| Critical social learning | Enquist, Eriksson & Ghirlanda 2007 (American Anthropologist) | Copy, then fall back to own learning when the copy fails: resolves Rogers' paradox |
| Social learning strategies | Laland 2004; Rendell et al. 2010 (Science, "Why copy others?") | Copying wins when individual learning is costly; strategy choice matters more than copying per se |
| Knowledge distillation | Hinton, Vinyals & Dean 2015 | Behaviour transfers through teacher outputs, not weights |
| Born-again networks | Furlanello et al. 2018 (ICML) | Successive distilled generations can surpass their teacher |
| Negative transfer | Rosenstein et al. 2005; Wang et al. 2019 (CVPR) | Inheriting from a mismatched source can be worse than starting blank |
| Iterated learning | Kirby, Cornish & Smith 2008 (PNAS) | Transmitted conventions compress across generations (communication track, out of scope here) |

BrainOS prior: E4 (doc 19) found teaching pays only under asymmetric
experience. Generations are the natural asymmetry: the predecessor
has experience the newborn lacks.

## Design

Three environments, four generations, five lineages per (env, seed).
See the fixture docstring for exact targets and arms.

- **cumulative**: each generation adds one component; prior
  knowledge stays valid.
- **shifted**: as cumulative for gens 1–2, then at gen 3 the world
  changes to new components on other features.
- **unrelated**: each generation an unrelated single component
  (negative control).

Arms: **R** rediscover (blank), **W** inherit weights, **T** teach
(imitation warm start, then true targets), **V** critical learner
(probe blank vs inherited for 4 epochs each, keep the lower
*validation* error, never the held probe), **Rnd** (same probe cost
as V, coin-flip choice). Every flop is charged, including the
loser of V's probe, weight copies and teacher inference.

Metrics per generation: censored cost-to-competence (flops until
normalized probe MSE ≤ 0.25; total spent if never reached), reach
rate, final normalized MSE at the fixed budget. "Pooled gens 2–4"
means 24 paired seed-generations per env.

## Hypotheses and gates

- **H1 Ratchet.** cumulative, pooled gens 2–4: median cost(W) ≤
  0.70 × median cost(R), and W beats R on cost in ≥ 16/24 paired
  seed-generations.
- **H2 Rogers' paradox.** shifted, gen 3: W is worse than R, either
  median cost(W) ≥ 1.2 × R or median final nMSE(W) ≥ 1.1 × R, with W
  losing to R on that metric in ≥ 6/8 seeds. Otherwise REFUTED:
  blind inheritance is harmless in this substrate.
- **H3 Critical learner.**
  (a) V picks *inherit* in ≥ 75% of cumulative gens 2–4, and picks
  *blank* in ≥ 75% of shifted gen-3 cases (assessed only if H2
  passes; if inheritance is harmless at the shift, picking it is not
  an error).
  (b) In every env, pooled gens 2–4, median cost(V) ≤ 1.15 × min(
  median cost(R), median cost(W)).
  (c) V beats Rnd on cost in ≥ 60% of all paired seed-generations
  (gens 2–4, all envs, 72 pairs).
- **H4 Surpass.** cumulative, gen 4 (hardest target): median final
  nMSE(W) ≤ 0.75 × median final nMSE(R).
- **C1 Negative control.** unrelated, pooled gens 2–4: median
  cost(W) / median cost(R) within [0.85, 1.15]. If below 0.85, any
  H1 pass is read as "a trained init helps", not as inherited
  knowledge, and H1 is downgraded to CONFOUNDED.
- **Exploratory (no gate).** T vs W cost; whether teaching is a
  cheaper channel than weight copy.

Verdict words: SUPPORTED / REFUTED / CONFOUNDED / NOT ASSESSED
(doc 43). No re-runs on the pool after reading results; any
follow-up takes fresh seeds and a new prereg.

## Out of scope (stated, not tested)

Communication compression across generations, improvement of the
teaching method itself (meta-teaching), the full transfer valuation
`V_{j→i} = E[ΔU] + λᵀC_avoided − λᵀC_transfer − R_transfer` (V here
is its minimal form: measured utility of two candidates with the
probe cost charged), delegation, and teacher reward for becoming
unnecessary. These stay on the research frontier until this result
says whether the base effect exists.
