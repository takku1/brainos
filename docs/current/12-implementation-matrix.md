# Implementation Matrix (living)

## Authorization record

- 1B-R and earlier: experimental permission gates implementation.
- 1B-C (`11-prereg-1bc.md`): frozen. Its thresholds and stop rule
  are unchanged by anything below.
- Structural plasticity proposal (`10-...`): its "begins only after
  1B-C" gate applied to the **research track only**. Engineering
  tracks proceed in parallel under this matrix. This amendment
  resolves the conflict without touching frozen protocols.
- Standing rule: implemented ≠ certified. Uncertified mechanisms
  live behind experimental configuration and never contaminate
  frozen comparisons. QUAL 903/904 stays sealed.

## Complementarity, three kinds

- Routing (measured): `complementarity_index` in `complement.py` —
  captured oracle-routing advantage. Frozen in 1B-C.
- Compositional (to register): value from combining information
  (the product control). Separate future experiment; 1B-C
  thresholds unchanged.
- Developmental (to register): value from one cell improving
  another. Separate future experiment.

## Tracks

Engineering makes the organism exist; research discovers what helps;
observatory shows what it does; governance keeps it bounded.

## Milestones (dependency-reviewed order)

| ID | Deliverable | Depends on | Status |
| -- | ----------- | ---------- | ------ |
| E0 | Unified cell/edge/resource/lifecycle state + contracts | — | specified |
| E1 | Transactional birth, dormancy, wake, retirement | E0 | in progress |
| E2 | Dynamic discovery, formation, redirect, prune, reactivate | E1 | specified |
| E3 | General learned composition / representation exchange | E2, 1B-C | specified |
| E4 | Peer teaching, knowledge transfer | E3 | specified |
| E5 | Internal rewiring, growth/contraction (value-gated) | E0 | specified |
| E6 | Learned functional geometry + neighborhoods | E2 | proposal only |
| E7 | Integrated async runtime, adaptive scheduling | E1 | partial |
| E8 | Long-running autonomous ecology | E7 | specified |
| E9 | Embodied/robotics integration | E8 | specified |

E5 needs no topology; E6 needs E2's discovery machinery; E3 needs
1B-C's compositional controls, not its success.

## Status key

specified · implemented · integrated · supported · contradicted ·
qualified. A row moves right only on evidence; implementation alone
never implies support.
