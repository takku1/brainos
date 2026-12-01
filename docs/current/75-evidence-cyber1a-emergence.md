# Evidence: Cyber-1a Emergent Organization (doc 75)

Prereg: doc 74 (frozen, commit f6c3cdc, before seeds 800–807 ran).
Design: doc 73. Raw: `results/emergence-fixture/report.json`.
Reproduce: `py -3 demo/emergence_fixture.py`.

## Result

Starting from one generalist cell and never told how security is
organized, the organism divided its ten detection
responsibilities into ~5 cells that track the environment's
latent mechanisms (AMI 0.67 vs 0.00 for random organizations), and
that organization cut detection error by 41% against the
monolith. It performed on par with an organization assigned from
the human domain map, which it was never shown.

| Arm | Combined probe MSE (mean ± sd) | Mflops | Cells | AMI vs latent | AMI vs human |
|---|---|---|---|---|---|
| MONO (one cell, h8) | 0.373 ± 0.020 | 8.76 | 1 | 0 | 0 |
| MONO-L (one cell, h40) | 0.376 ± 0.021 | 40.09 | 1 | 0 | 0 |
| RANDOM (5 assigned) | 0.293 ± 0.031 | 8.76 | 5 | −0.01 | 0.00 |
| HUMAN (5 assigned) | 0.223 ± 0.016 | 8.76 | 5 | 0.48 | 1.00 |
| **DEV (emergent)** | **0.219 ± 0.017** | 12.79 | 5.1 | **0.67** | 0.36 |
| LATENT (oracle) | 0.192 ± 0.010 | 8.76 | 5 | 1.00 | 0.48 |

## Verdicts

- **P1 positive control: SUPPORTED** (LATENT < MONO, 8/8). The
  environment rewards organization.
- **P2 organization pays: SUPPORTED** (DEV < MONO, 8/8; 0.219 vs
  0.373).
- **P3 discovery beats chance: SUPPORTED** (DEV AMI-latent >
  RANDOM, 8/8; mean 0.67 ≥ 0.30; per seed 0.34–1.00; seed 807
  recovered the latent map exactly).
- **P4 tracks mechanisms, not the human map: SUPPORTED** (AMI
  0.67 vs latent, 0.36 vs human).

Exploratory: DEV vs HUMAN is a tie (5/8 seeds, mean 0.219 vs
0.223). DEV vs RANDOM: better 8/8. MONO-L was not competent
(worse than MONO at this learning rate), so the 8/8 win over it is
not evidence. DEV spent 1.46× the fixed arms' compute (lookahead
measurement and 56 trials, 33 accepted); it is NOT better per flop
than the HUMAN assignment.

## What emerged

Across seeds the organism repeatedly found: exfiltration + insider
(data staging) in 8/8; lateral movement on its own (propagation,
the only single-technique mechanism) in 7/8; ransomware +
cryptomining (malware execution) in 6/8; web-exploit +
supply-chain (exploitation) in 5/8. Phishing, whose dominant
mechanism is credential abuse but which carries a malware
secondary, was often split away from the other credential
techniques. The human map also isolates phishing, for different
reasons ("security awareness").

## Limits (read before citing)

- The environment was designed by us with clean latent structure
  (mostly disjoint telemetry sources per mechanism). This shows
  the organism can discover designed structure; it does not show
  that real security data has such structure.
- Detection only (Cyber-1a): no actions, consequences, recovery
  or non-stationarity (Cyber-1b/1c in doc 73).
- Alerts are routed by technique label; the organism discovers
  which techniques belong together, not what the techniques are.
- Splits are binary and recursive along the weakest transfer
  (doc 67 controller); its parameters were frozen from doc 67, not
  tuned here. Nothing was retuned after the smoke run.
- Matching the human assignment is a tie, not a win, and costs
  more compute.
