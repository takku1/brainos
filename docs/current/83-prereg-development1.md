# Preregistration: Development-1, the General Developmental Loop (doc 83)

Status: FROZEN before evaluation seeds 860–867 ran. Code:
`demo/development1_fixture.py`, core `cognition/development.py`
(DevelopmentLoop, `enabled` pressure filter), `ecology/organization.py`
(catalogue + budget-matched trial). Engineering smoke on 850–851 only
(correctness and timing); no parameter changed after it.

## Question

Starting from one cell, does the general loop (doc 80: measured
pressures → cheapest catalogue operations → budget-matched trials)
organize Cyber-1a usefully, and does MEASURED PRESSURE matter, or
would random proposals through the same trial gate do as well?

## Arms (shared world, data, probe, schedule, trial gate, margins)

MONO (one cell, no change) · LATENT (oracle: five cells by dominant
mechanism) · FISSION (loop restricted to interference) · LOOP (all
pressures, full catalogue) · RANDOM-OP (one random operation per
window on a random valid target, same trial gate). 12 windows × 3
cycles; trials 4 cycles (doc 67 frozen); growth margin 5%,
consolidation margin −2%; cap 8 cells; hidden 8; lr 0.05.

## Predictions (paired over 8 seeds)

- **P1 positive control:** LATENT < MONO on ≥ 6/8.
- **P2 the loop organizes usefully:** LOOP < MONO on ≥ 6/8.
- **P3 pressure matters:** LOOP < RANDOM-OP on ≥ 6/8.
- **P4 discovery:** LOOP AMI-latent > RANDOM-OP AMI-latent on ≥ 6/8.

Exploratory: LOOP vs FISSION (does the full catalogue add value
beyond fission?), compute per arm, cells formed, which operations
were kept, LOOP vs LATENT gap.

## Interpretation rules

P1 failing invalidates the run. A LOOP win over RANDOM-OP on error
but not on AMI (or the reverse) is reported as such. Compute is
reported, not equalized: LOOP and FISSION pay for measurement and
trials; no per-flop claim unless LOOP beats MONO per flop.
