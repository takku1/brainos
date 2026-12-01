# Evidence: Critical Inheritance (doc 85)

Executes doc 84 (frozen at `61b3df0`) on seeds 760–767, one run, no
re-runs. Raw: `results/critical-inheritance-fixture/report.json`.

## Verdicts

| Gate | Measured (median) | Bar | Verdict |
| --- | --- | --- | --- |
| H1 Rogers' paradox, non-plastic | shifted g3: F/R nMSE 1.31; F worse 8/8 | ≥ 1.5 and 7/8 | **REFUTED as written** (real, smaller) |
| H2 Critical learner avoids it | CF resets 8/8; CF/R nMSE 1.00 | 7/8; ≤ 1.1 | **SUPPORTED** |
| H3 Check is cheap | C/W cost 2.00; C keeps copy 100% | ≤ 1.15; ≥ 90% | **REFUTED** (cost) |
| H4 Safety, plastic C | C/R nMSE 0.90 / 1.01 / 1.02 | ≤ 1.1 all envs | passes |
| H4 Safety, frozen CF | CF/R nMSE 2.53 cumulative, 1.04 shifted, 1.38 unrelated | ≤ 1.1 all envs | **REFUTED** |

## What this says

**Rogers' paradox appears once inheritance cannot be unlearned.**
Doc 69 predicted it, and it shows up here: when the world changed,
frozen inheritors ended worse than fresh learners on all 8 seeds. At
the shift the gap was 1.3× (below the 1.5× bar), and it compounds:
by the next generation F sat at 0.48 vs R's 0.22. Plasticity, not
inheritance itself, was what made doc 69's stale knowledge harmless.

**The sequential check catches a broken copy, every time.** At the
shift, the critical frozen learner reset on all 8 seeds and matched a
fresh learner exactly. It never discarded a valid plastic copy (100%
kept in cumulative), and the plastic critical learner was never worse
than starting fresh (0.90–1.02× R).

**It does not catch a copy that works but caps out.** This is the
main finding. In the cumulative world, frozen copies *passed* the
check (validation 0.10–0.41, under the 0.6 bar) because their frozen
features still fit the old components. Then they plateaued at 2.5×
a fresh learner's final error: a frozen hidden layer cannot build
features for each generation's new component. A one-time "is it
progressing?" check is blind to this. It asks whether the copy works,
not whether it can get as good as a fresh start. This is the subtler
form of Rogers' paradox: inherited structure that is good enough early
and limits the ceiling later.

**Cost: half of doc 69's, still not cheap enough.** The critical
plastic learner cost 2.0× plain inheritance to reach competence
(doc 69's parallel probe: 3.98×). Most of that is accounting
granularity rather than validation: the checking step's own progress
is not credited toward competence, so competence is detected one step
later. The true marginal cost of the check is one validation pass.
Under the preregistered metric, though, it is 2.0×, and the gate
fails.

## Implications (design, not yet evidence)

1. Inherit by default; keep inherited structure plastic where
   possible. Frozen primitives need a different safeguard.
2. For non-plastic inheritance, the check must be **relative and
   continuing**: compare the copy's trajectory against what a fresh
   learner would reach (a learning-curve expectation, or a small
   blank shadow on a sample), and keep checking for plateaus, not only
   once at adoption.
3. Credit the check step's progress toward competence (instrument
   fix), then re-measure cost under a new prereg.

## Stop point

No re-runs on 760–767. Relative/continuing checks need fresh seeds and
a new prereg.
