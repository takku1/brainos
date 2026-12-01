# Differentiation Fixture Results (doc 65; was 56)

Fixture: demo/differentiation_fixture.py; raw:
results/differentiation-fixture/report.json. 4 seeds, fixed pop
4, TinyNet machinery identical, isolated (no live stores, no
Goal-0 streams, no cap/policy changes).

## Result (cyber campaigns): bounded negative

| Arm | D | mean_q | pop-best MSE | insider best | flops |
|---|---|---|---|---|---|
| A solo | 0.005 | 0.826 | 0.231 | 0.376 | 0.62M |
| B pop full-view | 0.004 | 0.823 | 0.205 | 0.311 | 2.48M |
| C +birth curriculum | 0.004 | 0.824 | 0.205 | 0.309 | 2.56M |
| D asymmetric info | 0.005 | 0.731 | 0.216 | 0.404 | 2.48M |
| E asymmetric training | 0.008 | 0.693 | 0.279 | 0.444 | 0.48M |
| F D + peer teaching | 0.005 | 0.750 | 0.210 | 0.415 | 3.37M |

No arm differentiates (D ≈ live population's 0.003). Asymmetry
COST competence (mean_q, insider) without buying functional
differentiation; teaching (F) added 36% flops over D with no
gain. Homogeneous control: D equally flat everywhere, as it
should be — the metric is not inventing specialization.

## Washout finding (arm C trajectory)

D: before curriculum 0.0117 (random-init noise) → after
curriculum 0.0097 → after 10 cycles 0.0058 → after 20 cycles
0.0052. The curriculum never produces meaningful differentiation
in the first place; there is nothing to wash out. A 3-epoch
single-campaign block does not concentrate competence because
every campaign shares the same underlying structure (all need
both signal families with rotated weights).

## Interpretation (Béna & Goodman condition)

Environmental separability is the missing precondition: in the
cyber env every regime's target combines the auth family AND
the host family, so a masked cell is simply information-poor,
not niche-formed — D cells' best campaigns stay baseline/ddos
regardless of assigned view. Fixed masks therefore demonstrate
only that information poverty hurts, exactly the superficial
differentiation the direction warned against. This does NOT
falsify demand-driven differentiation; it falsifies this
environment as a test of it. A separable fixture (regimes whose
targets depend on disjoint signal families, plus regimes where
specialization cannot pay) is the required next environment —
which is doc 64 H1's fixture, now with evidence for why.

Recorded distinctions: C/D/E effects are externally induced
interventions; nothing here demonstrates autonomous niche
formation, and no adaptive niche mechanism is authorized by
these results. Population cap reviews measure operational
health, not developmental value (unchanged, future valuation).
