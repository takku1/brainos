# Evolutionary Development — DeepMind Synthesis (source-grounded)

Status: RESEARCH SYNTHESIS. Adopts mechanisms, not systems. No
unrestricted self-modification: the kernel (budgets, authority,
journal, qualification) stays outside every search space.

## 1. What maps onto what we already have

| DeepMind mechanism | BrainOS counterpart | Location |
| ------------------ | ------------------- | -------- |
| Evolve + evaluate loop (AlphaEvolve) | Candidate train → gate → revalidate → demote/retire | `forest.py` phase1/`_revalidate`, `gate_decision` |
| Evaluation cascades | Propose (cheap) → reserve+train+gate (priced) → revalidation (ongoing) | `forest.py`, `DISCOVERY_PER_CYCLE`, `RETIRE_STREAK` |
| PBT exploit/explore | Missing generator; allocation (rho/GainPerCost) is the explore half | `valuation.py`, `forest.py:_pick` |
| Contextual fitness (anti-homogenization) | Canopy floor, unobserved-arms-report-None, per-regime probes | `forest.py:_pick`, `valuation.py:GainPerCost`, `regime_probe` |
| XLand intermediate timescale | Static seasons + fixed schedule | `seasons.py` (scheduled, not adaptive) |
| FunSearch policy search | No policy search; gates hand-designed | `PROMOTE_MARGIN_*`, gate logic |
| Lineage archives | Journal holds everything; no accessor | `store.py`, `forest.py:_journal` |
| Independent evaluators | MEASURE/QUAL split, label-blind deploy, oracle-as-bound | `exp1b.py`/`exp1br.py`, `complement.py` |

## 2. Adopted first (fits existing joints)

- Evaluation cascades: formalize the cheap pre-check stage
  (structural dedupe before any reservation) alongside the priced
  gate and ongoing revalidation. Funnel accounting per stage.
- Evolutionary archives: a lineage query over the journal
  (candidate → evidence → cost → verdict), so history is readable,
  not just stored. Growth records parent lineage.
- Contextual inheritance (PBT without homogenization): inherit
  per-net learning settings and compatible representations only
  betweenSame-context donors, never global-best overwrite. The
  complementarity apparatus is the guardrail: inheritance that
  collapses directional diversity is rejected by measurement.
- Adaptive curriculum: generate challenges from documented
  competence gaps (per-regime probe profiles already exist).
  Evaluation environments stay externally defined and sealed.

## 3. Explicitly deferred or excluded

- Unrestricted code self-modification: excluded from the runtime.
  Policy search, if ever attempted, runs in a restricted
  parameterized policy representation, offline from the live
  ecology, promoted only through the normal evidence gates.
- Learned geometric organization stays behind E6.
- AlphaZero-style self-play: relevant only when interactive
  environments exist (E9); no symmetric game exists yet.

## 4. Economics (already our doctrine, restated)

rho(a|s) = E[ΔU_H|s,a] / C(a). GainPerCost estimates the numerator
per unit cost; budgets enforce the denominator; gates and
revalidation decide. The cascade shape (100 proposals → cheap
checks → trials → matched tests → promotion) is a cost-control
discipline, not a quota: thresholds stay evidence-set.

## 5. Roadmap deltas (see matrix)

- X1 cascades → E2/E3 (stage-0 formalized now).
- X2 lineage archives → E0 (query accessor now).
- X3 contextual inheritance → E4 prerequisite (specified).
- X4 adaptive curriculum → E8 input (specified).
- X5 policy search → meta-track, restricted representation only.

## 6. Non-claims

DeepMind demonstrated bounded discovery, not open-ended
self-improvement. Nothing here claims recursive self-improvement.
Every adopted mechanism inherits the existing governance: bounded,
metered, permitted, reversible, journaled, QUAL-sealed.
