# Preregistration: Cyber-1a Emergent Organization (doc 74)

Status: FROZEN before evaluation seeds 800–807 ran. Design: doc 73.
Code: `demo/cyber1_env.py`, `demo/emergence_fixture.py`, core
`ecology/complement.adjusted_mutual_info` and
`lookahead_affinity`. Engineering smoke used seeds 790–791 only
(correctness, timing); no parameter was changed after it.

## Question

Starting from one generalist cell, never told how security is
organized, does the organism divide its responsibilities along the
environment's latent mechanisms, and does that organization pay
against competent alternatives?

## Environment (Cyber-1a, detection only)

Ten attack techniques; alerts carry 15 noisy inputs from four
telemetry sources (auth, network, endpoint, vuln) plus two entity
attributes; each source missing with p = 0.15 per sample. Targets
come from five latent mechanisms (credential abuse, malware
execution, propagation, data staging, exploitation): each technique
= dominant mechanism + 0.3 × secondary + its own scale. The latent
map (LATENT) and a common human domain map (HUMAN) are
evaluator-only.

## Arms (matched data; flops reported, not equalized)

MONO (one cell, hidden 8), MONO-L (one cell, hidden 40,
parameter-matched to five cells), HUMAN (5 assigned cells), RANDOM
(5 cells, random assignment, LATENT's group sizes), LATENT (5
cells, oracle reference), DEV (one cell; recursive fission). DEV
parameters are doc 67's frozen values (THRESH 1.0, K_SUSTAIN 2,
EWMA 0.5, MARGIN 0.05, TRIAL_CYCLES 4, CHECK_EVERY 3, WARMUP 3);
MAX_CELLS 8. 36 cycles, batch 80, 2 epochs, lr 0.05. Scoring: probe
MSE per technique (120 samples, evaluator seeds), routed by
responsibility; combined = mean over techniques.

## Predictions (paired over 8 seeds)

- **P1 positive control:** LATENT < MONO on ≥ 6/8 seeds. If this
  fails the environment is not a valid testbed and no emergence
  claim is made.
- **P2 organization pays:** DEV < MONO on ≥ 6/8.
- **P3 discovery beats chance:** DEV's AMI with LATENT > RANDOM's
  on ≥ 6/8, and mean DEV AMI-latent ≥ 0.30.
- **P4 discovery tracks mechanisms, not the human map:** mean DEV
  AMI-latent > mean DEV AMI-human.

Exploratory (no directional prediction): DEV vs HUMAN, DEV vs
RANDOM on MSE, DEV vs MONO-L, compute per unit of improvement,
number of cells formed.

## Failure and interpretation rules

Any of P2–P4 failing is reported as such. Engineering smoke
observed MONO-L training worse than MONO at this learning rate; it
stays an exploratory arm, and a win over MONO-L is not evidence of
organization unless MONO-L is also competent (beats MONO). DEV's
extra compute (measurement + trials) is reported; no claim is
made per flop unless DEV is better per flop than the fixed arms.
