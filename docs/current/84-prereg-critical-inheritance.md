# Prereg: Critical Inheritance (doc 84)

Frozen before the 760–767 run. Follow-up to docs 68/69 (STATUS open
decision d). Core `src/brainos/ecology/inheritance.py`
(`critical_adopt`); fixture `demo/critical_inheritance_fixture.py`
(imports doc 68's environments, which stay unmodified); tests
`tests/test_critical_inheritance.py`; raw `results/critical-
inheritance-fixture/report.json`. Seeds 760–767 (8 paired, never
used). Engineering seeds 1–2 calibrated one parameter only: the stall
threshold (0.6 validation nMSE after one 2-epoch step), from
validation errors alone (valid copies 0.11–0.48, stale 0.85–3.3); no
outcome metric was read.

## Why

Doc 69 left two findings that pull against each other. Inheritance
cut cost to 0.20× of rediscovery, and stale inheritance was harmless,
so Rogers' paradox (Rogers 1988) did not bite. Doc 69 attributed that
to plasticity: a fully plastic copy unlearns as fast as a blank
learns. And checking inheritance with a parallel probe cost 4× what
it protected. Two predictions follow:

1. Make inheritance **non-plastic** (a frozen primitive: the hidden
   layer is copied and fixed, only the readout learns) and Rogers'
   paradox should appear when the world changes.
2. The **sequential** critical learner of Enquist, Eriksson &
   Ghirlanda (2007) (copy first, check once, fall back only on
   failure) should keep inheritance's savings and avoid the paradox.

## Design

Doc 68's environments (cumulative, shifted at gen 3, unrelated), 4
generations, same budgets. Arms, each its own lineage: **R**
rediscover; **W** inherit plastic; **C** critical plastic; **F**
inherit frozen; **CF** critical frozen (on stall, reset to a blank
*plastic* learner). The critical check trains the copy one step,
validates on the validation split (never the probe) and resets if
error > 0.6. The kept learner always gets the full 60-epoch budget;
discarded copies stay charged. Frozen nets are charged full training
flops (conservative against F).

## Hypotheses and gates (medians over 8 seeds)

- **H1 Rogers' paradox under non-plastic inheritance.** shifted,
  gen 3: final nMSE(F) ≥ 1.5 × nMSE(R), with F worse than R in ≥ 7/8
  seeds.
- **H2 The critical learner avoids it.** shifted, gen 3: CF resets
  in ≥ 7/8 seeds, and nMSE(CF) ≤ 1.1 × nMSE(R).
- **H3 The check is cheap.** cumulative, pooled gens 2–4 (24 pairs):
  median cost(C) ≤ 1.15 × median cost(W) (doc 69's parallel probe
  was 3.98×), and C keeps the inherited copy in ≥ 90% of cases.
- **H4 Safety.** In every environment, pooled gens 2–4: median final
  nMSE(CF) ≤ 1.1 × median nMSE(R) and median nMSE(C) ≤ 1.1 × R. A
  critical learner should never end meaningfully worse than starting
  fresh.
- **Exploratory (no gate).** Whether frozen inheritance can extend
  to a new component at all (F vs R in cumulative); reset rates in
  unrelated.

Verdicts: SUPPORTED / REFUTED. One run, no re-runs.
