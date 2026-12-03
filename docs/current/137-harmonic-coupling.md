# 137 Harmonic coupling: which oscillation concept makes cells know the world best?

Date: 2026-12-03. Status: **exploratory experiment (Solve This PoC)**,
follow-up to [136](136-emergent-shared-layer.md). Not a claim about
consciousness; it tests which coupling regime gives the best integrated,
globally available knowledge.

## Question

Doc 136 found that agreement (a consensus hub) loses information and
integration lives in the cells' differences. If cells oscillate and
share estimates through oscillation, which concept is best?

- **C1 Global synchrony.** More coupling and more coherence is better.
- **C2 Communication through coherence** (Fries 2005, 2015). Exchange gated
  by phase alignment, where alignment is learned from usefulness, beats
  always-on and random exchange at the same communication budget.
- **C3 Metastability / criticality** (Tognoli & Kelso 2014; Deco &
  Kringelbach; Shanahan 2010). Performance peaks at intermediate coupling,
  where synchrony fluctuates most, not where it is highest.

## Model (fixed before running)

N = 12 cells track a 6-dimensional latent world a(t), a slow AR(1)
process (rho 0.99). Cell i sees 3 noisy channels y_i = H_i a + noise
(sd 0.3). Two worlds: **global** (each H_i mixes all six dims) and
**modular** (three groups of four cells, each group sees mostly its own
two dims, weak 0.1 leakage elsewhere). Each cell keeps an estimate of the
whole world: predict, correct from its own channels (gain 0.3), then
exchange with others: a_i += sum_j w_ij (a_j - a_i).

Exchange budget b is matched across arms every step: weights are
normalized so the mean gate is 1, w_ij = b * gate_ij / mean(gate) / (N-1).
Arms differ only in how the same budget is distributed over pairs:
uniform (always on, every cell fully in sync), random gates, phase gates
from Kuramoto oscillators with coupling learned from usefulness (how well
j's estimate explains i's own data, relative to i's other peers), and a
structural reference (overlap of observed subspaces). Phase gate:
((1 + cos(theta_j - theta_i)) / 2)^4.

Primary metric: global availability error, mean over cells and time of
||a_i - a||^2 / 6 after burn-in (every cell should know the whole world).
Also: order parameter R(t) mean (coherence) and its standard deviation
over time (metastability). Seeds 1000-1009, 2000 steps, burn-in 500.

## Predictions and decision rule

- C1 supported if uniform error falls monotonically as b rises over the
  sweep b in {0, 0.05, 0.1, 0.2, 0.4, 0.7, 1.0}, and in the phase arm the
  oscillator-coupling level with the highest mean R has the lowest error.
- C2 supported if, at each arm's best b, phase-gated error is lower than
  uniform and random in paired seeds (bootstrap 95% interval excludes 0),
  in at least the modular world.
- C3 supported if, across the oscillator-coupling sweep kappa in
  {0, 0.1, 0.3, 1, 3, 10} at fixed b = 0.4, the lowest error coincides with the
  highest std of R rather than the highest mean R, and error is U-shaped.
- Inconclusive if differences are within the bootstrap interval of 0.

## Results

Runs: `py demo/harmonic_coupling_fixture.py --out results/harmonic-coupling/run.json`
(run 1, both worlds) and, after a documented correction,
`--worlds modular --norm-gain --out results/harmonic-coupling/run2-modular-normgain.json`
(run 2). Seeds 1000-1009. Smoke checks on seed 1 are not counted.

**Run 1 instrument failure (modular world).** The fixed local gain 0.3 is
unstable for the modular sensors (strong module loadings): estimates
diverged even with no exchange (b = 0), so every modular number in run 1 is
NaN or inf. That is a setup defect, not a model result. Run 2 scales each
cell's gain by the largest eigenvalue of its H^T H; nothing else changed.
The global world in run 1 was stable and is reported as run. Run 2's
structural arm diverged at b = 1.0 (its gates concentrate the whole budget
on few pairs); its best stable budget, 0.7, is used.

Error (lower is better), mean over 10 seeds:

| World | b | uniform | random | phase | structural |
| --- | ---: | ---: | ---: | ---: | ---: |
| global | 0.4 | 0.0856 | 0.0858 | 0.0857 | 0.0863 |
| global | 1.0 | 0.0633 | 0.0638 | 0.0633 | 0.0635 |
| modular (run 2) | 0.4 | 0.1652 | 0.1651 | 0.2782 | 0.2035 |
| modular (run 2) | 1.0 | 0.1369 | 0.1369 | 0.1376 | diverged |

| Prediction | Global | Modular (run 2) |
| --- | --- | --- |
| C1 uniform error falls monotonically in b | yes | yes |
| C2 phase minus uniform at best b | 0.0000 [0.0000, 0.0000] | +0.0007 [+0.0005, +0.0009] (phase worse) |
| C2 phase minus random at best b | -0.0005 [-0.0006, -0.0004] | +0.0007 [+0.0003, +0.0010] (phase worse) |
| C3 lowest error at max std R (kappa sweep, b 0.4) | no: lowest at kappa 1 (max mean R 0.995) | no: lowest at kappa 10 (R 0.31); max std R at 0.3 |

Kappa sweep, modular: error 0.192, 0.232, 0.263, 0.278, 0.185, 0.168 for
kappa 0, 0.1, 0.3, 1, 3, 10. Learned phase coupling made exchange worse at
moderate strength.

## Verdict

**C1 supported, C2 and C3 refuted, within this model.** When every cell
must estimate the whole world, uniform all-to-all exchange is best and more
of it is better, in both worlds. Phase gating never beat always-on; in the
modular world it was worse, and selective structural gating was worse too.
Fluctuating synchrony did not mark the best regime.

The modular failure of learned phase coupling has a specific cause the
owner review predicted: usefulness was measured as how well a peer
explains the recipient's own data, which favors similar cells (same
module). Coupling then synchronized cells within modules and starved the
cross-module exchange that a whole-world estimate needs.

Scope: this objective (every cell reconstructs the whole world) rewards
knowledge replication, so the result says nothing about functional
integration or composition. Those are tested in
[138](138-distributed-compositional-integration.md). Oscillatory timing
should not be added to BrainOS on the basis of this experiment.
